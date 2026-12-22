# Document Scanner & AR Image Replacement on Flat Surfaces

Course project (CO3057, Digital Image Processing and Computer Vision). One code base, two parts that share one homography model:

| Part | Author | What it does | Entry points |
|---|---|---|---|
| **A. Document Scanner** | Hoàng Anh | detects the 4 corners of a document, removes the perspective and enhances it like a scan | `main.py`, `scanner/`, `export/` |
| **B. AR Image Replacement** | Đăng Hào | recognises a known planar surface (book cover, poster) in video, tracks it and replaces its image, keeping the hand in front | `ar/`, `ar_main.py`, `tools/` |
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

# Part A. Document Scanner (Hoàng Anh)

The program accepts an image (or a live camera feed) containing a document, automatically detects the document's four corners, performs a perspective correction to transform it into a straight rectangle, and enhances the image to resemble a scan (in color, grayscale, or black and white).

### A1. Environment setup

See section 1 for the shared setup (`pip install -r requirements.txt`). The scanner only needs
**opencv-python** and **numpy**; `img2pdf` and `pillow` are needed only if you use `export/save.py` to write PDFs.

---

### A2. Commands run

> Run these commands from the repository root.
> Results are always saved in `output/` (even if you run from another folder).

#### A2.1. First mode: Scan still images

```powershell
python main.py -i test_images/<image-name>.jpg                  # default mode: black and white (bw)
python main.py -i test_images/<image-name>.jpg -m color         # keep the colour, light sharpening
python main.py -i test_images/<image-name>.jpg -m grayscale     # greyscale, flattened background
python main.py -i test_images/<image-name>.jpg -d               # debug: show the detected document border
```

- Result: `output/<image-name>_scan.png`.
- If the document cannot be detected automatically, the program opens a window where you **click the 4 corners of the paper with the mouse**
  (see section A2.3).

#### A2.2. Scan using camera (webcam / phone)

```powershell
python main.py                                          # laptop webcam (source 0)
python main.py -s 1                                     # second webcam / DroidCam as a virtual webcam
python main.py -s http://<phone-ip>:4747/video          # DroidCam over Wi-Fi (recommended)
python main.py -s http://<phone-ip>:8080/video          # IP Webcam app (Android)
python main.py -s 1 -m grayscale                        # combine with a colour mode
```

Operation:
- A **green** border appears as soon as a document is detected; a progress bar fills up while the document is held steady.
- Hold the document **still for ~1 second** (12 frames) → it will **automatically capture** and save the image as `output/scan_ABC.png`
(files are numbered sequentially; existing files from previous runs are not overwritten).
- After a capture, the border turns **orange**—you must either swap in a new document, move the current one significantly, or remove it entirely before the system will trigger another automatic capture.

Keyboard shortcuts (the camera window must be in focus):

| Key     |  Function |
|---------|------------|
| `SPACE` | Capture now (if no border is visible → switches to picking the 4 corners with the mouse) |
|   `M`   | Pick the 4 corners with the mouse on the current frame |
|   `A`   | Turn automatic capture on / off |
|   `R`   | Rotate the result by 180° (when the paper is upside down) |
| `Q` / `Esc`| Quit |

If the camera fails to open, try `-s 1` or `-s 2`; with DroidCam over Wi-Fi, close the DroidCam Client app
(only one program can use the camera at a time).

#### A2.3. Select document corners manually ("Click 4 document corners")

| Operation | Function |
|----------|-----------|
| Left mouse click | Place a corner (up to 4; the click order does not matter) |
| `Enter` | Confirm (when 4 points are placed) |
| `R` | Clear and select again |
| `Esc` | Cancel |

#### A2.4. Testing using synthetic images

```powershell
python Synth_test.py
```

Generates 4 synthetic images (`test_images/synth_*.jpg`: tilted dark background, 40° rotation, light background,
strong perspective) with known corners, runs the detector and prints the **mean corner error (px)**
for each case. Run it from the repository root because the script writes to relative paths.

#### A2.5. Command-line parameters of `main.py`

| Parameter | default | meaning |
|---------|----------|---------|
| `-i, --image` | — | Path of a still image. If omitted, the camera mode is started |
| `-m, --mode` | `bw` | `color` / `grayscale` / `bw` |
| `-d, --debug` | off | Shows the contour that was found (still images only) |
| `-s, --source` | `0` | Webcam index (`0`, `1`, …) or the URL of a video stream |

---

### A3. Folder structure (scanner files only; whole project: section 2)

```
Doccument-Scanner/
├── main.py            # Entry point: CLI, still-image processing, camera loop
├── Synth_test.py      # Tests the detector with synthetic images
├── scanner/
│   ├── detect.py      # Detects the 4 document corners (core part)
│   ├── warp.py        # 4-point perspective correction + border crop
│   ├── enhance.py     # Post-processing: color / grayscale / bw
│   └── manual.py      # Click-based manual selection of the 4 corners
├── export/
│   └── save.py        # PNG saving / PDF merging utilities (not yet called by main.py)
├── test_images/       # Test images (test1-3.jpg, synth_*.jpg)
└── output/            # Scan results
```

---

### A4. Overall processing flow

```
Image / camera frame
      │
      ▼
detect.detect_with_strategy()  ── not found ──►  manual.select_corners()  (click 4 corners)
      │ 4 corners
      ▼
warp.four_point_transform()     perspective correction → rectangle, crop 1.5% border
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
- `OUTPUT_DIR`: Always set to `output/` in the repository root, relative to the location of the `main.py` file.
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
(OpenCV’s `putText` does not support characters with diacritics; the on-screen message is the Vietnamese word "DA LUU!", meaning "saved"). 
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
5. **Scoring** (`_score`), using the same measure for every candidate:
   - Strict geometric constraints: area 12–98%, convex, interior angles 45–135°, shortest side ≥ 15%.
   - **Edge support** (`_Grad.side_support`): takes 48 points along each side and checks whether the outward
     normal gradient is a "bright inside – dark outside" edge (1 point; an edge with reversed polarity,
     such as a book spine, = 0.5 point). The gradient threshold adapts to the contrast.
   - Rejected if any side has support < 0.25 or the average is < 0.55.
   - Score = `area × (average_support)³` → a clear edge is preferred over a large region.
   - Text blocks, table frames and table edges do not satisfy the paper-edge condition and are rejected.
6. **Selection** (`_pick`): takes the highest-scoring candidate; if there is a quadrilateral **fully inside it**,
   clearly smaller (< 85%) and with an equally clear edge, the inner one is chosen (for example a sheet of paper on
   a mouse pad or a folder cover). Repeats until no nested quadrilateral remains.
7. Scales the coordinates back to the original image.

Shared helper functions:
- `order_points(pts)` — orders the 4 points as TL, TR, BR, BL by their **angle around the centroid** (stable even
  when the document is rotated by ~45°), then rotates the list so that the point with the smallest `x+y` comes first.
- `compute_output_size(rect)` — output width/height = the longer side of each pair of opposite edges.

#### A5.3. `scanner/warp.py` — perspective correction

- `four_point_transform(image, pts)` — orders the corners, computes the target size, and uses
  `getPerspectiveTransform` + `warpPerspective` to turn the quadrilateral into an upright rectangle.
- `crop_border(img, frac=0.015)` — crops 1.5% from each side to remove background left at the edges.

#### A5.4. `scanner/enhance.py` — image enhancement

- `enhance_scanned(warped, mode)`:
  - **`color`** — keeps the colour and sharpens with an *unsharp mask* (`1.5·image − 0.5·Gaussian`).
  - **`grayscale`** — converts to grey → flattens the background → CLAHE for local contrast.
  - **`bw`** — converts to grey → flattens the background → Gaussian *adaptive threshold* (block size
    proportional to the image) → removes noise dots smaller than 4 pixels with connected components.
- `_flatten_background(gray)` — estimates the "paper colour" at each pixel with a large closing kernel
  (removes the text) + median blur, then **divides the image by the background** → evenly white paper,
  with shadows and uneven lighting removed.
- `enhance_input(image)` — CLAHE on the L channel (LAB). It is **no longer used** before detection
  because it reduces the paper/background contrast.

#### A5.5. `scanner/manual.py` — manual corner selection

- `select_corners(image)` — opens a window (image scaled down to a height ≤ 800px), lets the user click 4 points, and draws
  numbered points and the connecting polygon. Returns the coordinates mapped back to the original image (`int32 4×1×2`) or `None` if
  `Esc` is pressed. The click order does not matter because `warp` re-orders the points.

#### A5.6. `export/save.py` — saving results (auxiliary utility)

- `save_png(image, out_dir, filename)` — creates the folder and saves a PNG.
- `save_pdf(images, out_path)` — merges several scanned images into one PDF with `img2pdf` + Pillow
  (asks you to run `pip install img2pdf` if it is missing).
- **Note:** this module is **not called by `main.py` at the moment**; `main.py` saves PNGs itself with `cv2.imwrite`.

#### A5.7. `Synth_test.py` — synthetic test

- Creates a white 800×1100 "paper page" with simulated text and a frame.
- For 4 scenarios, warps the page onto a noisy-texture background using 4 known corners, adds a horizontal
  shadow, and saves it as `test_images/synth_<name>.jpg`.
- Calls `detect_document` and compares the result with the true corners → prints the mean error (px), or
  "NOT FOUND".

---

### A6. Tips for good scans

- Place the paper on a **contrasting** background (white paper on a dark table works best).
- Keep all 4 corners visible; avoid covering the edges of the paper with your hand.
- Use even lighting. Light shadows are handled, but harsh shadows can break the `bw` mode.
- If a document cannot be detected automatically, select the corners manually (`M` in camera mode; it opens by itself for still images).

---

# Part B. AR Image Replacement (Đăng Hào)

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
