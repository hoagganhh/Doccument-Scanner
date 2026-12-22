"""Task 3.6 — Theo dõi bề mặt phẳng theo thời gian thực (detect + optical flow + làm mượt).

Ý tưởng (Szeliski §7.1.5, §8.1.4):
  * Detect + match + RANSAC đầy đủ rất tốn (đặc biệt SIFT) nên KHÔNG làm ở mọi frame.
  * Khi đã có H, các điểm inlier trên frame được BÁM bằng Lucas–Kanade (KLT) từ frame này sang frame sau,
    rồi tính lại H bằng RANSAC từ các cặp (điểm reference, điểm đã bám). Rất nhanh.
  * Cứ mỗi `redetect_every` frame, hoặc khi bám hỏng (còn quá ít điểm), detect lại từ đầu để sửa drift.
  * 4 góc của tứ giác được làm mượt (EMA) để ảnh dán không rung.
  * Mất bề mặt vài frame lẻ tẻ thì giữ H cũ (`hold`), mất lâu thì báo `lost`.

Mọi tính toán nặng chạy trên frame đã thu nhỏ (`proc_width`); H trả về đã quy về độ phân giải gốc.
Quy ước: H ánh xạ REFERENCE -> FRAME; 4 góc thứ tự TL, TR, BR, BL.
"""
from __future__ import annotations

import time
from collections import Counter
from dataclasses import dataclass

import cv2
import numpy as np

from .features import FeatureExtractor
from .matcher import (HomographyResult, locate_surface, project_corners, ref_corners,
                      validate_homography)

LK_PARAMS = dict(winSize=(21, 21), maxLevel=3,
                 criteria=(cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 30, 0.01))


@dataclass
class TrackResult:
    H: np.ndarray | None          # reference -> frame (độ phân giải gốc), None nếu mất
    quad: np.ndarray | None       # (4,2) góc bề mặt trên frame gốc
    mode: str                     # "detect" | "track" | "hold" | "lost"
    n_points: int                 # số điểm đang được bám
    ms: float                     # thời gian xử lý frame này (ms)
    reason: str = ""              # lý do khi detect thất bại


def _stretch(img: np.ndarray) -> np.ndarray:
    """Kéo giãn histogram theo percentile 1% / 99.5%: đưa ảnh tối về dải sáng chuẩn để ngưỡng tương phản của SIFT hoạt động."""
    lo, hi = np.percentile(img[::4, ::4], [1, 99.5])
    if hi - lo < 8:
        return img
    return np.clip((img.astype(np.float32) - lo) * (255.0 / (hi - lo)), 0, 255).astype(np.uint8)


class PlanarTracker:
    def __init__(self, ref_img: np.ndarray, detector: str = "orb", nfeatures: int = 1000,
                 proc_width: int = 640, ref_max_side: int = 800,
                 ratio: float = 0.75, ransac: float = 3.0, mutual: bool = False,
                 min_inliers: int = 10, min_track_pts: int = 12,
                 redetect_every: int = 30, hold_frames: int = 8,
                 smooth: float = 0.3, jump_frac: float = 0.15,
                 weak_frac: float = 0.6, max_step: float = 0.06,
                 normalize: bool = False):
        self.ref_shape = ref_img.shape
        self.detector = detector
        self.proc_width = proc_width
        self.ratio, self.ransac, self.mutual = ratio, ransac, mutual
        self.min_inliers, self.min_track_pts = min_inliers, min_track_pts
        self.redetect_every, self.hold_frames = redetect_every, hold_frames
        self.smooth, self.jump_frac = smooth, jump_frac
        self.weak_frac, self.max_step = weak_frac, max_step   # re-detect khi điểm bám còn < 60%; từ chối bước nhảy quá lớn
        self.normalize = normalize   # kéo giãn độ sáng trước khi detect (cứu SIFT khi thiếu sáng)
        self.n_detect = 0
        self.detect_log = []        # mỗi lần detect: (kp trên frame, số match tốt, số inlier) — dùng cho benchmark

        # Reference: tính feature một lần. Frame: không giới hạn max_side vì đã thu nhỏ sẵn.
        self.ref_ext = FeatureExtractor(detector, nfeatures, max_side=ref_max_side)
        self.frm_ext = FeatureExtractor(detector, nfeatures, max_side=None)
        self.ref_fs = self.ref_ext.extract(ref_img)
        if self.ref_fs.n < 20:
            raise ValueError(f"Reference chỉ có {self.ref_fs.n} keypoint — chọn ảnh nhiều texture hơn.")
        self.stats = Counter()
        self.reset()

    # ------------------------------------------------------------------
    def reset(self):
        """Quên trạng thái hiện tại, frame kế tiếp sẽ detect lại từ đầu."""
        self.prev_gray = None
        self.ref_pts = None            # (N,2) điểm trên reference
        self.cur_pts = None            # (N,2) vị trí tương ứng trên frame đã thu nhỏ
        self.state = "lost"
        self.since_detect = 0
        self.miss = 0
        self.prev_quad = None          # tứ giác đã làm mượt (toạ độ frame thu nhỏ)
        self.last_H_full = None
        self.last_quad_full = None

    def force_redetect(self):
        self.state = "lost"            # phím R: ép detect lại ở frame kế tiếp

    @property
    def tracking_rate(self) -> float:
        """Tỷ lệ frame có H đo được (detect hoặc track) trên tổng số frame."""
        n = sum(self.stats.values())
        return (self.stats["detect"] + self.stats["track"]) / n if n else 0.0

    # ------------------------------------------------------------------
    def process(self, frame: np.ndarray) -> TrackResult:
        t0 = time.perf_counter()
        s = min(1.0, self.proc_width / frame.shape[1])
        small = cv2.resize(frame, None, fx=s, fy=s, interpolation=cv2.INTER_AREA) if s < 1.0 else frame
        if self.normalize:
            small = _stretch(small)
        gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)

        tracked = None
        if self.state == "tracking" and self.prev_gray is not None:
            tracked = self._track(gray, small.shape)
            self.since_detect += 1

        detected, reason = None, ""
        weak = tracked is not None and len(tracked[2]) < self.weak_frac * self.n_detect
        if tracked is None or weak or self.since_detect >= self.redetect_every:
            detected, reason = self._detect(small)

        found = detected or tracked
        mode = "detect" if detected else ("track" if tracked else "lost")

        H_full = quad_full = None
        if found is not None:
            H, rp, cp = found
            self.ref_pts, self.cur_pts = rp, cp
            self.state, self.miss = "tracking", 0
            if detected:
                self.since_detect = 0
                self.n_detect = len(cp)
            H_s, quad_s = self._smooth(H, small.shape)
            S = np.diag([1.0 / s, 1.0 / s, 1.0])
            H_full, quad_full = S @ H_s, quad_s / s
            self.last_H_full, self.last_quad_full = H_full, quad_full
        else:
            self.state, self.ref_pts, self.cur_pts = "lost", None, None
            self.miss += 1
            if self.last_H_full is not None and self.miss <= self.hold_frames:
                mode, H_full, quad_full = "hold", self.last_H_full, self.last_quad_full
            else:
                self.last_H_full = self.last_quad_full = self.prev_quad = None

        self.prev_gray = gray
        self.stats[mode] += 1
        n_pts = 0 if self.cur_pts is None else len(self.cur_pts)
        return TrackResult(H_full, quad_full, mode, n_pts, (time.perf_counter() - t0) * 1000, reason)

    # ------------------------------------------------------------------
    def _detect(self, small):
        """Detect + match + RANSAC trên frame nhỏ. Trả về ((H, ref_pts, cur_pts), 'ok') hoặc (None, lý do)."""
        frm_fs = self.frm_ext.extract(small)
        res = locate_surface(self.ref_fs, frm_fs, self.frm_ext.norm, self.ref_shape, small.shape,
                             ratio=self.ratio, ransac_thresh=self.ransac, mutual=self.mutual,
                             min_inliers=self.min_inliers)
        self.detect_log.append((frm_fs.n, len(res.good), res.hom.n_inliers if res.hom is not None else 0))
        if not res.ok:
            return None, res.reason
        good = [m for m, keep in zip(res.good, res.hom.inlier_mask) if keep]
        rp = self.ref_fs.pts[[m.queryIdx for m in good]].astype(np.float32)
        cp = frm_fs.pts[[m.trainIdx for m in good]].astype(np.float32)
        return (res.hom.H, rp, cp), "ok"

    def _track(self, gray, shape):
        """Bám các điểm bằng KLT (kiểm tra hai chiều), rồi tính lại H. Trả về (H, ref_pts, cur_pts) hoặc None."""
        p0 = self.cur_pts.reshape(-1, 1, 2).astype(np.float32)
        p1, st, _ = cv2.calcOpticalFlowPyrLK(self.prev_gray, gray, p0, None, **LK_PARAMS)
        if p1 is None:
            return None
        p0r, st2, _ = cv2.calcOpticalFlowPyrLK(gray, self.prev_gray, p1, None, **LK_PARAMS)
        fb = np.linalg.norm(p0 - p0r, axis=2).ravel()          # sai số forward–backward
        h, w = gray.shape
        q = p1.reshape(-1, 2)
        ok = ((st.ravel() == 1) & (st2.ravel() == 1) & (fb < 1.5) &
              (q[:, 0] >= 0) & (q[:, 0] < w) & (q[:, 1] >= 0) & (q[:, 1] < h))
        if ok.sum() < self.min_track_pts:
            return None

        rp, cp = self.ref_pts[ok], q[ok]
        H, mask = cv2.findHomography(rp.reshape(-1, 1, 2), cp.reshape(-1, 1, 2), cv2.RANSAC, self.ransac)
        if H is None or mask is None:
            return None
        inl = mask.ravel().astype(bool)
        hom = HomographyResult(H, inl, int(ok.sum()), int(inl.sum()))
        good, _, _ = validate_homography(hom, self.ref_shape, shape,
                                         min_inliers=self.min_track_pts, min_inlier_ratio=0.4)
        if not good:
            return None
        if self.prev_quad is not None:                  # bước nhảy bất thường giữa 2 frame -> bám sai (vật che kéo điểm đi)
            step = np.linalg.norm(project_corners(H, self.ref_shape) - self.prev_quad, axis=1).mean()
            if step > self.max_step * float(np.hypot(*shape[:2])):
                return None
        return H, rp[inl], cp[inl]

    def _smooth(self, H, shape):
        """EMA trên 4 góc; nhảy xa (đổi cảnh / detect lại) thì không làm mượt để tránh ảnh trôi theo."""
        quad = project_corners(H, self.ref_shape)
        if self.prev_quad is not None and self.smooth > 0:
            diag = float(np.hypot(*shape[:2]))
            jump = np.linalg.norm(quad - self.prev_quad, axis=1).mean() / diag
            if jump < self.jump_frac:
                quad = self.smooth * self.prev_quad + (1.0 - self.smooth) * quad
        self.prev_quad = quad
        H_s = cv2.getPerspectiveTransform(ref_corners(self.ref_shape), quad.astype(np.float32))
        return H_s.astype(np.float64), quad
