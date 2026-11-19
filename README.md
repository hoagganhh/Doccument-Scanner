# Doc Scanner 

The program accepts an image (or a live camera feed) containing a document, automatically detects the document's four corners, performs a perspective correction to transform it into a straight rectangle, and enhances the image to resemble a scan (in color, grayscale, or black and white).

---

## 1. Environment setup

The virtual environment `cv_env` is located in the parent directory (`Assignment/cv_env`).

```powershell
# from folder Assignment
.\cv_env\Scripts\Activate      
# hoặc: cv_env\Scripts\activate.bat   (cmd)
# hoặc: source cv_env/Scripts/activate (Git Bash)

cd doc_scanner
```

make new environment:

```powershell
python -m venv cv_env
.\cv_env\Scripts\Activate.ps1
pip install opencv-python numpy
pip install img2pdf pillow          # chỉ cần nếu dùng export/save.py để xuất PDF
```

Library: **opencv-python**, **numpy**. (In `cv_env` has imutils, scikit-image,
scipy, pillow, reportlab… but this code is not using.)

---

## 2. Commands run

> Run these command in folder `doc_scanner/`.
> Result always save in `doc_scanner/output/` (although run from any folder).

### 2.1. First mode: Scan still images

```powershell
python main.py -i test_images/<tên file ảnh>.jpg                  # mặc định chế độ đen-trắng (bw)
python main.py -i test_images/<tên file ảnh>.jpg -m color         # giữ màu, làm nét nhẹ
python main.py -i test_images/<tên file ảnh>.jpg -m grayscale     # ảnh xám, làm phẳng nền
python main.py -i test_images/<tên file ảnh>.jpg -d               # debug: hiện viền tài liệu tìm được
```

- Result: `output/<tên_ảnh>_scan.png`.
- if can not automatical detect, program will open window for mannual click **click the 4 corners of paper with the mouse**
  (xem mục 2.3).

### 2.2. Scan using camera (webcam / phone)

```powershell
python main.py                                          # webcam laptop (source 0)
python main.py -s 1                                     # webcam thứ 2 / DroidCam dạng webcam ảo
python main.py -s http://<ip điện thoại>:4747/video         # DroidCam qua Wi-Fi (dùng cái này) 
python main.py -s http://<ip điện thoại>:8080/video         # app IP Webcam (Android)
python main.py -s 1 -m grayscale                        # kết hợp với chế độ màu
```

Operation:
- A **green** border appears as soon as a document is detected; a progress bar fills up while the document is held steady.
- Hold the document **still for ~1 second** (12 frames) → it will **automatically capture** and save the image as `output/scan_ABC.png`
(files are numbered sequentially; existing files from previous runs are not overwritten).
- After a capture, the border turns **orange**—you must either swap in a new document, move the current one significantly, or remove it entirely before the system will trigger another automatic capture.

Keyboard shortcuts (the camera window must be in focus):

| Key     |  Functions |
|---------|------------|
| `SPACE` | Chụp ngay (nếu không thấy viền → chuyển sang chọn 4 góc bằng chuột) |
|   `M`   | Chọn 4 góc bằng chuột trên frame hiện tại |
|   `A`   | Bật / tắt tự chụp |
|   `R`   | Xoay kết quả 180° (khi đặt giấy ngược) |
| `Q` / `Esc`| Thoát |

if open cammera fail? Try `-s 1` or `-s 2`; with DroidCam via Wi-Fi close app DroidCam Client
(Only one program can use the camera at a time).

### 2.3. Select document corners manually ("Click 4 document corners")

| Operation | Functions |
|----------|-----------|
| Click chuột trái | Đặt góc (tối đa 4, thứ tự click không quan trọng) |
| `Enter` | Xác nhận (khi đủ 4 điểm) |
| `R` | Xóa và chọn lại |
| `Esc` | Hủy |

### 2.4. Testing using synthetic images

```powershell
python Synth_test.py
```

Sinh 4 ảnh giả lập (`test_images/synth_*.jpg`: nền tối nghiêng, xoay 40°, nền sáng,
phối cảnh mạnh) với 4 góc đã biết, chạy bộ phát hiện và in **sai số góc trung bình (px)**
cho từng trường hợp. Phải chạy từ trong `doc_scanner/` vì script ghi vào đường dẫn tương đối.

### 2.5. Command-line parameters of `main.py`

| Parameters | default | meanings |
|---------|----------|---------|
| `-i, --image` | — | Đường dẫn ảnh tĩnh. Không truyền → chạy chế độ camera |
| `-m, --mode` | `bw` | `color` / `grayscale` / `bw` |
| `-d, --debug` | tắt | Hiện contour tìm được (chỉ ảnh tĩnh) |
| `-s, --source` | `0` | Chỉ số webcam (`0`, `1`, …) hoặc URL luồng video |

---

## 3. Folder structure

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

## 4. Overall processing flow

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

## 5. Function and mechanism of each file

### 5.1. `main.py` 

- **Console configuration:** Set to UTF-8 to ensure Vietnamese characters display correctly on Windows.
- `OUTPUT_DIR`: Always set to `doc_scanner/output`, relative to the location of the `main.py` file.
- `show()`: Displays an image; automatically scales it down if its height exceeds 800px.
- `process_image(image, mode, debug, manual)`: The core pipeline—detection → (if detection fails and `manual=True`,
  allow manual corner selection) → (debug mode: draw detected contours) → perspective warp → image enhancement.
  Detection is performed on the **original image** (bypassing CLAHE), as CLAHE tends to diminish the contrast
  between the document and the background.
- `run_on_image(path, …)`: Loads an image and invokes `process_image` with manual corner selection enabled.

- **Camera mode:**
- `open_camera(source)`: For webcams, it attempts to initialize using backends in the order:
  DirectShow → MSMF → default, requesting a resolution of 1280×720. For URLs, it opens the stream directly.
  The buffer is set to 1 to minimize latency. 
- `detect_live(frame)`: Scales the frame down to a width of 640px for smoother detection,
  then maps the coordinates back to the original frame dimensions. 
- `run_webcam(mode, source)`: The main loop:

- **Tracking:** Smooths corner coordinates across frames (`SMOOTH = 0.5`). 
  If detection fails for up to 6 frames (`HOLD_FRAMES`), the previous contour is retained;
  if it remains undetected for more than 15 frames, the document is considered removed. 

- **Static detection:** If corner movement is less than 2% of the diagonal length (`STABLE_TOL`)
  over 12 consecutive frames (`STABLE_FRAMES`), the system triggers an automatic capture. 

- **Duplicate capture prevention:** After a capture, the system will only trigger another capture
  if the contour shifts by more than 10% or if the document is removed from the frame.

- **Capture:** Freeze the current frame, apply warping and enhancement at the **original resolution**
(`scan_with_corners`), and save as `scan_XXX.png` (`save_scan`). 

- **Interface:** Green/orange borders, progress bar, status line, and the text "DA LUU!" 
(OpenCV’s `putText` does not support characters with diacritics). 
- If a frame cannot be read for more than 30 consecutive attempts → report a loss of signal and exit.

### 5.2. `scanner/detect.py` — detect the 4 corners of a document (core)

The main function `detect_document(image)` returns 4 corners as `float32 (4×2)`— in the order of top-left (TL), top-right (TR), 
bottom-right (BR), and bottom-left (BL) — relative to the original image, or `None`. 
The `detect_with_strategy(image)` function acts as a wrapper, returning the coordinates as 
`int32 (4×1×2)` so they can be used directly with `cv2.drawContours`.

Steps:

1. **Resizing & text removal* — resize to a height of 500px (`WORK_HEIGHT`) and convert to grayscale;
`_remove_text()` employs *morphological closing* with a large kernel (~6% of the image dimension) to fill in the text strokes,
→ leaving only large, contiguous regions (such as paper, a tabletop, or the background).
2. **Generating quadrilateral candidates** via two complementary methods:
- **Contours** (`_contour_candidates`): derived from various binary maps—including Canny edge detection with two fixed threshold sets, an automated Canny approach (`_auto_canny`, based on the 97th percentile of gradient magnitudes), and brightness-based segmentation using Otsu’s method (applied in one stage for paper against a dark background, and in two stages for paper against a light table). Each significant contour is approximated into a four-vertex polygon using `approxPolyDP`, with the epsilon parameter iteratively increased (`_quad_from_contour`). 
- **Hough lines** (`_line_candidates`): extracting up to 14 of the most prominent lines and filtering out duplicates; pairs of nearly parallel lines (with an angular deviation > 45°) are combined to form quadrilaterals. This is particularly useful when the edge of the paper is adjacent to another object, preventing the formation of a closed contour. A tolerance of up to 12% (`OUTSIDE_TOL`) is permitted for vertices falling outside the frame—accounting for instances where the edges of the paper are cropped.
3. **Preliminary filtering** (`_plausible`): area 10–99% of the image, convex, interior angles between 35° and 145°,
and an average edge support value ≥ 0.3.
4. **Refinement** (`refine_quad`): For each edge, search along the normal vector to locate the point with the strongest "bright-to-dark" gradient. Apply `fitLine` (using the Huber loss function) to these points, then determine the four new corners by finding the intersections of the four resulting lines. If the result appears questionable (e.g., corners are excessively skewed or the shape is non-convex), retain the original quadrilateral.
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
