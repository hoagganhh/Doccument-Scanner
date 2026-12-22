"""Quay một đoạn video GỐC từ webcam (không dán ảnh) để chạy benchmark nhiều lần, công bằng giữa các cấu hình.

  python tools/record_raw.py -s 0 -o raw_campus.mp4 --seconds 25
Nhấn Q để dừng sớm.
"""
import argparse, sys, time
from pathlib import Path
import cv2

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ar.realtime import open_source


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("-s", "--source", default="0")
    ap.add_argument("-o", "--output", required=True)
    ap.add_argument("--seconds", type=float, default=25)
    a = ap.parse_args()
    cap = open_source(a.source)
    if cap is None:
        sys.exit("Không mở được camera")
    w = None; n = 0; t0 = time.time(); fps = cap.get(cv2.CAP_PROP_FPS); fps = fps if 5 <= fps <= 120 else 30
    while time.time() - t0 < a.seconds:
        ok, f = cap.read()
        if not ok:
            break
        if w is None:
            h, wd = f.shape[:2]; size = (wd, h)
            w = cv2.VideoWriter(a.output, cv2.CAP_FFMPEG, cv2.VideoWriter_fourcc(*"mp4v"), fps, size)
            print("Ghi", a.output, size, "@", fps, "fps — nhấn Q để dừng")
        if (f.shape[1], f.shape[0]) != size:
            f = cv2.resize(f, size)
        w.write(f); n += 1
        v = f.copy(); cv2.putText(v, f"REC {n}  {time.time()-t0:4.1f}s", (10, 30), 0, 0.9, (0, 0, 255), 2)
        cv2.imshow("record_raw", v)
        if cv2.waitKey(1) & 0xFF in (ord("q"), 27):
            break
    cap.release()
    if w: w.release()
    cv2.destroyAllWindows()
    print(f"Xong: {n} frame -> {a.output}")


if __name__ == "__main__":
    main()
