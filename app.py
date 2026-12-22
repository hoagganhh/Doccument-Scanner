"""Task 4.1 — Menu hợp nhất: Document Scanner (Person 1) + AR Image Replacement (Person 2).

  python app.py                 # hiện menu
  python app.py scan  [-s 0] [-m color|grayscale|bw]
  python app.py ar    -r <reference.png> -p <replacement.png | scan> [-s 0] [--occlusion diff]
"""
import argparse
import sys


def menu():
    print("=" * 44)
    print(" 1) Scan tài liệu (webcam)      [Person 1]")
    print(" 2) AR thay ảnh (webcam)        [Person 2]")
    print(" 3) AR với scan mới nhất làm ảnh thay (4.2)")
    print(" q) Thoát")
    return input("Chọn: ").strip().lower()


def ask(prompt):
    return input(prompt).strip().strip('"')


def do_scan(source, mode):
    import main as scanner_main
    scanner_main.run_webcam(mode=mode, source=int(source) if str(source).isdigit() else source)


def do_ar(source, occlusion, reference, replacement, detector="sift"):
    sys.argv = ["ar_main.py", "live", "-s", str(source), "--occlusion", occlusion, "--detector", detector,
                "-r", reference, "-p", replacement]
    import ar_main
    ar_main.main()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", nargs="?", choices=["scan", "ar"])
    ap.add_argument("-s", "--source", default="0")
    ap.add_argument("-m", "--mode", default="color")
    ap.add_argument("--occlusion", default="diff")
    ap.add_argument("-r", "--reference")
    ap.add_argument("-p", "--replacement")
    ap.add_argument("--detector", default="sift", choices=["orb", "sift", "akaze"])
    a = ap.parse_args()
    if a.cmd == "scan":
        do_scan(a.source, a.mode)
    elif a.cmd == "ar":
        if not a.reference or not a.replacement:
            sys.exit("Chế độ ar cần -r <ảnh reference> và -p <ảnh thay thế | scan>")
        do_ar(a.source, a.occlusion, a.reference, a.replacement, a.detector)
    else:
        while True:
            c = menu()
            if c == "1": do_scan(a.source, a.mode)
            elif c == "2": do_ar(a.source, a.occlusion, ask("Đường dẫn ảnh reference: "), ask("Đường dẫn ảnh thay thế: "), a.detector)
            elif c == "3": do_ar(a.source, a.occlusion, ask("Đường dẫn ảnh reference: "), "scan", a.detector)
            elif c == "q": break
