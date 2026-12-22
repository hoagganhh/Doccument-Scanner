"""AR Image Replacement (Person 2) — chạy trực tiếp từ gốc repo.

  python ar_main.py image -i frame.jpg -r reference.png -p replacement.png      # 1 ảnh
  python ar_main.py live  -s 0 -r reference.png -p replacement.png               # webcam / DroidCam / video
  python ar_main.py live  -s demo.mp4 --occlusion diff --save out.mp4 --log run.csv --no-display
  python ar_main.py live  -p scan                                                # dùng scan mới nhất của Person 1 làm ảnh thay
Bắt buộc truyền -r (ảnh reference) và -p (ảnh thay thế, hoặc "scan"); không có ảnh mặc định.
"""
import argparse
import sys
from pathlib import Path

import cv2

from ar import realtime
from ar.features import FeatureExtractor
from ar.matcher import locate_surface
from ar.overlay import replace, draw_quad
from ar.utils import imread, imwrite


def check_file(path, what):
    if not Path(path).is_file():
        sys.exit(f"Không tìm thấy {what}: {path}")
    return Path(path)


def resolve_replacement(arg):
    if arg == "scan":
        p = realtime.latest_scan()
        if p is None:
            sys.exit("Chưa có output/scan_*.png — hãy scan một tài liệu trước (python main.py ...).")
        print("Ảnh thay thế = scan mới nhất:", p)
        return p
    return check_file(arg, "ảnh thay thế (-p)")


def cmd_image(a):
    ref, frame = imread(check_file(a.reference, "ảnh reference (-r)")), imread(check_file(a.input, "ảnh đầu vào (-i)"))
    rep = imread(resolve_replacement(a.replacement))
    if ref is None or frame is None or rep is None:
        sys.exit("Không đọc được ảnh đầu vào.")
    ex = FeatureExtractor(a.detector, 1000 if a.detector != "sift" else 0, max_side=1000)
    res = locate_surface(ex.extract(ref), ex.extract(frame), ex.norm, ref.shape, frame.shape)
    print("kết quả:", res.reason, f"| inliers={res.hom.n_inliers}/{res.hom.n_good}")
    if not res.ok:
        sys.exit(1)
    out = replace(frame, rep, res.hom.H, ref.shape, mode=a.fit)
    if a.debug:
        draw_quad(out, res.quad)
    path = Path(a.output)
    path.parent.mkdir(parents=True, exist_ok=True)
    imwrite(path, out)
    print("Đã lưu:", path)


def cmd_live(a):
    src = a.source
    stats = realtime.run(check_file(a.reference, "ảnh reference (-r)"), resolve_replacement(a.replacement), src,
                         a.detector, a.occlusion, a.fit, a.save, a.log, display=not a.no_display,
                         max_frames=a.max_frames, loop=a.loop)
    print({k: (round(v, 3) if isinstance(v, float) else v) for k, v in stats.items() if k != "rows"})


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("image", "live"):
        p = sub.add_parser(name)
        p.add_argument("-r", "--reference", required=True, help="ảnh reference: ảnh phẳng, nét, chụp thẳng của bề mặt cần thay")
        p.add_argument("-p", "--replacement", required=True, help="đường dẫn ảnh, hoặc 'scan' = scan mới nhất của Person 1")
        p.add_argument("--detector", default="orb", choices=["orb", "sift", "akaze"])
        p.add_argument("--fit", default="cover", choices=["cover", "stretch", "contain"])
    s = sub.choices["image"]
    s.add_argument("-i", "--input", required=True)
    s.add_argument("-o", "--output", default="output/ar_result.png")
    s.add_argument("-d", "--debug", action="store_true")
    s.set_defaults(fn=cmd_image)
    s = sub.choices["live"]
    s.add_argument("-s", "--source", default="0", help="số webcam, file video hoặc URL")
    s.add_argument("--occlusion", default="off", choices=["off", "diff", "skin", "both"])
    s.add_argument("--save"); s.add_argument("--log")
    s.add_argument("--no-display", action="store_true")
    s.add_argument("--max-frames", type=int)
    s.add_argument("--loop", action="store_true")
    s.set_defaults(fn=cmd_live)
    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
