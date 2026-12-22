"""Task 3.2 — Detect và describe feature (SIFT / ORB / AKAZE) qua một giao diện chung.

Lý thuyết: Szeliski §7.1.1 (detector) và §7.1.2 (descriptor).
- SIFT: DoG detector + descriptor 128-D kiểu float  -> so khớp bằng L2.
- ORB : FAST + oriented BRIEF, descriptor nhị phân   -> so khớp bằng Hamming.
- AKAZE (tuỳ chọn, để so sánh thêm ở task 5.4): descriptor nhị phân.

Toạ độ keypoint luôn được quy về ảnh GỐC (kể cả khi ảnh bị thu nhỏ để chạy nhanh).
"""
from __future__ import annotations

import time
from dataclasses import dataclass

import cv2
import numpy as np

SUPPORTED = ("sift", "orb", "akaze")


@dataclass
class FeatureSet:
    pts: np.ndarray            # (N, 2) float32 — toạ độ trên ảnh gốc
    des: np.ndarray | None     # (N, D) descriptor; None nếu không có keypoint
    shape: tuple               # (h, w) của ảnh gốc
    detector: str
    time_s: float              # thời gian detect + describe

    @property
    def n(self) -> int:
        return int(len(self.pts))


class FeatureExtractor:
    """Bao SIFT/ORB/AKAZE trong cùng một lớp để task 5.4 so sánh công bằng."""

    def __init__(self, name: str = "orb", nfeatures: int = 1000, max_side: int | None = 1000):
        name = name.lower()
        if name not in SUPPORTED:
            raise ValueError(f"Detector '{name}' không hỗ trợ. Chọn một trong {SUPPORTED}")
        self.name = name
        self.nfeatures = nfeatures
        self.max_side = max_side
        if name == "sift":
            # nfeatures=0 nghĩa là giữ tất cả keypoint
            self._det = cv2.SIFT_create(nfeatures=nfeatures)
        elif name == "orb":
            self._det = cv2.ORB_create(nfeatures=nfeatures)
        else:
            self._det = cv2.AKAZE_create()

    @property
    def norm(self) -> int:
        """Chuẩn khoảng cách đúng cho descriptor: L2 cho SIFT, Hamming cho ORB/AKAZE."""
        return cv2.NORM_L2 if self.name == "sift" else cv2.NORM_HAMMING

    def extract(self, img: np.ndarray) -> FeatureSet:
        gray = _to_gray(img)
        h, w = gray.shape[:2]
        scale = 1.0
        if self.max_side and max(h, w) > self.max_side:
            scale = self.max_side / float(max(h, w))
            gray = cv2.resize(gray, (round(w * scale), round(h * scale)), interpolation=cv2.INTER_AREA)

        t0 = time.perf_counter()
        kps, des = self._det.detectAndCompute(gray, None)
        dt = time.perf_counter() - t0

        if not kps:
            return FeatureSet(np.zeros((0, 2), np.float32), None, (h, w), self.name, dt)
        pts = np.array([k.pt for k in kps], dtype=np.float32) / scale
        return FeatureSet(pts, des, (h, w), self.name, dt)


def _to_gray(img: np.ndarray) -> np.ndarray:
    if img.ndim == 2:
        return img
    if img.shape[2] == 4:
        return cv2.cvtColor(img, cv2.COLOR_BGRA2GRAY)
    return cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)


def draw_keypoints(img: np.ndarray, fs: FeatureSet, color=(0, 255, 0), radius: int = 3) -> np.ndarray:
    """Vẽ keypoint lên ảnh (để kiểm tra phân bố có đều trên bề mặt không)."""
    out = img.copy() if img.ndim == 3 else cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    for x, y in fs.pts:
        cv2.circle(out, (int(round(x)), int(round(y))), radius, color, 1, cv2.LINE_AA)
    return out
