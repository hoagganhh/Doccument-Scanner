"""Chẩn đoán vì sao cv2.VideoWriter không ghi được file. Chạy: python tools/check_video_writer.py"""
import os, tempfile
import cv2, numpy as np

print("OpenCV", cv2.__version__)
info = cv2.getBuildInformation().splitlines()
for i, l in enumerate(info):
    if l.strip().startswith("Video I/O"):
        print("\n".join(info[i:i + 10])); break

frame = np.zeros((480, 640, 3), np.uint8)
d = tempfile.mkdtemp()
tests = [("mp4v", ".mp4"), ("avc1", ".mp4"), ("MJPG", ".avi"), ("XVID", ".avi"), ("MJPG", ".mkv")]
apis = [("ANY", cv2.CAP_ANY), ("FFMPEG", getattr(cv2, "CAP_FFMPEG", None)), ("MSMF", getattr(cv2, "CAP_MSMF", None))]
print()
for api_name, api in apis:
    if api is None:
        continue
    for cc, ext in tests:
        path = os.path.join(d, f"t_{api_name}_{cc}{ext}")
        try:
            w = cv2.VideoWriter(path, api, cv2.VideoWriter_fourcc(*cc), 30, (640, 480))
            ok = w.isOpened()
            if ok:
                for i in range(30):
                    f = frame.copy(); cv2.putText(f, str(i), (50, 200), 0, 3, (255, 255, 255), 5); w.write(f)
            w.release()
            size = os.path.getsize(path) if os.path.exists(path) else -1
        except Exception as e:
            ok, size = f"lỗi {e}", -1
        print(f"{api_name:7s} {cc} {ext:5s} opened={ok!s:6s} size={size}")
print("\nDòng nào có size > 0 là dùng được. Gửi lại toàn bộ kết quả này cho Claude.")
