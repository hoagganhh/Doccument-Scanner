"""Sinh video tổng hợp có ground-truth để kiểm thử tracker (3.6), che khuất (3.5) và đo (3.7, 5.3).

Poster = ảnh truyền qua --ref, đặt lên nền nhiều texture, di chuyển/xoay/nghiêng theo quỹ đạo trơn.
Tuỳ chọn --occlude: một "bàn tay" (elip màu da) quét ngang qua poster giữa video.
Ghi: <out>.mp4 và <out>.json (4 góc thật của từng frame, thứ tự TL,TR,BR,BL; occluder theo frame).
"""
import argparse, json, sys
from pathlib import Path
import cv2, numpy as np

ROOT = Path(__file__).resolve().parents[1]


def make_background(w, h, seed=0):
    rng = np.random.default_rng(seed)
    bg = np.zeros((h, w, 3), np.float32)
    for sc, amp in ((64, 70), (16, 45), (4, 25)):
        n = rng.normal(0, 1, (h // sc + 2, w // sc + 2, 3)).astype(np.float32)
        bg += cv2.resize(n, (w, h), interpolation=cv2.INTER_CUBIC) * amp
    return np.clip(bg + 110, 0, 255).astype(np.uint8)


def pose(t, ref_shape, W, H):
    """Quỹ đạo trơn: t in [0,1] -> 4 góc trên frame."""
    rh, rw = ref_shape[:2]
    sc = 0.46 + 0.07 * np.sin(2 * np.pi * t)
    ang = np.deg2rad(18 * np.sin(2 * np.pi * t * 1.0))
    cx = W / 2 + 0.17 * W * np.sin(2 * np.pi * t * 1.0)
    cy = H / 2 + 0.08 * H * np.sin(2 * np.pi * t * 2.0)
    pw = W * sc
    ph = pw * rh / rw
    base = np.array([[-pw / 2, -ph / 2], [pw / 2, -ph / 2], [pw / 2, ph / 2], [-pw / 2, ph / 2]])
    # nghiêng phối cảnh: co một cạnh theo trục dọc
    tilt = 0.13 * np.sin(2 * np.pi * t * 1.5 + 1)
    base[:, 1] *= 1 + tilt * np.sign(base[:, 0])
    c, s = np.cos(ang), np.sin(ang)
    R = np.array([[c, -s], [s, c]])
    return (base @ R.T + [cx, cy]).astype(np.float32)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ref", required=True, help="ảnh poster/reference sẽ được warp vào video")
    ap.add_argument("--out", default="synthetic_video", help="đường dẫn đầu ra, không kèm đuôi")
    ap.add_argument("--frames", type=int, default=150)
    ap.add_argument("--size", default="960x540")
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--occlude", action="store_true")
    ap.add_argument("--noise", type=float, default=2.0)
    ap.add_argument("--blur", type=float, default=0.0, help="motion blur theo hướng chuyển động (px)")
    a = ap.parse_args()
    W, H = map(int, a.size.lower().split("x"))
    ref = cv2.imdecode(np.fromfile(a.ref, np.uint8), cv2.IMREAD_COLOR)
    if ref is None:
        sys.exit(f"Không đọc được ảnh --ref: {a.ref}")
    rh, rw = ref.shape[:2]
    bg = make_background(W, H)
    src = np.array([[0, 0], [rw, 0], [rw, rh], [0, rh]], np.float32)
    rng = np.random.default_rng(1)

    vw = cv2.VideoWriter(a.out + ".mp4", cv2.VideoWriter_fourcc(*"mp4v"), a.fps, (W, H))
    gt = {"size": [W, H], "fps": a.fps, "ref_shape": [rh, rw], "frames": []}
    for i in range(a.frames):
        t = i / a.frames
        quad = pose(t, ref.shape, W, H)
        Hm = cv2.getPerspectiveTransform(src, quad)
        warped = cv2.warpPerspective(ref, Hm, (W, H), flags=cv2.INTER_LINEAR)
        m = cv2.warpPerspective(np.full((rh, rw), 255, np.uint8), Hm, (W, H), flags=cv2.INTER_NEAREST)
        # đổi sáng nhẹ theo thời gian để thử cân chỉnh sáng
        gain = 1.0 + 0.12 * np.sin(2 * np.pi * t * 2)
        fr = np.where(m[..., None] > 0, np.clip(warped.astype(np.float32) * gain, 0, 255).astype(np.uint8), bg)
        occ = None
        if a.occlude and 0.35 <= t <= 0.75:
            u = (t - 0.35) / 0.4
            ox = quad[:, 0].min() + u * (quad[:, 0].max() - quad[:, 0].min())
            oy = quad[:, 1].mean() + 20 * np.sin(u * 6)
            ax, ay = int(0.07 * W), int(0.16 * H)
            cv2.ellipse(fr, (int(ox), int(oy)), (ax, ay), 20, 0, 360, (120, 150, 215), -1, cv2.LINE_AA)
            occ = [float(ox), float(oy), ax, ay, 20]
        if a.blur > 0 and i > 0:
            prev = np.array(gt["frames"][-1]["quad"], np.float32).mean(0)
            v = quad.mean(0) - prev
            n = float(np.hypot(*v))
            if n > 1e-3:
                k = max(3, int(a.blur) | 1)
                ker = np.zeros((k, k), np.float32)
                cv2.line(ker, (k // 2, k // 2), (int(k // 2 + v[0] / n * (k // 2)), int(k // 2 + v[1] / n * (k // 2))), 1, 1)
                ker /= ker.sum()
                fr = cv2.filter2D(fr, -1, ker)
        if a.noise > 0:
            fr = np.clip(fr.astype(np.float32) + rng.normal(0, a.noise, fr.shape), 0, 255).astype(np.uint8)
        vw.write(fr)
        gt["frames"].append({"quad": quad.tolist(), "occluder": occ})
    vw.release()
    Path(a.out + ".json").write_text(json.dumps(gt))
    print(f"-> {a.out}.mp4 ({a.frames} frame, {W}x{H}) + .json")


if __name__ == "__main__":
    main()
