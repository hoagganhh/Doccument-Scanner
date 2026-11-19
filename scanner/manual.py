import cv2
import numpy as np


def select_corners(image, window="Click 4 goc tai lieu (R: lam lai, Enter: xong, Esc: huy)",
                   max_height=800):
    h = image.shape[0]
    scale = min(1.0, max_height / h)
    view = cv2.resize(image, None, fx=scale, fy=scale)
    points = []

    def redraw():
        canvas = view.copy()
        for i, (x, y) in enumerate(points):
            cv2.circle(canvas, (x, y), 6, (0, 255, 0), -1)
            cv2.putText(canvas, str(i + 1), (x + 8, y - 8),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
        if len(points) >= 2:
            cv2.polylines(canvas, [np.array(points)], len(points) == 4, (0, 255, 0), 2)
        cv2.imshow(window, canvas)

    def on_mouse(event, x, y, flags, param):
        if event == cv2.EVENT_LBUTTONDOWN and len(points) < 4:
            points.append((x, y))
            redraw()

    cv2.namedWindow(window)
    cv2.setMouseCallback(window, on_mouse)
    redraw()
    while True:
        key = cv2.waitKey(20) & 0xFF
        if key in (13, 10) and len(points) == 4:      # Enter
            break
        if key == ord('r'):                           # làm lại
            points.clear(); redraw()
        if key == 27:                                 # Esc
            cv2.destroyWindow(window)
            return None
    cv2.destroyWindow(window)
    # đổi về tọa độ ảnh gốc; thứ tự click không quan trọng, warp sẽ tự sắp lại
    return (np.array(points, np.float32) / scale).round().astype(np.int32).reshape(-1, 1, 2)