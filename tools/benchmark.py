"""Task 5.3 / 5.4 / 4.3 — benchmark AR trên video GỐC (từ tools/record_raw.py), cùng clip cho mọi cấu hình.

  python tools/benchmark.py --clip raw_campus.mp4 --ref <reference.png> --rep <replacement.png> --name Campus --out bench_campus.csv
  python tools/benchmark.py --clip raw_abc.mp4 --ref <reference2.png> --rep <replacement.png> --name ABC --out bench_abc.csv --append
Mỗi cấu hình (detector × điều kiện sáng; dark+norm = thiếu sáng nhưng có chuẩn hoá độ sáng) chạy trên đúng các frame đó:
  - tracking rate (cả video, và tính từ lần tìm thấy đầu tiên), số frame mất, độ rung (bước nhảy góc trung vị)
  - số keypoint của reference và của frame, tỷ lệ inlier lúc detect, số điểm bám
  - thời gian từng khâu (4.3): detect, track, dán ảnh, che khuất -> fps toàn pipeline
Điều kiện "dark" = giảm sáng còn 25% + nhiễu cảm biến (mô phỏng thiếu sáng trên chính clip đó).
Không có ground truth cho video thật, nên "độ chính xác" được thay bằng độ ổn định (jitter) + tỷ lệ inlier.
"""
import argparse, csv, sys, time
from pathlib import Path
import cv2, numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ar.tracker import PlanarTracker
from ar.overlay import Overlayer
from ar.occlusion import OcclusionMasker
from ar.utils import imread

COLS = ["surface", "detector", "condition", "frames", "tracking_rate_%", "tracking_from_first_%", "lost_frames",
        "ref_keypoints", "frame_kp_mean", "inlier_ratio_mean", "jitter_px_median",
        "detect_ms", "track_ms", "overlay_ms", "occlusion_ms", "fps_pipeline"]


def darken(f, rng, gain=0.25, sigma=6.0):
    d = f.astype(np.float32) * gain + rng.normal(0, sigma, f.shape)
    return np.clip(d, 0, 255).astype(np.uint8)


# tên cấu hình -> (detector, nfeatures, proc_width). orb1000 = cấu hình mặc định cũ, để thấy độ nhạy tham số.
SPECS = {"sift": ("sift", 0, 640), "orb": ("orb", 3000, 960), "orb1000": ("orb", 1000, 640)}


def run_one(name, clip, ref, rep, spec, cond, occl, max_frames):
    detector, nfeat, pw = SPECS[spec]
    cap = cv2.VideoCapture(str(clip))
    tr = PlanarTracker(ref, detector=detector, nfeatures=nfeat, proc_width=pw, normalize=cond.endswith("+norm"))
    ov = Overlayer(rep, ref.shape)
    mk = OcclusionMasker(ref, mode=occl)
    rng = np.random.default_rng(0)
    modes, quads, t_det, t_trk, t_ov, t_occ = [], [], [], [], [], []
    n = 0
    while True:
        ok, f = cap.read()
        if not ok or (max_frames and n >= max_frames):
            break
        if cond.startswith("dark"):
            f = darken(f, rng)
        r = tr.process(f)
        modes.append(r.mode)
        quads.append(r.quad if r.quad is not None else np.full((4, 2), np.nan))
        (t_det if r.mode == "detect" else t_trk).append(r.ms)
        if r.H is not None:
            t0 = time.perf_counter(); ov.apply(f, r.H, r.quad); t_ov.append((time.perf_counter() - t0) * 1000)
            t0 = time.perf_counter(); ov.apply(f, r.H, r.quad, occluder=mk); t_occ.append((time.perf_counter() - t0) * 1000 - t_ov[-1])
        n += 1
    cap.release()
    found = [m in ("detect", "track") for m in modes]
    first = next((i for i, x in enumerate(found) if x), n)
    Q = np.array(quads); d = np.linalg.norm(np.diff(Q, axis=0), axis=2).mean(1)
    dl = np.array(tr.detect_log) if tr.detect_log else np.zeros((0, 3))
    m = lambda x: float(np.mean(x)) if len(x) else float("nan")
    per_frame = m(t_det) * len(t_det) / max(n, 1) + m(t_trk) * len(t_trk) / max(n, 1) + m(t_ov) + m(t_occ)
    return dict(surface=name, detector=spec, condition=cond, frames=n,
                **{"tracking_rate_%": 100 * sum(found) / max(n, 1),
                   "tracking_from_first_%": 100 * sum(found[first:]) / max(n - first, 1),
                   "lost_frames": modes.count("lost"), "ref_keypoints": tr.ref_fs.n,
                   "frame_kp_mean": m(dl[:, 0]) if len(dl) else float("nan"),
                   "inlier_ratio_mean": m(dl[:, 2] / np.maximum(dl[:, 1], 1)) if len(dl) else float("nan"),
                   "jitter_px_median": float(np.nanmedian(d)) if len(d) else float("nan"),
                   "detect_ms": m(t_det), "track_ms": m(t_trk), "overlay_ms": m(t_ov), "occlusion_ms": m(t_occ),
                   "fps_pipeline": 1000.0 / per_frame if per_frame > 0 else float("nan")})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--clip", required=True); ap.add_argument("--ref", required=True)
    ap.add_argument("--rep", required=True, help="ảnh thay thế")
    ap.add_argument("--name", default="surface"); ap.add_argument("--out", default="bench.csv")
    ap.add_argument("--detectors", nargs="+", default=["sift", "orb", "orb1000"], help="sift | orb (3000 kp, 960 px) | orb1000 (1000 kp, 640 px)")
    ap.add_argument("--conditions", nargs="+", default=["normal", "dark", "dark+norm"], help="normal | dark | dark+norm (dark có chuẩn hoá độ sáng)")
    ap.add_argument("--occlusion", default="both"); ap.add_argument("--max-frames", type=int, default=0)
    ap.add_argument("--append", action="store_true")
    a = ap.parse_args()
    ref, rep = imread(a.ref), imread(a.rep)
    if ref is None or rep is None:
        sys.exit("Không đọc được ảnh reference/replacement")
    res = []
    for det in a.detectors:
        for cond in a.conditions:
            print(f"[{a.name}] {det} / {cond} ...", flush=True)
            res.append(run_one(a.name, a.clip, ref, rep, det, cond, a.occlusion, a.max_frames))
    mode = "a" if a.append and Path(a.out).exists() else "w"
    with open(a.out, mode, newline="") as f:
        w = csv.DictWriter(f, COLS); 
        if mode == "w": w.writeheader()
        for r in res: w.writerow({k: (round(v, 2) if isinstance(v, float) else v) for k, v in r.items()})
    print("\n" + " | ".join(["detector", "cond", "track%", "from1st%", "lost", "kp_ref", "kp_frame", "inlier", "jitter", "det ms", "trk ms", "ov ms", "occ ms", "fps"]))
    for r in res:
        print(" | ".join(f"{x:.1f}" if isinstance(x, float) else str(x) for x in (r["detector"], r["condition"], r["tracking_rate_%"], r["tracking_from_first_%"], r["lost_frames"], r["ref_keypoints"], r["frame_kp_mean"], r["inlier_ratio_mean"], r["jitter_px_median"], r["detect_ms"], r["track_ms"], r["overlay_ms"], r["occlusion_ms"], r["fps_pipeline"])))
    print("Đã ghi", a.out)


if __name__ == "__main__":
    main()
