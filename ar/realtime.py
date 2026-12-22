"""Task 3.6 / 3.7 — Vòng lặp AR thời gian thực: camera / video -> track -> (che khuất) -> dán ảnh -> hiển thị.

Phím tắt (khi có cửa sổ):
  Q/ESC thoát | O bật-tắt xử lý che khuất | D bật-tắt debug (viền, điểm bám)
  R detect lại từ đầu | S lưu ảnh frame hiện tại | SPACE tạm dừng (video)
"""
from __future__ import annotations

import csv
import time
from pathlib import Path

import cv2
import numpy as np

from .occlusion import OcclusionMasker
from .overlay import Overlayer, draw_quad
from .tracker import PlanarTracker
from .utils import imread

ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = ROOT / "output"
MODE_COLOR = {"detect": (0, 255, 255), "track": (0, 220, 0), "hold": (0, 165, 255), "lost": (0, 0, 255)}


def latest_scan(output_dir: Path = OUTPUT_DIR):
    """Ảnh scan mới nhất của Person 1 (output/scan_XXX.png) — dùng làm ảnh thay thế (Task 4.2)."""
    files = sorted(Path(output_dir).glob("scan_*.png"), key=lambda p: p.stat().st_mtime)
    return files[-1] if files else None


def open_source(source):
    """source: số (webcam), đường dẫn file video, hoặc URL (DroidCam/IP Webcam). Dùng lại open_camera của Person 1."""
    s = str(source)
    if s.isdigit():
        try:
            from main import open_camera
            return open_camera(int(s))
        except ImportError:
            cap = cv2.VideoCapture(int(s))
            return cap if cap.isOpened() else None
    cap = cv2.VideoCapture(s)
    return cap if cap.isOpened() else None


def draw_hud(img, res, fps, occ_on, extra=""):
    col = MODE_COLOR.get(res.mode, (255, 255, 255))
    txt = f"{res.mode.upper()}  pts={res.n_points}  {fps:4.1f} fps  occ={'on' if occ_on else 'off'} {extra}"
    cv2.rectangle(img, (0, 0), (min(img.shape[1], 12 * len(txt) + 16), 30), (0, 0, 0), -1)
    cv2.putText(img, txt, (8, 21), cv2.FONT_HERSHEY_SIMPLEX, 0.6, col, 2, cv2.LINE_AA)


def _write_log(log_csv, rows):
    if not log_csv:
        return
    Path(log_csv).parent.mkdir(parents=True, exist_ok=True)
    with open(log_csv, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["frame", "mode", "n_points", "track_ms", "total_ms",
                    "x0", "y0", "x1", "y1", "x2", "y2", "x3", "y3"])
        w.writerows(rows)
    print("Đã ghi log:", log_csv, f"({len(rows)} frame)")


def run(reference, replacement, source=0, detector="orb", occlusion="off", fit="cover",
        save_video=None, log_csv=None, display=True, max_frames=None, loop=False, proc_width=640):
    """reference/replacement: đường dẫn hoặc ndarray. Trả về dict thống kê."""
    ref = imread(reference) if not isinstance(reference, np.ndarray) else reference
    rep = imread(replacement) if not isinstance(replacement, np.ndarray) else replacement
    if ref is None or rep is None:
        raise FileNotFoundError("Không đọc được ảnh reference hoặc replacement")
    cap = open_source(source)
    if cap is None:
        raise RuntimeError(f"Không mở được nguồn video: {source}")

    tracker = PlanarTracker(ref, detector=detector, proc_width=proc_width)
    overlay = Overlayer(rep, ref.shape, mode=fit)
    occ_modes = {"off": None, "diff": "diff", "skin": "skin", "both": "both"}
    occ_name = occlusion if occlusion in occ_modes and occlusion != "off" else "diff"
    masker = OcclusionMasker(ref, mode=occ_name)
    occ_on = occlusion != "off"

    writer, log, rows, n_written, wsize = None, [], [], 0, None
    paused, debug, n, fps, t_prev = False, False, 0, 0.0, time.perf_counter()
    frame = None
    try:
        while True:
            if not paused:
                ok, frame = cap.read()
                if not ok:
                    if loop and cap.get(cv2.CAP_PROP_FRAME_COUNT) > 0:
                        cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                        tracker.reset(); masker.reset()
                        continue
                    break
                t0 = time.perf_counter()
                res = tracker.process(frame)
                if res.H is not None:
                    out = overlay.apply(frame, res.H, res.quad, occluder=masker if occ_on else None)
                else:
                    out = frame.copy()
                total_ms = (time.perf_counter() - t0) * 1000
                fps = 0.9 * fps + 0.1 * (1000.0 / max(total_ms, 1e-3)) if n else 1000.0 / max(total_ms, 1e-3)
                rows.append((n, res.mode, res.n_points, round(res.ms, 2), round(total_ms, 2),
                             *(np.round(res.quad.ravel(), 1).tolist() if res.quad is not None else [""] * 8)))
                n += 1
                if display and debug:
                    dbg = out
                    if res.quad is not None:
                        draw_quad(dbg, res.quad)
                    if tracker.cur_pts is not None:
                        s = frame.shape[1] / min(frame.shape[1], proc_width)
                        for p in tracker.cur_pts:
                            cv2.circle(dbg, (int(p[0] * s), int(p[1] * s)), 2, (0, 255, 255), -1)
                show = out.copy() if display else out
                if display:
                    draw_hud(show, res, fps, occ_on)
                if save_video:
                    if writer is None:
                        Path(save_video).parent.mkdir(parents=True, exist_ok=True)
                        h, w = show.shape[:2]
                        wsize = (w, h)
                        fps_out = cap.get(cv2.CAP_PROP_FPS)
                        fps_out = fps_out if 5 <= fps_out <= 120 else 30     # webcam thường báo 0
                        is_avi = str(save_video).lower().endswith(".avi")
                        fourcc = cv2.VideoWriter_fourcc(*("MJPG" if is_avi else "mp4v"))
                        # ép backend FFMPEG (đã kiểm tra chạy được trên máy này); lỗi thì để OpenCV tự chọn
                        writer = cv2.VideoWriter(str(save_video), cv2.CAP_FFMPEG, fourcc, fps_out, wsize)
                        if not writer.isOpened():
                            writer = cv2.VideoWriter(str(save_video), fourcc, fps_out, wsize)
                        print(f"Ghi video: {save_video} {wsize[0]}x{wsize[1]} @ {fps_out:.0f} fps",
                              "(mở được)" if writer.isOpened() else "(KHÔNG MỞ ĐƯỢC)")
                    if (show.shape[1], show.shape[0]) != wsize:       # camera đổi độ phân giải giữa chừng -> ép về cỡ ban đầu
                        show_w = cv2.resize(show, wsize, interpolation=cv2.INTER_AREA)
                    else:
                        show_w = show
                    writer.write(show_w)
                    n_written += 1
            if max_frames and n >= max_frames:
                    break
            if display:
                cv2.imshow("AR Replacement", show)
                k = cv2.waitKey(1 if not paused else 30) & 0xFF
                if k in (ord("q"), 27):
                    break
                elif k == ord("o"):
                    occ_on = not occ_on; masker.reset()
                elif k == ord("d"):
                    debug = not debug
                elif k == ord("r"):
                    tracker.force_redetect()
                elif k == ord(" "):
                    paused = not paused
                elif k == ord("s"):
                    OUTPUT_DIR.mkdir(exist_ok=True)
                    p = OUTPUT_DIR / f"ar_{int(time.time())}.png"
                    cv2.imwrite(str(p), show); print("Đã lưu", p)

    except KeyboardInterrupt:
        print('Dừng bằng Ctrl+C — vẫn lưu video và log.')
    finally:
        cap.release()
        if writer:
            writer.release()
            try:
                mb = Path(save_video).stat().st_size / 1e6
            except OSError:
                mb = 0.0
            print(f"Đã ghi video: {save_video} — {n_written} frame, {mb:.1f} MB" + ("" if mb > 0 else "  <-- 0 MB: ghi thất bại!"))
        if display:
            cv2.destroyAllWindows()
        _write_log(log_csv, rows)
    tot = np.array([r[4] for r in rows]) if rows else np.zeros(1)
    return {"frames": n, "tracking_rate": tracker.tracking_rate, "modes": dict(tracker.stats),
            "ms_mean": float(tot.mean()), "ms_p95": float(np.percentile(tot, 95)),
            "fps_mean": float(1000.0 / tot.mean()), "rows": rows}
