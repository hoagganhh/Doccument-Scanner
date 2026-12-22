"""Tiện ích đọc/ghi ảnh an toàn với đường dẫn có dấu tiếng Việt trên Windows.

cv2.imread / cv2.imwrite không xử lý được đường dẫn non-ASCII trên Windows,
nên đọc/ghi qua numpy (fromfile / tofile) thay thế.
"""
from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tif", ".tiff"}


def imread(path, flags=cv2.IMREAD_COLOR):
    """Đọc ảnh; trả về None nếu không đọc được."""
    path = Path(path)
    try:
        data = np.fromfile(str(path), dtype=np.uint8)
    except OSError:
        return None
    if data.size == 0:
        return None
    return cv2.imdecode(data, flags)


def imwrite(path, img, params=None) -> bool:
    """Ghi ảnh (tự tạo thư mục cha). Định dạng lấy theo đuôi file."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    ext = path.suffix if path.suffix else ".png"
    ok, buf = cv2.imencode(ext, img, params or [])
    if not ok:
        return False
    buf.tofile(str(path))
    return True


def list_images(path):
    """Trả về danh sách ảnh: nếu path là file thì [file], nếu là thư mục thì mọi ảnh trong đó."""
    path = Path(path)
    if path.is_file():
        return [path]
    return sorted(p for p in path.iterdir() if p.suffix.lower() in IMAGE_EXTS)
