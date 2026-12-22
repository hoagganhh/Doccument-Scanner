"""Task 3.3 — Match feature + lọc Lowe ratio + RANSAC -> homography H (reference -> frame).

Lý thuyết:
- NNDR / Lowe ratio test: Szeliski §7.1.3, Eq. 7.18  (d1 / d2 < ratio)
- RANSAC + homography 8 DOF: §8.1.3–8.1.4, §8.2.1  (cần >= 4 cặp điểm)

Quy ước: H ánh xạ từ ảnh REFERENCE sang ảnh FRAME  (x_frame ~ H x_ref).
Thứ tự 4 góc: TL, TR, BR, BL.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field

import cv2
import numpy as np

from .features import FeatureSet


# ----------------------------------------------------------------------------
# Kết quả
# ----------------------------------------------------------------------------
@dataclass
class HomographyResult:
    H: np.ndarray | None
    inlier_mask: np.ndarray | None      # (n_good,) bool, căn theo danh sách good matches
    n_good: int
    n_inliers: int

    @property
    def inlier_ratio(self) -> float:
        return self.n_inliers / self.n_good if self.n_good else 0.0


@dataclass
class LocateResult:
    good: list                          # danh sách cv2.DMatch sau ratio test
    hom: HomographyResult
    ok: bool                            # H có hợp lệ không
    reason: str                         # "ok" hoặc lý do bị loại
    quad: np.ndarray | None             # (4,2) vị trí 4 góc reference trong frame
    t_match: float = 0.0
    t_ransac: float = 0.0


# ----------------------------------------------------------------------------
# 1) Match + ratio test
# ----------------------------------------------------------------------------
def match_features(ref: FeatureSet, frm: FeatureSet, norm: int,
                   ratio: float = 0.75, mutual: bool = False) -> list:
    """kNN (k=2) + Lowe ratio test. `mutual=True` thêm kiểm tra hai chiều (cross-consistency).

    norm: cv2.NORM_L2 cho SIFT, cv2.NORM_HAMMING cho ORB/AKAZE (xem FeatureExtractor.norm).
    """
    if ref.des is None or frm.des is None or len(ref.des) < 2 or len(frm.des) < 2:
        return []

    bf = cv2.BFMatcher(norm)
    good = _ratio_filter(bf.knnMatch(ref.des, frm.des, k=2), ratio)

    if mutual and good:
        back = _ratio_filter(bf.knnMatch(frm.des, ref.des, k=2), ratio)
        back_map = {m.queryIdx: m.trainIdx for m in back}      # frame idx -> ref idx
        good = [m for m in good if back_map.get(m.trainIdx) == m.queryIdx]
    return good


def _ratio_filter(knn_matches, ratio: float) -> list:
    good = []
    for pair in knn_matches:
        if len(pair) < 2:               # có thể thiếu láng giềng thứ hai
            continue
        m, n = pair
        if m.distance < ratio * n.distance:
            good.append(m)
    return good


# ----------------------------------------------------------------------------
# 2) RANSAC -> H
# ----------------------------------------------------------------------------
def estimate_homography(ref: FeatureSet, frm: FeatureSet, matches: list,
                        ransac_thresh: float = 3.0, refine: bool = True) -> HomographyResult:
    """RANSAC (k=4) rồi (tuỳ chọn) tinh chỉnh bằng bình phương tối thiểu trên inlier (§8.1.4)."""
    n_good = len(matches)
    if n_good < 4:
        return HomographyResult(None, None, n_good, 0)

    src = np.float32([ref.pts[m.queryIdx] for m in matches]).reshape(-1, 1, 2)
    dst = np.float32([frm.pts[m.trainIdx] for m in matches]).reshape(-1, 1, 2)

    H, mask = cv2.findHomography(src, dst, cv2.RANSAC, ransac_thresh,
                                 maxIters=2000, confidence=0.995)
    if H is None or mask is None:
        return HomographyResult(None, None, n_good, 0)

    inl = mask.ravel().astype(bool)
    n_inl = int(inl.sum())

    if refine and n_inl >= 8:
        H2, _ = cv2.findHomography(src[inl], dst[inl], 0)      # least squares trên inlier
        if H2 is not None and np.all(np.isfinite(H2)):
            H = H2
    return HomographyResult(H, inl, n_good, n_inl)


# ----------------------------------------------------------------------------
# 3) Kiểm tra H hợp lệ
# ----------------------------------------------------------------------------
def ref_corners(ref_shape) -> np.ndarray:
    """4 góc ảnh reference theo thứ tự TL, TR, BR, BL (toạ độ pixel)."""
    h, w = ref_shape[:2]
    return np.float32([[0, 0], [w - 1, 0], [w - 1, h - 1], [0, h - 1]])


def project_corners(H: np.ndarray, ref_shape) -> np.ndarray:
    """Chiếu 4 góc reference sang frame bằng H -> (4,2)."""
    c = ref_corners(ref_shape).reshape(-1, 1, 2)
    return cv2.perspectiveTransform(c, H).reshape(4, 2)


def polygon_area(quad: np.ndarray) -> float:
    """Diện tích có dấu (shoelace). Dương = cùng chiều TL->TR->BR->BL như reference (không bị lật gương)."""
    x, y = quad[:, 0], quad[:, 1]
    return 0.5 * float(np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y))


def validate_homography(hom: HomographyResult, ref_shape, frame_shape,
                        min_inliers: int = 10, min_inlier_ratio: float = 0.25,
                        min_area_frac: float = 0.005, max_area_frac: float = 5.0):
    """Trả về (ok, reason, quad). Chặn các H 'điên' làm overlay méo/giật khi mất tracking."""
    if hom.H is None:
        return False, "no_homography", None
    if hom.n_inliers < min_inliers:
        return False, f"few_inliers({hom.n_inliers}<{min_inliers})", None
    if hom.inlier_ratio < min_inlier_ratio:
        return False, f"low_inlier_ratio({hom.inlier_ratio:.2f})", None

    quad = project_corners(hom.H, ref_shape)
    if not np.all(np.isfinite(quad)):
        return False, "non_finite_quad", None

    area = polygon_area(quad)
    if area <= 0:
        return False, "flipped_quad", quad
    if not cv2.isContourConvex(quad.astype(np.float32).reshape(-1, 1, 2)):
        return False, "non_convex_quad", quad

    frac = area / float(frame_shape[0] * frame_shape[1])
    if frac < min_area_frac:
        return False, f"quad_too_small({frac:.4f})", quad
    if frac > max_area_frac:
        return False, f"quad_too_large({frac:.2f})", quad
    return True, "ok", quad


# ----------------------------------------------------------------------------
# 4) Pipeline gọn: match -> RANSAC -> validate
# ----------------------------------------------------------------------------
def locate_surface(ref: FeatureSet, frm: FeatureSet, norm: int, ref_shape, frame_shape,
                   ratio: float = 0.75, ransac_thresh: float = 3.0, mutual: bool = False,
                   min_inliers: int = 10, min_inlier_ratio: float = 0.25) -> LocateResult:
    t0 = time.perf_counter()
    good = match_features(ref, frm, norm, ratio=ratio, mutual=mutual)
    t1 = time.perf_counter()
    hom = estimate_homography(ref, frm, good, ransac_thresh=ransac_thresh)
    ok, reason, quad = validate_homography(hom, ref_shape, frame_shape,
                                           min_inliers=min_inliers,
                                           min_inlier_ratio=min_inlier_ratio)
    t2 = time.perf_counter()
    return LocateResult(good, hom, ok, reason, quad, t_match=t1 - t0, t_ransac=t2 - t1)


# ----------------------------------------------------------------------------
# Vẽ debug
# ----------------------------------------------------------------------------
def draw_inlier_matches(ref_img, frm_img, ref: FeatureSet, frm: FeatureSet,
                        res: LocateResult, max_draw: int = 120) -> np.ndarray:
    """Vẽ các match là inlier của RANSAC (tối đa max_draw đường cho dễ nhìn)."""
    kp_ref = [cv2.KeyPoint(float(x), float(y), 4) for x, y in ref.pts]
    kp_frm = [cv2.KeyPoint(float(x), float(y), 4) for x, y in frm.pts]
    if res.hom.inlier_mask is not None:
        inl = [m for m, keep in zip(res.good, res.hom.inlier_mask) if keep]
    else:
        inl = []
    if len(inl) > max_draw:
        idx = np.linspace(0, len(inl) - 1, max_draw).astype(int)
        inl = [inl[i] for i in idx]
    return cv2.drawMatches(ref_img, kp_ref, frm_img, kp_frm, inl, None,
                           matchColor=(0, 255, 0),
                           flags=cv2.DrawMatchesFlags_NOT_DRAW_SINGLE_POINTS)
