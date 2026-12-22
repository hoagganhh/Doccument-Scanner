"""Task 3.5 — Xử lý che khuất: giữ nguyên vật che (bàn tay, bút...) thay vì bị ảnh dán đè lên.

Cách làm (so sánh trong mặt phẳng của bề mặt):
  1. Dùng H⁻¹ "nắn" vùng bề mặt trong frame về hệ toạ độ phẳng của reference (kích thước nhỏ, ~320 px).
  2. Cân chỉnh sáng toàn cục (lệch/độ lợi, ước lượng bằng thống kê bền: median/IQR) rồi so với reference
     trong không gian màu Lab -> chỗ nào khác nhiều = có vật che.
  3. Lọc nhiễu bằng morphology + bỏ vùng nhỏ, làm mềm viền, làm mượt theo thời gian.
  4. Warp mask ngược về frame; Overlayer dùng nó để KHÔNG dán lên vùng đó.

Giới hạn (nên ghi vào phần phân tích lỗi 5.5): đổi ánh sáng cục bộ mạnh (bóng đổ) hoặc H lệch nhiều pixel
có thể bị coi nhầm là vật che; vật che giống màu bề mặt thì không phát hiện được.
"""
from __future__ import annotations

import cv2
import numpy as np

MODES = ("diff", "skin", "both")


class OcclusionMasker:
    def __init__(self, ref_img: np.ndarray, work_width: int = 320, mode: str = "diff",
                 thresh: float | None = None, min_thresh: float = 14.0,
                 temporal: float = 0.4, blur: float = 4.0, k_mad: float = 2.5):
        if mode not in MODES:
            raise ValueError(f"mode phải thuộc {MODES}")
        rh, rw = ref_img.shape[:2]
        self.ww = int(work_width)
        self.wh = max(16, round(rh * self.ww / rw))
        self.Sw = np.diag([self.ww / rw, self.wh / rh, 1.0])             # reference px -> work px
        self.S2 = np.diag([2.0, 2.0, 1.0]) @ self.Sw                     # siêu mẫu x2 để giảm aliasing
        self.mode, self.thresh, self.min_thresh, self.temporal = mode, thresh, min_thresh, temporal
        self.k_mad = k_mad
        self.blur = blur            # làm mờ cả 2 ảnh để dung sai lệch H ~1-2 px và khác độ nét

        small = cv2.resize(ref_img, (self.ww, self.wh), interpolation=cv2.INTER_AREA)
        self.ref_lab = cv2.cvtColor(cv2.GaussianBlur(small, (0, 0), blur), cv2.COLOR_BGR2LAB).astype(np.float32)
        self._ones = {}
        self.prev = None
        self.last_plane_mask = None          # (wh, ww) float32 để debug / hiển thị

    def reset(self):
        self.prev = None

    # ------------------------------------------------------------------
    def plane_mask(self, frame: np.ndarray, H: np.ndarray) -> np.ndarray:
        """Mask vật che trong hệ toạ độ phẳng (wh, ww), giá trị 0..1."""
        fh, fw = frame.shape[:2]
        Hinv = np.linalg.inv(H)
        rect2 = cv2.warpPerspective(frame, self.S2 @ Hinv, (2 * self.ww, 2 * self.wh), flags=cv2.INTER_LINEAR)
        rect = cv2.resize(rect2, (self.ww, self.wh), interpolation=cv2.INTER_AREA)

        ones = self._ones.get((fh, fw))
        if ones is None:
            ones = self._ones[(fh, fw)] = np.full((fh, fw), 255, np.uint8)
        valid = cv2.warpPerspective(ones, self.Sw @ Hinv, (self.ww, self.wh), flags=cv2.INTER_LINEAR) > 250
        k = max(5, int(0.03 * self.ww)) | 1            # bỏ viền ~3%: lệch H ở mép dễ bị coi nhầm là vật che
        valid = cv2.erode(valid.astype(np.uint8), np.ones((k, k), np.uint8)).astype(bool)
        if valid.sum() < 200:                                            # bề mặt gần như ngoài khung hình
            return np.zeros((self.wh, self.ww), np.float32)

        m = np.zeros((self.wh, self.ww), np.uint8)
        if self.mode in ("diff", "both"):
            m = self._diff_mask(rect, valid)
        if self.mode in ("skin", "both"):
            skin = self._skin_mask(rect)
            m = skin if self.mode == "skin" else (m & cv2.dilate(skin, np.ones((9, 9), np.uint8)))

        m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
        m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
        m = self._drop_small(m)
        m = cv2.dilate(m, np.ones((3, 3), np.uint8), iterations=2)
        pm = cv2.GaussianBlur(m.astype(np.float32) / 255.0, (0, 0), 2.0)
        pm[~valid] = 0.0

        if self.prev is not None and self.temporal > 0:
            pm = self.temporal * self.prev + (1.0 - self.temporal) * pm
        self.prev = pm
        self.last_plane_mask = pm
        return pm

    def mask(self, frame: np.ndarray, H: np.ndarray, roi) -> np.ndarray:
        """Mask vật che theo toạ độ ROI của frame (x0, y0, x1, y1), kích thước (y1-y0, x1-x0)."""
        x0, y0, x1, y1 = roi
        pm = self.plane_mask(frame, H)
        T = np.array([[1, 0, -x0], [0, 1, -y0], [0, 0, 1]], np.float64)
        back = T @ H @ np.linalg.inv(self.Sw)                            # work px -> ROI px
        return cv2.warpPerspective(pm, back, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR,
                                   borderMode=cv2.BORDER_CONSTANT, borderValue=0)

    # ------------------------------------------------------------------
    def _diff_mask(self, rect, valid):
        lab = cv2.cvtColor(cv2.GaussianBlur(rect, (0, 0), self.blur), cv2.COLOR_BGR2LAB).astype(np.float32)
        ref = self.ref_lab
        for c in range(3):                                               # cân chỉnh sáng bằng thống kê bền
            a, b = lab[..., c][valid], ref[..., c][valid]
            qa, qb = np.percentile(a, [25, 50, 75]), np.percentile(b, [25, 50, 75])
            gain = 1.0
            if c == 0:
                gain = float(np.clip((qb[2] - qb[0]) / max(qa[2] - qa[0], 1e-3), 0.5, 2.0))
            lab[..., c] = (lab[..., c] - qa[1]) * gain + qb[1]
        d = lab - ref
        diff = np.sqrt(d[..., 0] ** 2 + 0.5 * (d[..., 1] ** 2 + d[..., 2] ** 2))
        if self.thresh is not None:
            t = self.thresh
        else:
            dv = diff[valid]
            med = float(np.median(dv))
            mad = float(np.median(np.abs(dv - med)))
            t = max(self.min_thresh, med + self.k_mad * 1.4826 * mad)
        return (((diff > t) & valid) * 255).astype(np.uint8)

    @staticmethod
    def _skin_mask(rect):
        ycc = cv2.cvtColor(rect, cv2.COLOR_BGR2YCrCb)
        return cv2.inRange(ycc, (0, 133, 77), (255, 173, 127))

    def _drop_small(self, m):
        n, labels, stats, _ = cv2.connectedComponentsWithStats(m, connectivity=8)
        min_area = 0.002 * self.ww * self.wh
        keep = np.zeros(n, bool)
        keep[1:] = stats[1:, cv2.CC_STAT_AREA] >= min_area
        return (keep[labels] * 255).astype(np.uint8)
