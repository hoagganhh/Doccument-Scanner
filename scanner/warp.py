# scanner/warp.py
import cv2
import numpy as np
from .detect import order_points, compute_output_size

# Chiều dài cạnh dài tối thiểu của ảnh scan. Camera 720p chỉ cho tài liệu cao
# ~500px -> chữ chỉ vài pixel, nhị phân hóa xong là vỡ nét. Phóng to bằng
# INTER_CUBIC NGAY TRONG warpPerspective (1 lần nội suy) trước khi enhance.
MIN_LONG_SIDE = 1800


def four_point_transform(image, pts, min_long_side=MIN_LONG_SIDE, auto_orient=False):
    rect       = order_points(pts)
    maxW, maxH = compute_output_size(rect)

    # Phóng to đích đến để có đủ pixel cho nét chữ
    scale = max(1.0, min_long_side / max(maxW, maxH))
    outW, outH = int(round(maxW * scale)), int(round(maxH * scale))

    dst = np.array([
        [0,        0       ],
        [outW - 1, 0       ],
        [outW - 1, outH - 1],
        [0,        outH - 1]
    ], dtype=np.float32)
    H      = cv2.getPerspectiveTransform(rect, dst)
    warped = cv2.warpPerspective(image, H, (outW, outH), flags=cv2.INTER_CUBIC,
                                 borderMode=cv2.BORDER_REPLICATE)
    warped = crop_border(warped)

    if auto_orient:
        warped = auto_rotate(warped)
    return warped


def crop_border(img, frac=0.015):
    h, w = img.shape[:2]
    dy, dx = int(h * frac), int(w * frac)
    return img[dy:h - dy, dx:w - dx]


# ─────────────────────── Đoán hướng chữ ───────────────────────
def _ink_mask(img):
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if img.ndim == 3 else img
    h, w = gray.shape
    s = 1000 / max(h, w)
    gray = cv2.resize(gray, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
    block = max(15, int(min(gray.shape) / 20)) | 1
    return cv2.adaptiveThreshold(gray, 1, cv2.ADAPTIVE_THRESH_MEAN_C,
                                 cv2.THRESH_BINARY_INV, block, 15)


def _upright_score(ink):
    """
    Điểm 'chữ đứng thẳng' (> 0 là đúng chiều, < 0 là lộn ngược 180°).
    Chữ Latin/tiếng Việt có nhiều nét vươn lên (b d h k l t, dấu thanh) hơn
    nét thò xuống (g p q y) -> trong mỗi dòng chữ, phần mực PHÍA TRÊN dải
    x-height nhiều hơn phần PHÍA DƯỚI.
    """
    prof = ink.sum(axis=1).astype(np.float32)
    if prof.max() == 0:
        return 0.0
    on = prof > 0.02 * prof.max()             # tách từng dòng chữ theo khe trắng
    score, i, n = 0.0, 0, len(prof)
    while i < n:
        if not on[i]:
            i += 1
            continue
        j = i
        while j < n and on[j]:
            j += 1
        seg = prof[i:j]
        if 4 <= len(seg) <= 40:               # bỏ khối cao (hình vẽ, bảng)
            core = np.where(seg > 0.3 * seg.max())[0]   # dải x-height
            score += seg[:core[0]].sum() - seg[core[-1] + 1:].sum()
        i = j
    return score


def _line_score(ink):
    """Dòng chữ chạy theo chiều ngang -> profile theo hàng dao động mạnh (dòng/khe xen kẽ)."""
    prof = ink.sum(axis=1).astype(np.float32)
    return prof.std() / (prof.mean() + 1e-6)


def auto_rotate(img):
    """
    Xoay ảnh scan cho chữ đứng thẳng (0/90/180/270°).
    1) Dòng chữ đang chạy dọc (giấy đặt ngang so với camera) -> xoay 90°.
       Không đoán được (ảnh ít chữ) -> ưu tiên khổ dọc.
    2) Chọn chiều xoay / lật 180° theo _upright_score.
    """
    ink = _ink_mask(img)
    rows, cols = _line_score(ink), _line_score(ink.T)
    if cols > 1.2 * rows:
        sideways = True
    elif rows > 1.2 * cols:
        sideways = False
    else:
        sideways = img.shape[1] > img.shape[0]

    if sideways:
        img = cv2.rotate(img, cv2.ROTATE_90_CLOCKWISE)
        ink = _ink_mask(img)
    if _upright_score(ink) < 0:
        img = cv2.rotate(img, cv2.ROTATE_180)
    return img
