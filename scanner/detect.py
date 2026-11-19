"""
Phát hiện 4 góc tài liệu trong ảnh.

Ý tưởng chính:
  1. Làm việc trên ảnh thu nhỏ (cao ~500px) và XÓA CHỮ bằng morphological closing
     -> chỉ còn lại các mảng sáng/tối lớn (giấy, bàn, nền).
  2. Sinh NHIỀU tứ giác ứng viên bằng 2 cách bổ trợ nhau:
       a) Contour (Canny + tách theo độ sáng) — tốt khi tờ giấy tách bạch khỏi nền.
       b) Đường thẳng Hough — tốt khi viền giấy bị DÍNH với vật khác (bàn trắng,
          tấm lót chuột, trang sách bên cạnh) nên không tạo được contour khép kín.
  3. Chấm điểm mọi ứng viên bằng CÙNG một thước đo: dọc 4 cạnh, có bao nhiêu
     phần trăm điểm thực sự là mép "trong sáng – ngoài tối" (gradient theo pháp tuyến).
     Khối chữ / khung bảng / mép bàn không thỏa điều kiện này nên bị loại.
  4. Chọn ứng viên tốt nhất, tinh chỉnh cạnh bằng fitLine, phóng về ảnh gốc.
"""
import itertools
import cv2
import numpy as np

WORK_HEIGHT = 500          # chiều cao ảnh dùng để phát hiện
OUTSIDE_TOL = 0.12         # góc giấy được phép nằm ngoài khung ảnh tối đa 12% kích thước ảnh


# ─────────────────────────── Sắp xếp góc ───────────────────────────
def order_points(pts):
    """
    Sắp 4 điểm theo thứ tự TL, TR, BR, BL.
    Sắp theo góc quanh tâm (ổn định cả khi tài liệu xoay ~45°),
    rồi xoay vòng để điểm có x+y nhỏ nhất (TL) đứng đầu.
    """
    pts = np.asarray(pts, dtype=np.float32).reshape(4, 2)
    center = pts.mean(axis=0)
    angles = np.arctan2(pts[:, 1] - center[1], pts[:, 0] - center[0])
    pts = pts[np.argsort(angles)]            # theo chiều kim đồng hồ (trục y hướng xuống)
    start = np.argmin(pts.sum(axis=1))       # TL
    return np.roll(pts, -start, axis=0)


def compute_output_size(rect):
    (tl, tr, br, bl) = rect
    maxW = int(max(np.linalg.norm(br - bl), np.linalg.norm(tr - tl)))
    maxH = int(max(np.linalg.norm(tr - br), np.linalg.norm(tl - bl)))
    return maxW, maxH


# ─────────────────────────── Tiền xử lý ───────────────────────────
def _remove_text(gray):
    """Closing trên ảnh xám: lấp nét chữ/đường kẻ đen bằng màu giấy xung quanh."""
    h, w = gray.shape
    ksize = max(15, int(min(h, w) * 0.06)) | 1
    k = cv2.getStructuringElement(cv2.MORPH_RECT, (ksize, ksize))
    return cv2.GaussianBlur(cv2.morphologyEx(gray, cv2.MORPH_CLOSE, k), (7, 7), 0)


def _auto_canny(img, sigma=0.5):
    """Canny với ngưỡng tự động theo độ tương phản của ảnh (không cố định 50/150)."""
    gx = cv2.Sobel(img, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(img, cv2.CV_32F, 0, 1, ksize=3)
    mag = cv2.magnitude(gx, gy)
    hi = float(np.percentile(mag, 97))       # ~3% điểm mạnh nhất là ứng viên mép
    hi = float(np.clip(hi, 20, 200))
    return cv2.Canny(img, hi * sigma, hi)


# ─────────────────────────── Sinh ứng viên: contour ───────────────────────────
def _edge_maps(gray, paper):
    k = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5))
    maps = []
    blurred = cv2.GaussianBlur(gray, (5, 5), 0)
    for lo, hi in [(30, 100), (75, 200)]:
        maps.append(cv2.morphologyEx(cv2.Canny(blurred, lo, hi), cv2.MORPH_CLOSE, k, iterations=2))
    maps.append(cv2.morphologyEx(_auto_canny(paper), cv2.MORPH_CLOSE, k, iterations=2))
    return maps


def _brightness_maps(paper):
    """Tách vùng giấy theo độ sáng: Otsu 1 tầng (giấy vs nền tối) + 2 tầng (giấy vs bàn sáng)."""
    maps = []
    _, m1 = cv2.threshold(paper, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    maps.append(m1)
    bright = paper[m1 > 0]
    if bright.size > 100:
        t2, _ = cv2.threshold(bright.reshape(-1, 1), 0, 255,
                              cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        maps.append(((paper > t2) * 255).astype(np.uint8))
    open_k = cv2.getStructuringElement(cv2.MORPH_RECT, (9, 9))
    return [cv2.morphologyEx(m, cv2.MORPH_OPEN, open_k) for m in maps]


def _quad_from_contour(c):
    """Xấp xỉ contour thành đúng 4 đỉnh bằng approxPolyDP với epsilon tăng dần."""
    hull = cv2.convexHull(c)
    peri = cv2.arcLength(hull, True)
    for eps in np.linspace(0.01, 0.08, 15):
        approx = cv2.approxPolyDP(hull, eps * peri, True)
        if len(approx) == 4:
            return approx.reshape(4, 2).astype(np.float32)
        if len(approx) < 4:
            break
    return None


def _contour_candidates(gray, paper):
    quads = []
    for binmap in _edge_maps(gray, paper) + _brightness_maps(paper):
        contours, _ = cv2.findContours(binmap, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        for c in sorted(contours, key=cv2.contourArea, reverse=True)[:5]:
            q = _quad_from_contour(c)
            if q is not None:
                quads.append(q)
    return quads


# ─────────────────────────── Sinh ứng viên: Hough lines ───────────────────────────
def _hough_lines(edges, max_lines=14):
    """Lấy các đường thẳng mạnh nhất (rho, theta), bỏ các đường gần trùng nhau."""
    h, w = edges.shape
    thr = int(min(h, w) * 0.15)
    lines = cv2.HoughLines(edges, 1, np.pi / 180, thr)
    if lines is None:
        return []
    picked = []
    for rho, theta in lines[:, 0]:           # OpenCV trả về theo số phiếu giảm dần
        dup = False
        for r2, t2 in picked:
            dt = abs(theta - t2)
            if dt > np.pi / 2:               # (rho, θ) và (-rho, θ±π) là cùng 1 đường
                dt, dr = np.pi - dt, abs(rho + r2)
            else:
                dr = abs(rho - r2)
            if dt < np.radians(6) and dr < 0.04 * max(h, w):
                dup = True
                break
        if not dup:
            picked.append((float(rho), float(theta)))
            if len(picked) >= max_lines:
                break
    return picked


def _intersect_hesse(l1, l2):
    (r1, t1), (r2, t2) = l1, l2
    A = np.array([[np.cos(t1), np.sin(t1)], [np.cos(t2), np.sin(t2)]])
    if abs(np.linalg.det(A)) < 1e-3:
        return None
    return np.linalg.solve(A, np.array([r1, r2])).astype(np.float32)


def _line_candidates(paper):
    """Ghép 2 cặp đường gần song song (lệch nhau > 45°) thành tứ giác."""
    h, w = paper.shape
    lines = _hough_lines(_auto_canny(paper))
    pairs = []
    for a, b in itertools.combinations(lines, 2):
        dt = abs(a[1] - b[1])
        dt = min(dt, np.pi - dt)
        if dt < np.radians(35):
            pairs.append((a, b, a[1]))
    quads = []
    lim = OUTSIDE_TOL * max(h, w)    # cho phép góc nằm hơi ngoài khung (tờ giấy bị cắt mép)
    for (a1, b1, t1), (a2, b2, t2) in itertools.combinations(pairs, 2):
        dt = abs(t1 - t2) % np.pi
        dt = min(dt, np.pi - dt)
        if dt < np.radians(45):
            continue
        pts = [_intersect_hesse(x, y) for x in (a1, b1) for y in (a2, b2)]
        if any(p is None for p in pts):
            continue
        pts = np.array(pts)
        if (pts[:, 0] < -lim).any() or (pts[:, 0] > w + lim).any() or \
           (pts[:, 1] < -lim).any() or (pts[:, 1] > h + lim).any():
            continue
        quads.append(pts)
    return quads


# ─────────────────────────── Chấm điểm ───────────────────────────
def _interior_angles(q):
    q = order_points(q)
    angs = []
    for i in range(4):
        a, b, c = q[i - 1], q[i], q[(i + 1) % 4]
        v1, v2 = a - b, c - b
        cos = np.dot(v1, v2) / (np.linalg.norm(v1) * np.linalg.norm(v2) + 1e-9)
        angs.append(np.degrees(np.arccos(np.clip(cos, -1, 1))))
    return angs


class _Grad:
    """Gradient của ảnh đã xóa chữ, dùng để đo 'độ là mép giấy' của một cạnh."""
    def __init__(self, paper):
        g = paper.astype(np.float32)
        self.gx = cv2.Sobel(g, cv2.CV_32F, 1, 0, ksize=3)
        self.gy = cv2.Sobel(g, cv2.CV_32F, 0, 1, ksize=3)
        self.h, self.w = paper.shape
        mag = cv2.magnitude(self.gx, self.gy)
        # ngưỡng 'đủ là mép' thích nghi theo độ tương phản của ảnh
        self.thr = float(np.clip(np.percentile(mag, 95) * 0.35, 6, 40))

    def side_support(self, a, b, center, n_samples=48, search=3):
        """Tỉ lệ điểm trên cạnh ab là mép 'trong sáng, ngoài tối'. Điểm ngoài ảnh = không hỗ trợ."""
        d = b - a
        n = np.array([-d[1], d[0]], np.float32)
        n /= np.linalg.norm(n) + 1e-9
        if np.dot((a + b) / 2 - center, n) < 0:
            n = -n                                         # pháp tuyến hướng ra ngoài
        ts = np.linspace(0.06, 0.94, n_samples)
        offs = np.arange(-search, search + 1)
        P = a[None, None, :] + ts[:, None, None] * d[None, None, :] + offs[None, :, None] * n[None, None, :]
        xi = P[..., 0].round().astype(int)
        yi = P[..., 1].round().astype(int)
        ok = (xi >= 0) & (xi < self.w) & (yi >= 0) & (yi < self.h)
        xi, yi = np.clip(xi, 0, self.w - 1), np.clip(yi, 0, self.h - 1)
        dn = self.gx[yi, xi] * n[0] + self.gy[yi, xi] * n[1]  # âm = sáng -> tối khi đi ra ngoài
        dn = np.where(ok, dn, 0)
        rows = ok[:, search]                               # điểm trên cạnh nằm trong ảnh
        if rows.mean() < 0.4:                              # phần lớn cạnh nằm ngoài ảnh
            return 0.0
        # Mép chuẩn: trong sáng -> ngoài tối = 1 điểm. Mép ngược cực tính (gáy sách:
        # trang bị bóng tối hơn trang bên cạnh) = 0.5 điểm.
        hit = np.where((-dn).max(axis=1) > self.thr, 1.0,
                       np.where(dn.max(axis=1) > self.thr, 0.5, 0.0))
        return float(hit[rows].mean())

    def quad_support(self, q):
        c = q.mean(axis=0)
        return [self.side_support(q[i], q[(i + 1) % 4], c) for i in range(4)]


def _score(q, grad, shape):
    """Trả về (điểm, độ hỗ trợ trung bình). Điểm 0 = loại."""
    h, w = shape
    q = order_points(q)
    area = cv2.contourArea(q) / (h * w)
    if not (0.12 <= area <= 0.98):
        return 0.0, 0.0
    if not cv2.isContourConvex(q.reshape(-1, 1, 2).astype(np.int32)):
        return 0.0, 0.0
    if not all(45 <= a <= 135 for a in _interior_angles(q)):
        return 0.0, 0.0
    sides = [np.linalg.norm(q[i] - q[(i + 1) % 4]) for i in range(4)]
    if min(sides) < 0.15 * min(h, w):
        return 0.0, 0.0
    sup = grad.quad_support(q)
    if min(sup) < 0.25:              # có cạnh gần như không phải mép (có thể bị tay che 1 phần)
        return 0.0, 0.0
    mean_sup = float(np.mean(sup))
    if mean_sup < 0.55:
        return 0.0, 0.0
    return area * mean_sup ** 3, mean_sup


def _plausible(q, grad, shape):
    """Bộ lọc lỏng: hình học tạm ổn và các cạnh có ít nhiều dấu hiệu là mép."""
    h, w = shape
    q = order_points(q)
    area = cv2.contourArea(q) / (h * w)
    if not (0.10 <= area <= 0.99):
        return False
    if not cv2.isContourConvex(q.reshape(-1, 1, 2).astype(np.int32)):
        return False
    if not all(35 <= a <= 145 for a in _interior_angles(q)):
        return False
    return float(np.mean(grad.quad_support(q))) >= 0.3


def _inside(inner, outer, margin):
    poly = outer.reshape(-1, 1, 2).astype(np.float32)
    return all(cv2.pointPolygonTest(poly, (float(x), float(y)), True) >= margin
               for x, y in inner)


def _pick(valid, shape):
    """
    Chọn ứng viên tốt nhất (điểm cao nhất). Nếu có tứ giác khác nằm gọn BÊN TRONG nó,
    nhỏ hơn rõ rệt và có mép rõ không kém (tờ giấy đặt trên tấm lót chuột / bìa hồ sơ),
    thì lấy tứ giác bên trong.
    """
    margin = 0.015 * np.hypot(*shape)
    valid = sorted(valid, key=lambda v: v[0], reverse=True)
    best = valid[0]
    while True:
        area = cv2.contourArea(best[2])
        nested = [v for v in valid
                  if cv2.contourArea(v[2]) < 0.85 * area and v[1] >= best[1] - 0.05
                  and _inside(v[2], best[2], margin)]
        if not nested:
            return best
        best = max(nested, key=lambda v: v[0])


def _line_intersection(l1, l2):
    (vx1, vy1, x1, y1), (vx2, vy2, x2, y2) = l1, l2
    A = np.array([[vx1, -vx2], [vy1, -vy2]], np.float64)
    if abs(np.linalg.det(A)) < 1e-6:
        return None
    t, _ = np.linalg.solve(A, np.array([x2 - x1, y2 - y1], np.float64))
    return np.array([x1 + t * vx1, y1 + t * vy1], np.float32)


def _side_line(a, b):
    d = (b - a) / (np.linalg.norm(b - a) + 1e-9)
    return np.array([d[0], d[1], a[0], a[1]], np.float32)


def refine_quad(quad, grad, D=None):
    """
    Tinh chỉnh tứ giác cho khớp mép giấy thật: với mỗi cạnh, dò dọc pháp tuyến tìm điểm
    có gradient 'trong sáng - ngoài tối' mạnh nhất rồi fitLine (Huber) qua các điểm đó.
    4 đường thẳng cắt nhau cho 4 góc mới. Nếu kết quả đáng ngờ thì giữ tứ giác cũ.
    """
    q = order_points(quad)
    h, w = grad.h, grad.w
    D = D or max(3, int(min(h, w) * 0.025))
    offsets = np.arange(-D, D + 1)
    center = q.mean(axis=0)
    lines = []
    for i in range(4):
        a, b = q[i], q[(i + 1) % 4]
        n = np.array([-(b - a)[1], (b - a)[0]], np.float32)
        n /= np.linalg.norm(n) + 1e-9
        if np.dot((a + b) / 2 - center, n) < 0:
            n = -n

        ts = np.linspace(0.08, 0.92, 60)
        P = a[None, None, :] + ts[:, None, None] * (b - a)[None, None, :] \
            + offsets[None, :, None] * n[None, None, :]
        xi = P[..., 0].round().astype(int)
        yi = P[..., 1].round().astype(int)
        ok = (xi >= 1) & (xi < w - 1) & (yi >= 1) & (yi < h - 1)
        xi, yi = np.clip(xi, 0, w - 1), np.clip(yi, 0, h - 1)
        dn = grad.gx[yi, xi] * n[0] + grad.gy[yi, xi] * n[1]   
        dn = np.where(ok, dn, np.inf)
        k = dn.argmin(axis=1)
        best = dn[np.arange(len(ts)), k]
        keep = (best < -grad.thr) & (ok.mean(axis=1) >= 0.6)
        pts = P[np.arange(len(ts)), k][keep]
        if len(pts) < 15:
            lines.append(None)
            continue
        lines.append(cv2.fitLine(pts.astype(np.float32), cv2.DIST_HUBER, 0, 0.01, 0.01).ravel())

    new = []
    for i in range(4):
        prev_l = lines[i - 1] if lines[i - 1] is not None else _side_line(q[i - 1], q[i])
        cur_l = lines[i] if lines[i] is not None else _side_line(q[i], q[(i + 1) % 4])
        p = _line_intersection(prev_l, cur_l)
        if p is None or np.linalg.norm(p - q[i]) > 2.0 * D:
            return q
        new.append(p)
    new = order_points(np.array(new))
    if not cv2.isContourConvex(new.reshape(-1, 1, 2).astype(np.int32)):
        return q
    return new

def detect_document(image, return_debug=False):
    """
    Trả về 4 góc (float32, shape 4x2, thứ tự TL TR BR BL) trên ẢNH GỐC,
    hoặc None nếu không tìm được tứ giác đáng tin.
    """
    H, W = image.shape[:2]
    scale = WORK_HEIGHT / H
    small = cv2.resize(image, (max(1, int(W * scale)), WORK_HEIGHT), interpolation=cv2.INTER_AREA)
    gray = small if small.ndim == 2 else cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
    shape = gray.shape
    paper = _remove_text(gray)
    grad = _Grad(paper)

    valid = []                                  
    for src, quads in (("contour", _contour_candidates(gray, paper)),
                       ("lines", _line_candidates(paper))):
        for q in quads:
            if not _plausible(q, grad, shape):   
                continue
            q = refine_quad(q, grad)
            s, sup = _score(q, grad, shape)
            if s > 0:
                valid.append((s, sup, order_points(q), src))

    if not valid:
        return (None, None) if return_debug else None
    _, _, best, best_src = _pick(valid, shape)
    corners = order_points(best / scale)
    return (corners, best_src) if return_debug else corners


# Giữ tên cũ để main.py không phải sửa
def detect_with_strategy(image):
    corners = detect_document(image)
    # int32 để cv2.drawContours trong main.py vẽ được
    return None if corners is None else corners.round().astype(np.int32).reshape(-1, 1, 2)
