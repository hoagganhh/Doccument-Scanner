# scanner/enhance.py
import cv2
import numpy as np


def enhance_input(image):
    """Apply CLAHE to the L channel to balance uneven lighting.
    (Không dùng trước bước detect nữa: CLAHE làm mờ chênh lệch giấy/nền.)"""
    lab      = cv2.cvtColor(image, cv2.COLOR_BGR2LAB)
    l, a, b  = cv2.split(lab)
    clahe    = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8))
    l        = clahe.apply(l)
    lab      = cv2.merge([l, a, b])
    return cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)


def _flatten_background(gray):
    """
    Ước lượng 'màu giấy' tại mỗi điểm bằng closing với kernel lớn (xóa chữ),
    rồi chia ảnh cho nền -> giấy trắng đều, bóng đổ / ánh sáng không đều biến mất.
    """
    h, w = gray.shape
    k = max(15, int(min(h, w) / 25)) | 1
    small = cv2.resize(gray, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k // 2 | 1, k // 2 | 1))
    bg = cv2.morphologyEx(small, cv2.MORPH_CLOSE, kernel)
    bg = cv2.medianBlur(bg, 5)
    bg = cv2.resize(bg, (w, h), interpolation=cv2.INTER_LINEAR)
    return cv2.divide(gray, bg, scale=255)


def enhance_scanned(warped, mode="color"):
    """
    enhance after warp.
    mode: 'color' | 'grayscale' | 'bw'
    """
    if mode == "color":
        # Sharpen lightly by unsharp mask
        blurred = cv2.GaussianBlur(warped, (0, 0), 3)
        return cv2.addWeighted(warped, 1.5, blurred, -0.5, 0)

    gray = cv2.cvtColor(warped, cv2.COLOR_BGR2GRAY)

    if mode == "grayscale":
        flat = _flatten_background(gray)
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        return clahe.apply(flat)

    if mode == "bw":   # black&white — như ảnh scan tài liệu
        flat = _flatten_background(gray)
        flat = cv2.GaussianBlur(flat, (3, 3), 0)
        h, w = flat.shape
        block = max(15, int(min(h, w) / 40)) | 1       # block theo kích thước ảnh, không cố định 11
        bw = cv2.adaptiveThreshold(flat, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                                   cv2.THRESH_BINARY, block, 12)
        # bỏ các chấm nhiễu nhỏ lẻ (vân giấy, nhiễu cảm biến)
        n, labels, stats, _ = cv2.connectedComponentsWithStats(255 - bw, connectivity=8)
        min_area = max(4, int((min(h, w) / 500) ** 2 * 3))   # ngưỡng theo độ phân giải
        tiny = np.where(stats[:, cv2.CC_STAT_AREA] < min_area)[0]
        bw[np.isin(labels, tiny[tiny > 0])] = 255
        return bw

    raise ValueError(f"mode không hợp lệ: {mode}")
