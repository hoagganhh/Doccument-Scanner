# main.py
import sys
import cv2
import time
import argparse
import numpy as np
from pathlib import Path
from scanner.detect import detect_with_strategy
from scanner.warp import four_point_transform, auto_rotate
from scanner.enhance import enhance_scanned
from scanner.manual import select_corners

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

OUTPUT_DIR = Path(__file__).resolve().parent / "output"  


def show(title, image, max_height=800):
    """Hiển thị ảnh, tự thu nhỏ nếu ảnh cao hơn màn hình."""
    h = image.shape[0]
    if h > max_height:
        scale = max_height / h
        image = cv2.resize(image, None, fx=scale, fy=scale)
    cv2.imshow(title, image)


def process_image(image, mode="bw", debug=False, manual=False):
    # Phát hiện trên ẢNH GỐC: CLAHE (enhance_input) cân bằng sáng cục bộ nên làm
    # giảm chênh lệch giấy/nền ở các vùng lớn -> mép giấy mờ đi, detect kém hơn.
    contour = detect_with_strategy(image)

    if contour is None:
        print("Không tìm được viền tài liệu.")
        if not manual:
            return None
        print("Hãy click 4 góc tài liệu, Enter để xác nhận.")
        contour = select_corners(image)
        if contour is None:
            return None

    if debug:  # vẽ viền tài liệu tìm được
        dbg = image.copy()
        cv2.drawContours(dbg, [contour], -1, (0, 255, 0), 3)
        show("Detected contour", dbg)
        cv2.waitKey(0)

    warped = four_point_transform(image, contour)
    # Xoay theo hướng chữ SAU khi enhance: nền đã phẳng, chữ rõ -> đoán hướng chính xác hơn
    return auto_rotate(enhance_scanned(warped, mode=mode))


def run_on_image(path, mode="bw", debug=False):
    image = cv2.imread(path)
    if image is None:
        print(f"Không đọc được ảnh: {path}")
        return None
    return process_image(image, mode, debug, manual=True)


PREVIEW_WIDTH = 640     # phát hiện trên frame thu nhỏ cho mượt
STABLE_FRAMES = 12      # số frame liên tiếp đứng yên trước khi tự chụp (~1 giây)
STABLE_TOL = 0.02       # góc xê dịch < 2% đường chéo khung hình = "đứng yên"
HOLD_FRAMES = 6         # detect trượt vài frame lẻ tẻ thì vẫn giữ viền cũ, không reset
SMOOTH = 0.5            # làm mượt tọa độ góc giữa các frame (0 = không làm mượt)


def detect_live(frame):
    """Phát hiện 4 góc trên frame thu nhỏ, trả về tọa độ trên frame gốc (float) hoặc None."""
    scale = min(1.0, PREVIEW_WIDTH / frame.shape[1])
    small = cv2.resize(frame, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    c = detect_with_strategy(small)
    return None if c is None else c.reshape(4, 2).astype(np.float32) / scale


def open_camera(source):
    """Mở camera. Với webcam số (kể cả DroidCam dạng webcam ảo) thử DirectShow trước trên Windows."""
    if isinstance(source, int):
        for api in (cv2.CAP_DSHOW, cv2.CAP_MSMF, cv2.CAP_ANY):
            cap = cv2.VideoCapture(source, api)
            if cap.isOpened() and cap.read()[0]:
                break
            cap.release()
        else:
            return None
        # Lấy độ phân giải cao nhất có thể (driver tự hạ về mức camera hỗ trợ).
        cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))   # MJPG mới cho 1080p mượt qua USB
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1920)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 1080)
    else:
        cap = cv2.VideoCapture(source)
        if not cap.isOpened():
            return None
    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)              # giảm trễ hình với DroidCam / IP Webcam
    w, h = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    print(f"Độ phân giải camera: {w}x{h}")
    if min(w, h) < 720:
        print("  ! low resolution -> blurry text. please choose 720p/1080p ")
    return cap

ROTATIONS = [None, cv2.ROTATE_90_CLOCKWISE, cv2.ROTATE_180, cv2.ROTATE_90_COUNTERCLOCKWISE]


def scan_with_corners(frame, corners, mode, extra_rot=0):
    """extra_rot: số nấc 90° (theo chiều kim đồng hồ) xoay thêm sau khi tự động xoay theo hướng chữ."""
    warped = four_point_transform(frame, corners.reshape(-1, 1, 2).astype(np.float32))
    result = auto_rotate(enhance_scanned(warped, mode=mode))
    rot = ROTATIONS[extra_rot % 4]
    return result if rot is None else cv2.rotate(result, rot)


def save_scan(result, count):
    out = OUTPUT_DIR / f"scan_{count:03d}.png"
    cv2.imwrite(str(out), result)
    show("Scanned", result)
    print(f"Đã lưu: {out}")


def run_webcam(mode="bw", source=0):

    cap = open_camera(source)
    if cap is None:
        print(f"Không mở được camera: {source}")
        print("  - DroidCam with virtual webcam: try -s 1 or -s 2")
        print("  - DroidCam via Wi-Fi: -s http://<ip điện thoại>:4747/video "
              "(Please close app DroidCam Client window, only one window can use)")
        return

    OUTPUT_DIR.mkdir(exist_ok=True)
    count = len(list(OUTPUT_DIR.glob("scan_*.png")))   # không ghi đè ảnh của lần chạy trước
    stable, missing, fails = 0, 0, 0
    corners, prev = None, None          # corners: viền đang hiển thị (đã làm mượt)
    captured = False
    auto, extra_rot = True, 0
    flash_until = 0.0
    last_scan = None
    print("SPACE: chụp | M: chọn góc bằng chuột | A: bật/tắt tự chụp | R: xoay ảnh vừa chụp 90° | Q: thoát")

    while True:
        ret, frame = cap.read()
        if not ret:
            fails += 1
            if fails > 30:              # IP cam hay rớt vài frame, chỉ dừng khi mất hẳn
                print("Mất tín hiệu camera.")
                break
            continue
        fails = 0

        found = detect_live(frame)
        diag = np.hypot(*frame.shape[:2])

        # ── Theo dõi tài liệu (chịu được vài frame detect trượt) ──
        if found is None:
            missing += 1
            if missing > HOLD_FRAMES:   # mất hẳn -> bỏ viền, reset đếm
                corners, prev, stable = None, None, 0
            if missing > 15:            # tài liệu đã được lấy ra -> sẵn sàng chụp tờ mới
                captured = False
        else:
            missing = 0
            if corners is not None:
                move = np.linalg.norm(found - corners, axis=1).mean() / diag
                if move > 0.10:         # đổi tờ / di chuyển nhiều -> chụp lại được
                    captured = False
                    corners = found
                else:
                    corners = SMOOTH * corners + (1 - SMOOTH) * found
            else:
                corners = found
            if prev is not None:
                move = np.linalg.norm(corners - prev, axis=1).mean() / diag
                stable = stable + 1 if move < STABLE_TOL else 0
            prev = corners.copy()

        # ── Chụp ──
        key = cv2.waitKey(1) & 0xFF
        manual = key == ord('m')
        do_capture = key == ord(' ') or manual or \
            (auto and not captured and corners is not None and stable >= STABLE_FRAMES)
        if do_capture:
            snap = frame.copy()                       # đóng băng frame hiện tại
            use = None if manual else corners
            if use is None:
                print("Không thấy viền tài liệu -> click 4 góc (Enter: xong, R: làm lại, Esc: hủy).")
                pts = select_corners(snap)
                use = None if pts is None else pts.reshape(4, 2).astype(np.float32)
            if use is not None:
                extra_rot = 0                  # mỗi ảnh mới: tin vào xoay tự động
                result = scan_with_corners(snap, use, mode)
                count += 1
                save_scan(result, count)
                last_scan = (snap, use)
                captured, stable = True, 0
                flash_until = time.time() + 1.0

        # ── Vẽ giao diện (putText chỉ hỗ trợ chữ không dấu) ──
        view = frame.copy()
        th = max(2, int(diag / 300))
        if corners is not None:
            color = (0, 200, 255) if captured else (0, 255, 0)
            cv2.polylines(view, [corners.astype(np.int32).reshape(-1, 1, 2)], True, color, th)
            if auto and not captured:
                bar = int(min(stable / STABLE_FRAMES, 1.0) * 300)
                cv2.rectangle(view, (20, 60), (20 + bar, 75), (0, 255, 0), -1)
                cv2.rectangle(view, (20, 60), (320, 75), (255, 255, 255), 2)
        status = f"AUTO: {'ON' if auto else 'OFF'} | Da luu: {count}"
        if corners is None:
            status += " | Khong thay tai lieu (SPACE/M: chon goc tay)"
        elif captured:
            status += " | Da chup - doi to khac"
        else:
            status += " | Giu yen de chup..."
        cv2.putText(view, status, (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 4)
        cv2.putText(view, status, (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
        if time.time() < flash_until:
            cv2.putText(view, "DA LUU!", (20, 130), cv2.FONT_HERSHEY_SIMPLEX, 2, (0, 255, 0), 4)
        show("Camera - Doc Scanner", view)

        if key == ord('a'):
            auto = not auto
        elif key == ord('r'):
            if last_scan is not None:          # xoay lại & ghi đè ảnh vừa chụp
                extra_rot = (extra_rot + 1) % 4
                save_scan(scan_with_corners(*last_scan, mode, extra_rot), count)
        elif key in (ord('q'), 27):
            break

    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("-i", "--image", help="still image link")
    ap.add_argument("-m", "--mode", default="bw",
                    choices=["color", "grayscale", "bw"])
    ap.add_argument("-d", "--debug", action="store_true")
    ap.add_argument("-s", "--source", default="0",
                    help="0 = webcam laptop, or URL phone camera, ")
    args = ap.parse_args()

    if args.image:
        result = run_on_image(args.image, args.mode, args.debug)
        if result is not None:
            OUTPUT_DIR.mkdir(exist_ok=True)
            out = OUTPUT_DIR / f"{Path(args.image).stem}_scan.png"
            cv2.imwrite(str(out), result)
            print(f"Đã lưu: {out}")
            show("Result", result)
            cv2.waitKey(0)
            cv2.destroyAllWindows()
    else:
        src = int(args.source) if args.source.isdigit() else args.source
        run_webcam(args.mode, src)
