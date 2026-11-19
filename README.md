# Doc Scanner — Quét tài liệu bằng OpenCV

Chương trình nhận ảnh chụp (hoặc luồng camera) có chứa một tờ giấy, tự tìm 4 góc tài liệu,
nắn phối cảnh về hình chữ nhật thẳng rồi làm sạch ảnh giống bản scan (màu / xám / đen-trắng).

---

## 1. Cài đặt môi trường

Môi trường ảo `cv_env` nằm ở thư mục cha (`Assignment/cv_env`).

```powershell
# Từ thư mục Assignment
.\cv_env\Scripts\Activate      
# hoặc: cv_env\Scripts\activate.bat   (cmd)
# hoặc: source cv_env/Scripts/activate (Git Bash)

cd doc_scanner
```

Nếu tạo môi trường mới:

```powershell
python -m venv cv_env
.\cv_env\Scripts\Activate.ps1
pip install opencv-python numpy
pip install img2pdf pillow          # chỉ cần nếu dùng export/save.py để xuất PDF
```

Thư viện bắt buộc: **opencv-python**, **numpy**. (Trong `cv_env` còn có imutils, scikit-image,
scipy, pillow, reportlab… nhưng mã hiện tại không dùng tới.)

---

## 2. Các lệnh chạy

> Chạy các lệnh dưới đây trong thư mục `doc_scanner/`.
> Kết quả luôn được lưu vào `doc_scanner/output/` (dù chạy từ thư mục nào).

### 2.1. Quét ảnh tĩnh

```powershell
python main.py -i test_images/test1.jpg                 # mặc định chế độ đen-trắng (bw)
python main.py -i test_images/test1.jpg -m color        # giữ màu, làm nét nhẹ
python main.py -i test_images/test1.jpg -m grayscale    # ảnh xám, làm phẳng nền
python main.py -i test_images/test1.jpg -d              # debug: hiện viền tài liệu tìm được
```

- Kết quả: `output/<tên_ảnh>_scan.png`, đồng thời hiện cửa sổ `Result` (bấm phím bất kỳ để đóng).
- Nếu không tự tìm được viền, chương trình mở cửa sổ cho **click 4 góc bằng chuột**
  (xem mục 2.3).

### 2.2. Quét bằng camera (webcam / điện thoại)

```powershell
python main.py                                          # webcam laptop (source 0)
python main.py -s 1                                     # webcam thứ 2 / DroidCam dạng webcam ảo
python main.py -s http://<ip điện thoại>:4747/video         # DroidCam qua Wi-Fi
python main.py -s http://<ip điện thoại>:8080/video         # app IP Webcam (Android)
python main.py -s 1 -m grayscale                        # kết hợp với chế độ màu
```

Hoạt động:
- Viền **xanh lá** hiện trực tiếp khi phát hiện tài liệu; thanh tiến trình đầy dần khi giữ yên.
- Giữ tài liệu **đứng yên ~1 giây** (12 frame) → **tự chụp**, lưu `output/scan_ABC.png`
  (đánh số tiếp nối, không ghi đè lần chạy trước).
- Sau khi chụp, viền chuyển **cam** — cần đổi tờ khác / di chuyển nhiều / lấy giấy ra
  thì mới tự chụp lại.

Phím tắt (cửa sổ camera phải đang được focus):

| Phím | Chức năng |
|------|-----------|
| `SPACE` | Chụp ngay (nếu không thấy viền → chuyển sang chọn 4 góc bằng chuột) |
| `M` | Chọn 4 góc bằng chuột trên frame hiện tại |
| `A` | Bật / tắt tự chụp |
| `R` | Xoay kết quả 180° (khi đặt giấy ngược) |
| `Q` / `Esc` | Thoát |

Mở camera thất bại? Thử `-s 1` hoặc `-s 2`; với DroidCam qua Wi-Fi hãy đóng app DroidCam Client
trên PC trước (mỗi lúc chỉ một chương trình dùng được camera).

### 2.3. Chọn góc thủ công (cửa sổ "Click 4 goc tai lieu")

| Thao tác | Chức năng |
|----------|-----------|
| Click chuột trái | Đặt góc (tối đa 4, thứ tự click không quan trọng) |
| `Enter` | Xác nhận (khi đủ 4 điểm) |
| `R` | Xóa và chọn lại |
| `Esc` | Hủy |

### 2.4. Kiểm thử bằng ảnh tổng hợp

```powershell
python Synth_test.py
```

Sinh 4 ảnh giả lập (`test_images/synth_*.jpg`: nền tối nghiêng, xoay 40°, nền sáng,
phối cảnh mạnh) với 4 góc đã biết, chạy bộ phát hiện và in **sai số góc trung bình (px)**
cho từng trường hợp. Phải chạy từ trong `doc_scanner/` vì script ghi vào đường dẫn tương đối.

### 2.5. Tham số dòng lệnh của `main.py`

| Tham số | Mặc định | Ý nghĩa |
|---------|----------|---------|
| `-i, --image` | — | Đường dẫn ảnh tĩnh. Không truyền → chạy chế độ camera |
| `-m, --mode` | `bw` | `color` / `grayscale` / `bw` |
| `-d, --debug` | tắt | Hiện contour tìm được (chỉ ảnh tĩnh) |
| `-s, --source` | `0` | Chỉ số webcam (`0`, `1`, …) hoặc URL luồng video |

---

## 3. Cấu trúc thư mục

```
doc_scanner/
├── main.py            # Điểm vào: CLI, xử lý ảnh tĩnh, vòng lặp camera
├── Synth_test.py      # Kiểm thử bộ phát hiện bằng ảnh tổng hợp
├── scanner/
│   ├── detect.py      # Phát hiện 4 góc tài liệu (phần cốt lõi)
│   ├── warp.py        # Nắn phối cảnh 4 điểm + cắt viền
│   ├── enhance.py     # Hậu xử lý: color / grayscale / bw
│   └── manual.py      # Giao diện click chọn 4 góc bằng chuột
├── export/
│   └── save.py        # Tiện ích lưu PNG / gộp PDF (chưa được main.py gọi)
├── test_images/       # Ảnh thử (test1-3.jpg, synth_*.jpg)
└── output/            # Kết quả quét
```

---

## 4. Luồng xử lý tổng thể

```
Ảnh / frame camera
      │
      ▼
detect.detect_with_strategy()  ── không thấy ──►  manual.select_corners()  (click 4 góc)
      │ 4 góc
      ▼
warp.four_point_transform()     nắn phối cảnh → hình chữ nhật, cắt 1.5% viền
      │
      ▼
enhance.enhance_scanned(mode)   color | grayscale | bw
      │
      ▼
output/*.png
```

---

## 5. Chức năng và cơ chế từng file

### 5.1. `main.py` — điểm vào chương trình

- **Cấu hình console** UTF-8 để in tiếng Việt không lỗi trên Windows.
- `OUTPUT_DIR` — luôn là `doc_scanner/output`, tính theo vị trí file `main.py`.
- `show()` — hiển thị ảnh, tự thu nhỏ nếu cao hơn 800px.
- `process_image(image, mode, debug, manual)` — pipeline chung: detect → (nếu thất bại và
  `manual=True` thì chọn góc tay) → (debug: vẽ viền) → warp → enhance.
  Phát hiện trên **ảnh gốc**, không qua CLAHE, vì CLAHE làm mờ chênh lệch giấy/nền.
- `run_on_image(path, …)` — đọc ảnh rồi gọi `process_image` với chọn góc tay bật.
- **Chế độ camera:**
  - `open_camera(source)` — webcam số thử lần lượt backend DirectShow → MSMF → mặc định,
    xin độ phân giải 1280×720; URL thì mở trực tiếp. Đặt buffer = 1 để giảm trễ.
  - `detect_live(frame)` — thu nhỏ frame về rộng 640px để detect cho mượt, rồi phóng tọa độ
    về frame gốc.
  - `run_webcam(mode, source)` — vòng lặp chính:
    - **Theo dõi:** làm mượt tọa độ góc giữa các frame (`SMOOTH = 0.5`); detect trượt
      ≤ 6 frame (`HOLD_FRAMES`) vẫn giữ viền cũ; mất > 15 frame coi như đã lấy giấy ra.
    - **Phát hiện đứng yên:** góc xê dịch < 2% đường chéo (`STABLE_TOL`) trong
      12 frame liên tiếp (`STABLE_FRAMES`) → tự chụp.
    - **Chống chụp lặp:** sau khi chụp, chỉ chụp lại khi viền dịch > 10% hoặc giấy biến mất.
    - **Chụp:** đóng băng frame hiện tại, warp + enhance ở **độ phân giải gốc**
      (`scan_with_corners`), lưu `scan_XXX.png` (`save_scan`).
    - **Giao diện:** viền xanh/cam, thanh tiến trình, dòng trạng thái, chữ "DA LUU!"
      (putText của OpenCV không hỗ trợ chữ có dấu).
  - Không đọc được frame > 30 lần liên tiếp → báo mất tín hiệu và thoát.

### 5.2. `scanner/detect.py` — phát hiện 4 góc tài liệu (cốt lõi)

Hàm chính `detect_document(image)` trả về 4 góc `float32 (4×2)` theo thứ tự TL, TR, BR, BL
trên ảnh gốc, hoặc `None`. `detect_with_strategy(image)` bọc lại, trả về `int32 (4×1×2)`
để dùng trực tiếp với `cv2.drawContours`.

Các bước:

1. **Thu nhỏ & xóa chữ** — resize về cao 500px (`WORK_HEIGHT`), chuyển xám,
   `_remove_text()` dùng *morphological closing* kernel lớn (~6% cạnh ảnh) để lấp nét chữ
   → chỉ còn các mảng lớn (giấy, bàn, nền).
2. **Sinh ứng viên tứ giác** bằng 2 cách bổ trợ:
   - **Contour** (`_contour_candidates`): từ nhiều bản đồ nhị phân — Canny 2 bộ ngưỡng cố định,
     Canny ngưỡng tự động (`_auto_canny`, theo phân vị 97% độ lớn gradient), và tách độ sáng
     bằng Otsu 1 tầng (giấy vs nền tối) + 2 tầng (giấy vs bàn sáng). Mỗi contour lớn được
     xấp xỉ về đúng 4 đỉnh bằng `approxPolyDP` với epsilon tăng dần (`_quad_from_contour`).
   - **Đường thẳng Hough** (`_line_candidates`): lấy tối đa 14 đường mạnh nhất, loại đường
     trùng; ghép 2 cặp đường gần song song (lệch nhau > 45°) thành tứ giác. Hữu ích khi mép
     giấy dính với vật khác nên không tạo contour khép kín. Cho phép góc nằm ngoài khung
     tối đa 12% (`OUTSIDE_TOL`) — trường hợp tờ giấy bị cắt mép.
3. **Lọc sơ bộ** (`_plausible`): diện tích 10–99% ảnh, lồi, góc trong 35–145°,
   độ hỗ trợ mép trung bình ≥ 0.3.
4. **Tinh chỉnh** (`refine_quad`): với mỗi cạnh, dò dọc pháp tuyến tìm điểm có gradient
   "trong sáng → ngoài tối" mạnh nhất, `fitLine` (Huber) qua các điểm đó, giao 4 đường thẳng
   ra 4 góc mới. Kết quả đáng ngờ (góc lệch quá xa, không lồi) → giữ tứ giác cũ.
5. **Chấm điểm** (`_score`), dùng cùng một thước đo cho mọi ứng viên:
   - Ràng buộc hình học chặt: diện tích 12–98%, lồi, góc trong 45–135°, cạnh ngắn nhất ≥ 15%.
   - **Độ hỗ trợ mép** (`_Grad.side_support`): lấy 48 điểm dọc mỗi cạnh, kiểm tra gradient
     theo pháp tuyến hướng ra ngoài có phải mép "trong sáng – ngoài tối" không (1 điểm;
     mép ngược cực tính như gáy sách = 0.5 điểm). Ngưỡng gradient thích nghi theo độ tương phản.
   - Loại nếu có cạnh hỗ trợ < 0.25 hoặc trung bình < 0.55.
   - Điểm = `diện_tích × (hỗ_trợ_trung_bình)³` → ưu tiên mép rõ hơn là vùng to.
   - Khối chữ, khung bảng, mép bàn không thỏa điều kiện mép giấy nên bị loại.
6. **Chọn** (`_pick`): lấy ứng viên điểm cao nhất; nếu có tứ giác **nằm gọn bên trong**,
   nhỏ hơn rõ rệt (< 85%) và mép rõ không kém → chọn tứ giác bên trong (ví dụ tờ giấy đặt trên
   tấm lót chuột / bìa hồ sơ). Lặp đến khi không còn tứ giác lồng nhau.
7. Phóng tọa độ về ảnh gốc.

Hàm tiện ích dùng chung:
- `order_points(pts)` — sắp 4 điểm TL, TR, BR, BL theo **góc quanh tâm** (ổn định cả khi
  tài liệu xoay ~45°), rồi xoay vòng để điểm có `x+y` nhỏ nhất đứng đầu.
- `compute_output_size(rect)` — chiều rộng/cao ảnh đầu ra = cạnh dài nhất của mỗi cặp cạnh đối.

### 5.3. `scanner/warp.py` — nắn phối cảnh

- `four_point_transform(image, pts)` — sắp góc, tính kích thước đích, dùng
  `getPerspectiveTransform` + `warpPerspective` biến tứ giác thành hình chữ nhật thẳng.
- `crop_border(img, frac=0.015)` — cắt 1.5% mỗi cạnh để bỏ phần nền còn sót ở mép.

### 5.4. `scanner/enhance.py` — hậu xử lý ảnh

- `enhance_scanned(warped, mode)`:
  - **`color`** — giữ màu, làm nét bằng *unsharp mask* (`1.5·ảnh − 0.5·Gaussian`).
  - **`grayscale`** — chuyển xám → làm phẳng nền → CLAHE tăng tương phản cục bộ.
  - **`bw`** — chuyển xám → làm phẳng nền → *adaptive threshold* Gaussian (kích thước block
    tỉ lệ theo ảnh) → xóa các chấm nhiễu < 4 pixel bằng connected components.
- `_flatten_background(gray)` — ước lượng "màu giấy" tại mỗi điểm bằng closing kernel lớn
  (xóa chữ) + median blur, rồi **chia ảnh cho nền** → giấy trắng đều, mất bóng đổ và ánh sáng
  không đều.
- `enhance_input(image)` — CLAHE trên kênh L (LAB). Hiện **không dùng** trước bước detect
  nữa vì làm giảm chênh lệch giấy/nền.

### 5.5. `scanner/manual.py` — chọn góc thủ công

- `select_corners(image)` — mở cửa sổ (ảnh thu nhỏ về cao ≤ 800px), click 4 điểm, vẽ điểm
  đánh số và đa giác nối. Trả về tọa độ đã đổi về ảnh gốc (`int32 4×1×2`) hoặc `None` nếu
  bấm `Esc`. Thứ tự click không quan trọng vì `warp` sẽ tự sắp lại.

### 5.6. `export/save.py` — lưu kết quả (tiện ích phụ)

- `save_png(image, out_dir, filename)` — tạo thư mục và lưu PNG.
- `save_pdf(images, out_path)` — gộp nhiều ảnh scan thành một PDF bằng `img2pdf` + Pillow
  (báo cần `pip install img2pdf` nếu thiếu).
- **Lưu ý:** module này hiện **chưa được `main.py` gọi**; `main.py` tự lưu PNG bằng `cv2.imwrite`.

### 5.7. `Synth_test.py` — kiểm thử tổng hợp

- Tạo một "trang giấy" trắng 800×1100 có chữ và khung giả lập.
- Với 4 kịch bản, warp trang giấy lên nền có vân nhiễu theo 4 góc biết trước, thêm bóng đổ
  ngang, lưu ra `test_images/synth_<tên>.jpg`.
- Gọi `detect_document` và so với góc thật → in sai số trung bình (px), hoặc
  "KHÔNG TÌM THẤY".

---

## 6. Mẹo để quét tốt

- Đặt giấy trên nền **tương phản** (giấy trắng trên bàn tối là tốt nhất).
- Để thấy đủ cả 4 góc; tránh tay che mép giấy.
- Ánh sáng đều; bóng đổ nhẹ được xử lý nhưng bóng gắt có thể làm hỏng chế độ `bw`.
- Ảnh khó tự phát hiện → dùng chọn góc thủ công (`M` khi chạy camera, hoặc tự hiện khi quét ảnh tĩnh).
