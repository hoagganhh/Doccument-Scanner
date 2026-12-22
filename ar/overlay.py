"""Task 3.4 — Warp ảnh thay thế lên mặt phẳng đích bằng H và blend vào frame.

Lý thuyết: Szeliski §8.2 (homography giữa hai view của mặt phẳng), §3.6.1 (warp/resample),
§8.4.4 (blending).

H ánh xạ reference -> frame nên warp ảnh thay thế TRỰC TIẾP bằng H (không cần nghịch đảo);
cv2.warpPerspective tự dùng ánh xạ ngược + nội suy bilinear bên trong để tránh lỗ hổng.
"""
from __future__ import annotations

import cv2
import numpy as np


def _to_bgr(img: np.ndarray) -> np.ndarray:
    if img.ndim == 2:
        return cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    if img.shape[2] == 4:
        return cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)
    return img


def fit_replacement(rep: np.ndarray, size, mode: str = "cover") -> np.ndarray:
    """Đưa ảnh thay thế về đúng kích thước (w, h) của reference.

    mode:
      "stretch": kéo giãn đúng khung (có thể méo tỷ lệ)
      "cover"  : giữ tỷ lệ, phủ kín khung rồi cắt phần thừa ở giữa  (mặc định)
      "contain": giữ tỷ lệ, vừa trong khung, phần dư tô đen
    """
    w, h = size
    rep = _to_bgr(rep)
    rh, rw = rep.shape[:2]

    def _resize(img, new_w, new_h):
        interp = cv2.INTER_AREA if new_w * new_h < img.shape[0] * img.shape[1] else cv2.INTER_LINEAR
        return cv2.resize(img, (new_w, new_h), interpolation=interp)

    if mode == "stretch":
        return _resize(rep, w, h)

    if mode == "cover":
        s = max(w / rw, h / rh)
        big = _resize(rep, max(w, round(rw * s)), max(h, round(rh * s)))
        y0 = (big.shape[0] - h) // 2
        x0 = (big.shape[1] - w) // 2
        return big[y0:y0 + h, x0:x0 + w]

    if mode == "contain":
        s = min(w / rw, h / rh)
        small = _resize(rep, max(1, round(rw * s)), max(1, round(rh * s)))
        canvas = np.zeros((h, w, 3), dtype=np.uint8)
        y0 = (h - small.shape[0]) // 2
        x0 = (w - small.shape[1]) // 2
        canvas[y0:y0 + small.shape[0], x0:x0 + small.shape[1]] = small
        return canvas

    raise ValueError("mode phải là 'stretch', 'cover' hoặc 'contain'")


def replace(frame: np.ndarray, replacement: np.ndarray, H: np.ndarray, ref_shape,
            mode: str = "cover", feather: float = 1.0) -> np.ndarray:
    """Dán ảnh thay thế lên vùng bề mặt trong frame.

    frame      : ảnh/frame BGR đầu vào (không bị sửa tại chỗ)
    replacement: ảnh cần dán
    H          : homography reference -> frame (từ matcher.estimate_homography)
    ref_shape  : shape của ảnh reference (h, w, ...)
    feather    : sigma làm mềm viền mask (0 = viền cứng)
    """
    h, w = ref_shape[:2]
    fh, fw = frame.shape[:2]
    rep = fit_replacement(replacement, (w, h), mode)

    # Dùng BORDER_REPLICATE để ảnh không bị viền đen khi mask được làm mềm ra ngoài vài pixel.
    warped = cv2.warpPerspective(rep, H, (fw, fh), flags=cv2.INTER_LINEAR,
                                 borderMode=cv2.BORDER_REPLICATE)

    # Mask: warp một ảnh toàn 1 cùng kích thước reference -> vùng bề mặt trong frame
    mask = cv2.warpPerspective(np.ones((h, w), np.float32), H, (fw, fh),
                               flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
    if feather > 0:
        mask = cv2.GaussianBlur(mask, (0, 0), feather)
    alpha = np.clip(mask, 0.0, 1.0)[..., None]

    out = frame.astype(np.float32) * (1.0 - alpha) + warped.astype(np.float32) * alpha
    return np.clip(out, 0, 255).astype(np.uint8)


def draw_quad(img: np.ndarray, quad: np.ndarray, color=(0, 255, 0), thickness: int = 3,
              label: str | None = None) -> np.ndarray:
    """Vẽ viền tứ giác (4 góc TL, TR, BR, BL) lên ảnh để kiểm tra H."""
    out = img.copy()
    pts = np.round(quad).astype(np.int32).reshape(-1, 1, 2)
    cv2.polylines(out, [pts], True, color, thickness, cv2.LINE_AA)
    cv2.circle(out, tuple(pts[0, 0]), 8, (0, 0, 255), -1)       # chấm đỏ ở góc TL để biết hướng
    if label:
        cv2.putText(out, label, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.9, color, 2, cv2.LINE_AA)
    return out


# ----------------------------------------------------------------------------
# Dùng cho video / real-time (Task 3.6): tính sẵn ảnh thay thế, chỉ blend trong ROI
# ----------------------------------------------------------------------------
def quad_roi(quad: np.ndarray, frame_shape, margin: int = 4):
    """Hình chữ nhật bao quanh tứ giác (x0, y0, x1, y1), đã cắt vào khung hình.
    Trả về None nếu tứ giác nằm hoàn toàn ngoài khung."""
    fh, fw = frame_shape[:2]
    x0 = int(np.floor(quad[:, 0].min())) - margin
    y0 = int(np.floor(quad[:, 1].min())) - margin
    x1 = int(np.ceil(quad[:, 0].max())) + margin
    y1 = int(np.ceil(quad[:, 1].max())) + margin
    x0, y0 = max(0, x0), max(0, y0)
    x1, y1 = min(fw, x1), min(fh, y1)
    if x1 - x0 < 2 or y1 - y0 < 2:
        return None
    return x0, y0, x1, y1


class Overlayer:
    """Dán ảnh thay thế lên frame nhiều lần mà không phải resize/khởi tạo lại mỗi frame.

    - Ảnh thay thế được đưa về đúng kích thước reference MỘT lần (set_replacement).
    - Mỗi frame chỉ warp + blend trong ROI quanh tứ giác -> nhanh hơn nhiều khi bề mặt nhỏ.
    - occluder (ar.occlusion.OcclusionMasker, tuỳ chọn): phần bị che (bàn tay...) được giữ nguyên.
    """

    def __init__(self, replacement: np.ndarray, ref_shape, mode: str = "cover", feather: float = 1.0):
        self.ref_shape = ref_shape
        self.mode = mode
        self.feather = feather
        self.ones = np.ones(ref_shape[:2], np.float32)
        self.set_replacement(replacement)

    def set_replacement(self, replacement: np.ndarray):
        h, w = self.ref_shape[:2]
        self.rep = fit_replacement(replacement, (w, h), self.mode)

    def apply(self, frame: np.ndarray, H: np.ndarray, quad: np.ndarray | None = None,
              occluder=None) -> np.ndarray:
        """Trả về frame mới (không sửa frame gốc). H: reference -> frame."""
        if quad is None:
            from .matcher import project_corners
            quad = project_corners(H, self.ref_shape)
        m = int(3 * self.feather) + 3
        roi = quad_roi(quad, frame.shape, margin=m)
        out = frame.copy()
        if roi is None:
            return out
        x0, y0, x1, y1 = roi
        bw, bh = x1 - x0, y1 - y0
        T = np.array([[1, 0, -x0], [0, 1, -y0], [0, 0, 1]], np.float64)
        Ht = T @ H

        warped = cv2.warpPerspective(self.rep, Ht, (bw, bh), flags=cv2.INTER_LINEAR,
                                     borderMode=cv2.BORDER_REPLICATE)
        mask = cv2.warpPerspective(self.ones, Ht, (bw, bh), flags=cv2.INTER_LINEAR,
                                   borderMode=cv2.BORDER_CONSTANT, borderValue=0)
        if self.feather > 0:
            mask = cv2.GaussianBlur(mask, (0, 0), self.feather)
        alpha = np.clip(mask, 0.0, 1.0)

        if occluder is not None:
            occ = occluder.mask(frame, H, roi)
            if occ is not None:
                alpha = alpha * (1.0 - np.clip(occ, 0.0, 1.0))

        a = alpha[..., None]
        base = out[y0:y1, x0:x1].astype(np.float32)
        out[y0:y1, x0:x1] = np.clip(base * (1.0 - a) + warped.astype(np.float32) * a, 0, 255).astype(np.uint8)
        return out
