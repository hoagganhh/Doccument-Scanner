# Document Scanner & AR Image Replacement on Flat Surfaces

Course project (CO3057, Digital Image Processing and Computer Vision). One code base, two parts that share one homography model:

| Part | Author | What it does | Entry points |
|---|---|---|---|
| **A. Document Scanner** | Person 1 | detects the 4 corners of a document, removes the perspective and enhances it like a scan | `main.py`, `scanner/`, `export/` |
| **B. AR Image Replacement** | Person 2 | recognises a known planar surface (book cover, poster) in video, tracks it and replaces its image, keeping the hand in front | `ar/`, `ar_main.py`, `tools/` |
| Shared | both | menu that runs either part, or uses a fresh scan as the replacement | `app.py` |

---

## 1. Quick start

```powershell
python -m venv cv_env
.\cv_env\Scripts\Activate.ps1
pip install -r requirements.txt        # opencv-python>=4.8, numpy>=1.24
pip install img2pdf pillow             # optional: only for export/save.py (PDF)

python app.py                          # menu: 1) Scan  2) AR  3) AR with the latest scan as replacement
python app.py scan -s 0 -m color       # scan directly
python app.py ar   -r ar_data/<reference>.png -p scan --occlusion skin     # AR needs your own reference image
```

In the menu, options 2 and 3 ask for the path of the reference image (and of the replacement image for option 2). `app.py` option `--occlusion` takes `off`, `diff`, `skin` or `both`; `-p scan` uses the newest `output/scan_*.png` as the replacement image (task 4.2).

## 2. Folder structure

```
Doccument-Scanner/
├── app.py                  # Menu: Scan / AR / AR with scan                  [shared]
├── main.py                 # Scanner: CLI, still images, camera loop         [Part A]
├── Synth_test.py           # Scanner: synthetic test of the corner detector  [Part A]
├── scanner/  detect.py warp.py enhance.py manual.py                          [Part A]
├── export/   save.py                                                         [Part A]
├── ar_data/                # your AR inputs: reference / replacement images, recorded clips (git-ignored, like test_images/)
├── ar_main.py              # AR: CLI "image" and "live"                      [Part B]
├── ar/       features.py matcher.py overlay.py occlusion.py tracker.py
│             realtime.py utils.py                                            [Part B]
├── tools/    make_synthetic_ar_video.py  benchmark.py  record_raw.py  check_video_writer.py
├── test_images/            # test images of the scanner
├── output/                 # results of both parts (scan_*.png, ar_result.png)
├── requirements.txt
└── README.md               # this file
```

---

# Part A. Document Scanner (Person 1)

The program accepts an image (or a live camera feed) containing a document, automatically detects the document's four corners, performs a perspective correction to transform it into a straight rectangle, and enhances the image to resemble a scan (in color, grayscale, or black and white).

### A1. Environment setup (scanner only; see section 2 for the shared setup)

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

### A2. Commands run

> Run these command in folder `doc_scanner/`.
> Result always save in `doc_scanner/output/` (although run from any folder).

#### A2.1. First mode: Scan still images

```powershell
python main.py -i test_images/<tên file ảnh>.jpg                  # mặc định chế độ đen-trắng (bw)
python main.py -i test_images/<tên file ảnh>.jpg -m color         # giữ màu, làm nét nhẹ
python main.py -i test_images/<tên file ảnh>.jpg -m grayscale     # ảnh xám, làm phẳng nền
python main.py -i test_images/<tên file ảnh>.jpg -d               # debug: hiện viền tài liệu tìm được
```

- Result: `output/<tên_ảnh>_scan.png`.
- if can not automatical detect, program will open window for mannual click **click the 4 corners of paper with the mouse**
  (xem mục 2.3).

#### A2.2. Scan using camera (webcam / phone)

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

#### A2.3. Select document corners manually ("Click 4 document corners")

| Operation | Functions |
|----------|-----------|
| Click chuột trái | Đặt góc (tối đa 4, thứ tự click không quan trọng) |
| `Enter` | Xác nhận (khi đủ 4 điểm) |
| `R` | Xóa và chọn lại |
| `Esc` | Hủy |

#### A2.4. Testing using synthetic images

```powershell
python Synth_test.py
```

Sinh 4 ảnh giả lập (`test_images/synth_*.jpg`: nền tối nghiêng, xoay 40°, nền sáng,
phối cảnh mạnh) với 4 góc đã biết, chạy bộ phát hiện và in **sai số góc trung bình (px)**
cho từng trường hợp. Phải chạy từ trong `doc_scanner/` vì script ghi vào đường dẫn tương đối.

#### A2.5. Command-line parameters of `main.py`

| Parameters | default | meanings |
|---------|----------|---------|
| `-i, --image` | — | Đường dẫn ảnh tĩnh. Không truyền → chạy chế độ camera |
| `-m, --mode` | `bw` | `color` / `grayscale` / `bw` |
| `-d, --debug` | tắt | Hiện contour tìm được (chỉ ảnh tĩnh) |
| `-s, --source` | `0` | Chỉ số webcam (`0`, `1`, …) hoặc URL luồng video |

---

### A3. Folder structure (scanner files only; whole project: section 2)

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

### A4. Overall processing flow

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

### A5. Function and mechanism of each file

#### A5.1. `main.py` 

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

#### A5.2. `scanner/detect.py` — detect the 4 corners of a document (core)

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

#### A5.3. `scanner/warp.py` — nắn phối cảnh

- `four_point_transform(image, pts)` — sắp góc, tính kích thước đích, dùng
  `getPerspectiveTransform` + `warpPerspective` biến tứ giác thành hình chữ nhật thẳng.
- `crop_border(img, frac=0.015)` — cắt 1.5% mỗi cạnh để bỏ phần nền còn sót ở mép.

#### A5.4. `scanner/enhance.py` — hậu xử lý ảnh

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

#### A5.5. `scanner/manual.py` — chọn góc thủ công

- `select_corners(image)` — mở cửa sổ (ảnh thu nhỏ về cao ≤ 800px), click 4 điểm, vẽ điểm
  đánh số và đa giác nối. Trả về tọa độ đã đổi về ảnh gốc (`int32 4×1×2`) hoặc `None` nếu
  bấm `Esc`. Thứ tự click không quan trọng vì `warp` sẽ tự sắp lại.

#### A5.6. `export/save.py` — lưu kết quả (tiện ích phụ)

- `save_png(image, out_dir, filename)` — tạo thư mục và lưu PNG.
- `save_pdf(images, out_path)` — gộp nhiều ảnh scan thành một PDF bằng `img2pdf` + Pillow
  (báo cần `pip install img2pdf` nếu thiếu).
- **Lưu ý:** module này hiện **chưa được `main.py` gọi**; `main.py` tự lưu PNG bằng `cv2.imwrite`.

#### A5.7. `Synth_test.py` — kiểm thử tổng hợp

- Tạo một "trang giấy" trắng 800×1100 có chữ và khung giả lập.
- Với 4 kịch bản, warp trang giấy lên nền có vân nhiễu theo 4 góc biết trước, thêm bóng đổ
  ngang, lưu ra `test_images/synth_<tên>.jpg`.
- Gọi `detect_document` và so với góc thật → in sai số trung bình (px), hoặc
  "KHÔNG TÌM THẤY".

---

### A6. Mẹo để quét tốt

- Đặt giấy trên nền **tương phản** (giấy trắng trên bàn tối là tốt nhất).
- Để thấy đủ cả 4 góc; tránh tay che mép giấy.
- Ánh sáng đều; bóng đổ nhẹ được xử lý nhưng bóng gắt có thể làm hỏng chế độ `bw`.
- Ảnh khó tự phát hiện → dùng chọn góc thủ công (`M` khi chạy camera, hoặc tự hiện khi quét ảnh tĩnh).

---

# Part B. AR Image Replacement (Person 2)

Replaces the image on a flat surface (poster, book cover) with another image in real time. The surface is recognised with SIFT/ORB features and RANSAC, followed by KLT tracking between detections, and the replacement is warped with the homography and blended with a feathered edge. An occlusion mask keeps the hand in front of the picture. Like Part A, it has no built-in input images: you provide the reference and replacement images (`-r`, `-p`). Put your own images and recorded clips in `ar_data/` (git-ignored, like `test_images/` of Part A); results go to `output/`. Part B does not modify any file of Part A.

### B1. Files

| File | Task | Role |
|---|---|---|
| `ar/features.py` | 3.2 | SIFT / ORB / AKAZE behind one interface |
| `ar/matcher.py` | 3.3, 3.4 | matching, ratio test, RANSAC homography, validity checks of H |
| `ar/overlay.py` | 3.4 | warp + feathered blend (`replace`, fast `Overlayer` for video) |
| `ar/occlusion.py` | 3.5 | keeps occluders (hands): in-plane difference mask and skin mask |
| `ar/tracker.py` | 3.6 | periodic detection + KLT optical flow + RANSAC + corner smoothing (`PlanarTracker`) |
| `ar/realtime.py` | 3.6, 3.7 | camera/video loop, HUD, video and CSV logging |
| `ar_main.py` | 4.2 | CLI `image` and `live` |
| `app.py` | 4.1 | unified menu |
| `tools/make_synthetic_ar_video.py` | 5.3 | synthetic video with ground truth |
| `tools/benchmark.py` | 3.7, 5.3, 5.4 | replays a clip with SIFT/ORB under normal and dark light, writes a CSV |
| `tools/record_raw.py` | — | records a raw webcam clip for repeatable experiments |
| `tools/check_video_writer.py` | — | checks that OpenCV can write mp4/avi on this machine |

### B2. Commands

```powershell
# one image
python ar_main.py image -i frame.jpg -r ar_data/<reference>.png -p ar_data/<replacement>.png -d

# webcam, with options
python ar_main.py live -s 0 -r ar_data/<reference>.png -p ar_data/<replacement>.png --detector sift --occlusion skin
python ar_main.py live -s 0 -r ar_data/<reference2>.png -p ar_data/<replacement>.png --detector sift

# a video file, saved with a log
python ar_main.py live -s ar_data/<clip>.mp4 -r ar_data/<reference>.png -p ar_data/<replacement>.png --detector sift --occlusion both --save output/run.mp4 --log output/run.csv --no-display

# the newest scan of Part A as the replacement
python ar_main.py live -r ar_data/<reference>.png -p scan

# synthetic video with ground truth, and the benchmark
python tools/make_synthetic_ar_video.py --ref ar_data/<reference>.png --out ar_data/synth --occlude
python tools/benchmark.py --clip ar_data/<clip>.mp4 --ref ar_data/<reference>.png --rep ar_data/<replacement>.png --name Campus --out bench_v2.csv
```

| Option | default | meaning |
|---|---|---|
| `-r, --reference` | **required** | flat, sharp, frontal image of the surface to replace (your own photo) |
| `-p, --replacement` | **required** | image to show, or `scan` for the newest `output/scan_*.png` |
| `--detector` | `orb` | `orb`, `sift`, `akaze`. **`sift` is recommended** (see B4) |
| `--fit` | `cover` | how the replacement is fitted: `cover`, `stretch`, `contain` |
| `--occlusion` | `off` | `off`, `diff`, `skin`, `both` |
| `-s, --source` | `0` | webcam index, video file or URL |
| `--save`, `--log` | — | write the result video / a per-frame CSV log |
| `--no-display`, `--max-frames`, `--loop` | — | headless run, frame limit, loop a file |

Keys in the live window: `Q`/`Esc` quit, `O` occlusion on/off, `D` debug overlay on/off, `R` force a new detection, `S` save the current frame to `output/`, `SPACE` pause.

### B3. Choosing a reference image

- Use a frontal, sharp photo with a lot of texture. Plain text on a plain background gives few keypoints.
- Avoid regular stripes. On the Campus cover, matches shifted by one stripe gave errors of 8–35 px with the full cover; cropping to the bottom 45% (logo and stripes) reduced them to 0.9–3.7 px. This is why the Campus reference used in the experiments is a crop.
- Glossy covers produce glare, which removes keypoints in the bright area.

### B4. Results (summary; details in the report)

Synthetic video (960×540, 150 frames, known homography), mean corner error:

| Configuration | Tracking | Mean error | Time per frame |
|---|---|---|---|
| SIFT + KLT | 100% | 2.4 px | 11 ms |
| ORB + KLT | 100% | 3.5 px | 4 ms |
| SIFT, detect every frame | 100% | 2.4 px | 129 ms |

Most of the 2–3 px is the lag of the corner smoothing (`smooth=0.3`); with `smooth=0` the error is 0.75 px.

Real clips (477 frames Campus, 488 frames ABC), percentage of frames with a measured H:

| Setting | Campus | ABC | Dark light (simulated), with brightness normalisation |
|---|---|---|---|
| SIFT | 75% | 72% | 82% / 82% |
| ORB 3000 keypoints, 960 px | 75% | 71% | 70% / 63% |
| ORB default (1000 keypoints, 640 px) | 1% | 7% | 0% |

Without brightness normalisation every detector gives 0% in the dark. The normalisation (percentile stretch) is the option `normalize=True` of `PlanarTracker`; it is used by `tools/benchmark.py` and is not a command-line flag. Speed of the live program: 40–59 fps on Campus (SIFT), 23 fps on ABC.

Occlusion (synthetic occluder, mask IoU): `diff` 0.51, `skin` 0.70, `both` 0.56. On real frames with both hands on the cover, `skin` is the only mode that kept the hands in front of the picture; `diff` and `both` hid them. `both` was added because `diff` produced false blobs where the printed cover showed through. Recommended: `--occlusion skin` when hands are on the surface, `off` for the cleanest look.

### B5. Known limits

- A homography is exact only for a plane. Bent covers make the overlay ripple at strong tilt or rotation.
- Local shadows or lighting changes can be treated as occluders by `diff`; an occluder with the colour of the surface is not found.
- Skin detection uses fixed YCrCb thresholds and depends on lighting and skin tone.
- The ORB default parameters are too small for real webcam clips; use `--detector sift` or increase the keypoints and processing width.
- Evaluation covers only two surfaces and one recording of each; low light was simulated; there is no ground truth on real video.
