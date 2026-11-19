# Doc Scanner 

The program takes an image (or a live camera feed) containing a document, automatically detects the document's four corners, applies a perspective correction to turn it into a straight rectangle, and enhances the image so it looks like a scan (in color, grayscale, or black and white).

---

## 1. Environment setup

The virtual environment `cv_env` is located in the parent directory (`Assignment/cv_env`).

```powershell
# from the Assignment folder
.\cv_env\Scripts\Activate      
# or: cv_env\Scripts\activate.bat   (cmd)
# or: source cv_env/Scripts/activate (Git Bash)

cd doc_scanner
```

To create a new environment:

```powershell
python -m venv cv_env
.\cv_env\Scripts\Activate.ps1
pip install opencv-python numpy
pip install img2pdf pillow          # only needed if you use export/save.py to export PDFs
```

Libraries: **opencv-python**, **numpy**. (`cv_env` also contains imutils, scikit-image,
scipy, pillow, reportlab… but this code does not use them.)

---

## 2. Commands

> Run these commands from the `doc_scanner/` folder.
> Results are always saved to `doc_scanner/output/` (no matter which folder you run from).

### 2.1. Mode 1: Scan still images

```powershell
python main.py -i test_images/<image file name>.jpg                  # default black-and-white mode (bw)
python main.py -i test_images/<image file name>.jpg -m color         # keep colors, light sharpening
python main.py -i test_images/<image file name>.jpg -m grayscale     # grayscale, flattened background
python main.py -i test_images/<image file name>.jpg -d               # debug: show the detected document outline
```

- Result: `output/<image_name>_scan.png`.
- If the document cannot be detected automatically, the program opens a window where you
  **click the 4 corners of the paper with the mouse** (see section 2.3).

### 2.2. Mode 2: Scan with a camera (webcam / phone)

```powershell
python main.py                                          # laptop webcam (source 0)
python main.py -s 1                                     # second webcam / DroidCam as a virtual webcam
python main.py -s http://<phone ip>:4747/video          # DroidCam over Wi-Fi (recommended)
python main.py -s http://<phone ip>:8080/video          # IP Webcam app (Android)
python main.py -s 1 -m grayscale                        # combine with a color mode
```

How it works:
- A **green** border appears as soon as a document is detected; a progress bar fills up while the document is held steady.
- Hold the document **still for ~1 second** (12 frames) → it is **captured automatically** and saved as `output/scan_XXX.png`
  (files are numbered sequentially; files from previous runs are not overwritten).
- After a capture, the border turns **orange**. You must swap in a new document, move the current one significantly, or remove it from the frame before another automatic capture can happen.

Keyboard shortcuts (the camera window must be in focus):

| Key     | Function |
|---------|----------|
| `SPACE` | Capture now (if no border is detected → switch to selecting the 4 corners with the mouse) |
|   `M`   | Select the 4 corners with the mouse on the current frame |
|   `A`   | Turn auto-capture on / off |
|   `R`   | Rotate the result 180° (when the paper is upside down) |
| `Q` / `Esc`| Quit |

Camera fails to open? Try `-s 1` or `-s 2`; when using DroidCam over Wi-Fi, close the DroidCam Client app
(only one program can use the camera at a time).

### 2.3. Select document corners manually ("Click 4 document corners")

| Action | Function |
|----------|-----------|
| Left click | Place a corner (up to 4, click order does not matter) |
| `Enter` | Confirm (once 4 points are placed) |
| `R` | Clear and start over |
| `Esc` | Cancel |

### 2.4. Testing with synthetic images

```powershell
python Synth_test.py
```

Generates 4 synthetic images (`test_images/synth_*.jpg`: tilted on a dark background, rotated 40°, light background,
strong perspective) with known corners, runs the detector, and prints the **mean corner error (px)**
for each case. It must be run from inside `doc_scanner/` because the script writes to relative paths.

### 2.5. Command-line parameters of `main.py`

| Parameter | Default | Meaning |
|---------|----------|---------|
| `-i, --image` | — | Path to a still image. If omitted → runs in camera mode |
| `-m, --mode` | `bw` | `color` / `grayscale` / `bw` |
| `-d, --debug` | off | Show the detected contour (still images only) |
| `-s, --source` | `0` | Webcam index (`0`, `1`, …) or a video stream URL |

---

## 3. Folder structure

```
doc_scanner/
├── main.py            # Entry point: CLI, still-image processing, camera loop
├── Synth_test.py      # Tests the detector with synthetic images
├── scanner/
│   ├── detect.py      # Detects the document's 4 corners (the core part)
│   ├── warp.py        # 4-point perspective warp + border crop
│   ├── enhance.py     # Post-processing: color / grayscale / bw
│   └── manual.py      # Click-to-select-4-corners interface
├── export/
│   └── save.py        # Helpers to save PNG / merge into PDF (not yet called by main.py)
├── test_images/       # Test images (test1-3.jpg, synth_*.jpg)
└── output/            # Scan results
```

---

## 4. Overall processing flow

```
Image / camera frame
      │
      ▼
detect.detect_with_strategy()  ── not found ──►  manual.select_corners()  (click 4 corners)
      │ 4 corners
      ▼
warp.four_point_transform()     perspective warp → rectangle, crop 1.5% border
      │
      ▼
enhance.enhance_scanned(mode)   color | grayscale | bw
      │
      ▼
output/*.png
```

---

## 5. Purpose and mechanism of each file

### 5.1. `main.py` 

- **Console configuration:** Set to UTF-8 so Vietnamese characters display correctly on Windows.
- `OUTPUT_DIR`: Always `doc_scanner/output`, resolved relative to the location of `main.py`.
- `show()`: Displays an image; automatically scales it down if its height exceeds 800px.
- `process_image(image, mode, debug, manual)`: The core pipeline: detection → (if detection fails and `manual=True`,
  manual corner selection) → (debug mode: draw the detected contour) → perspective warp → enhancement.
  Detection runs on the **original image** (without CLAHE), because CLAHE reduces the contrast
  between the document and the background.
- `run_on_image(path, …)`: Loads an image and calls `process_image` with manual corner selection enabled.

- **Camera mode:**
  - `open_camera(source)`: For webcams, tries the backends in the order
    DirectShow → MSMF → default and requests a resolution of 1280×720. For URLs, opens the stream directly.
    The buffer size is set to 1 to minimize latency.
  - `detect_live(frame)`: Scales the frame down to a width of 640px for smoother detection,
    then maps the coordinates back to the original frame size.
  - `run_webcam(mode, source)`: The main loop:
    - **Tracking:** Smooths corner coordinates across frames (`SMOOTH = 0.5`).
      If detection fails for up to 6 frames (`HOLD_FRAMES`), the previous contour is kept;
      if nothing is detected for more than 15 frames, the document is considered removed.
    - **Steadiness detection:** If the corners move less than 2% of the diagonal (`STABLE_TOL`)
      for 12 consecutive frames (`STABLE_FRAMES`), an automatic capture is triggered.
    - **Duplicate capture prevention:** After a capture, another capture is only triggered
      if the contour shifts by more than 10% or the document leaves the frame.
    - **Capture:** Freezes the current frame, applies the warp and enhancement at the **original resolution**
      (`scan_with_corners`), and saves it as `scan_XXX.png` (`save_scan`).
    - **Interface:** Green/orange borders, progress bar, status line, and the text "DA LUU!" ("SAVED!")
      (OpenCV's `putText` does not support accented characters).
    - If a frame cannot be read for more than 30 consecutive attempts → reports signal loss and exits.

### 5.2. `scanner/detect.py` — detect the document's 4 corners (core)

The main function `detect_document(image)` returns the 4 corners as `float32 (4×2)`, in the order top-left (TL), top-right (TR),
bottom-right (BR), bottom-left (BL), in original image coordinates, or `None`.
`detect_with_strategy(image)` is a wrapper that returns the corners as
`int32 (4×1×2)` so they can be passed directly to `cv2.drawContours`.

Steps:

1. **Resizing & text removal** — resize to a height of 500px (`WORK_HEIGHT`) and convert to grayscale;
   `_remove_text()` uses *morphological closing* with a large kernel (~6% of the image size) to fill in text strokes,
   → leaving only large, uniform regions (paper, tabletop, background).
2. **Generating quadrilateral candidates** with two complementary methods:
   - **Contours** (`_contour_candidates`): from several binary maps, including Canny with two fixed threshold sets, automatic Canny (`_auto_canny`, based on the 97th percentile of gradient magnitude), and brightness segmentation with Otsu (one level for paper on a dark background, two levels for paper on a light table). Each large contour is approximated by a 4-vertex polygon with `approxPolyDP`, gradually increasing epsilon (`_quad_from_contour`).
   - **Hough lines** (`_line_candidates`): takes up to 14 of the strongest lines and removes duplicates; pairs of lines from two direction groups (angle difference > 45°) are combined into quadrilaterals. This helps when the edge of the paper touches another object and no closed contour forms. Vertices may fall up to 12% outside the frame (`OUTSIDE_TOL`), to handle paper whose edges are cut off.
3. **Preliminary filtering** (`_plausible`): area 10–99% of the image, convex, interior angles between 35° and 145°,
   and average edge support ≥ 0.3.
4. **Refinement** (`refine_quad`): for each side, search along the normal for the point with the strongest "bright-inside, dark-outside" gradient, fit a line through those points with `fitLine` (Huber loss), and take the intersections of the 4 lines as the new corners. If the result looks wrong (corners shift too far or the shape is not convex), the original quadrilateral is kept.
5. **Scoring** (`_score`), using the same measure for every candidate:
   - Strict geometric constraints: area 12–98%, convex, interior angles 45–135°, shortest side ≥ 15%.
   - **Edge support** (`_Grad.side_support`): samples 48 points along each side and checks whether the gradient
     along the outward normal is a "bright inside – dark outside" edge (1 point;
     an edge with reversed polarity, such as a book spine, = 0.5 points). The gradient threshold adapts to the contrast.
   - Rejected if any side has support < 0.25 or the average is < 0.55.
   - Score = `area × (average_support)³` → favors clear edges over large regions.
   - Text blocks, table frames, and table edges do not meet the paper-edge conditions, so they are rejected.
6. **Selection** (`_pick`): take the highest-scoring candidate; if there is a quadrilateral **entirely inside it**
   that is clearly smaller (< 85%) and has edges at least as clear → choose the inner one (for example, a sheet of paper lying on
   a mouse pad / file folder). Repeat until there are no more nested quadrilaterals.
7. Scale the coordinates back to the original image.

Shared helper functions:
- `order_points(pts)` — sorts the 4 points into TL, TR, BR, BL by **angle around the center** (stable even when
  the document is rotated ~45°), then rotates the list so the point with the smallest `x+y` comes first.
- `compute_output_size(rect)` — output width/height = the longest side of each pair of opposite sides.

### 5.3. `scanner/warp.py` — perspective warp

- `four_point_transform(image, pts)` — orders the corners, computes the target size, and uses
  `getPerspectiveTransform` + `warpPerspective` to turn the quadrilateral into a straight rectangle.
- `crop_border(img, frac=0.015)` — crops 1.5% from each side to remove leftover background at the edges.

### 5.4. `scanner/enhance.py` — image post-processing

- `enhance_scanned(warped, mode)`:
  - **`color`** — keeps colors, sharpens with an *unsharp mask* (`1.5·image − 0.5·Gaussian`).
  - **`grayscale`** — converts to grayscale → flattens the background → CLAHE for local contrast enhancement.
  - **`bw`** — converts to grayscale → flattens the background → Gaussian *adaptive threshold* (block size
    proportional to the image) → removes noise specks < 4 pixels using connected components.
- `_flatten_background(gray)` — estimates the "paper color" at each point using closing with a large kernel
  (removes text) + median blur, then **divides the image by the background** → evenly white paper, with shadows and uneven
  lighting removed.
- `enhance_input(image)` — CLAHE on the L channel (LAB). Currently **no longer used** before detection,
  because it reduces the paper/background contrast.

### 5.5. `scanner/manual.py` — manual corner selection

- `select_corners(image)` — opens a window (image scaled down to a height ≤ 800px), lets you click 4 points, and draws numbered
  points and the connecting polygon. Returns the coordinates mapped back to the original image (`int32 4×1×2`), or `None` if
  `Esc` is pressed. Click order does not matter because `warp` reorders the points.

### 5.6. `export/save.py` — saving results (auxiliary helpers)

- `save_png(image, out_dir, filename)` — creates the folder and saves a PNG.
- `save_pdf(images, out_path)` — merges several scanned images into one PDF using `img2pdf` + Pillow
  (reports that `pip install img2pdf` is needed if it is missing).
- **Note:** this module is currently **not called by `main.py`**; `main.py` saves PNGs itself with `cv2.imwrite`.

### 5.7. `Synth_test.py` — synthetic testing

- Creates a white 800×1100 "page" with simulated text and frames.
- For 4 scenarios, warps the page onto a noisy textured background at 4 known corners, adds a horizontal
  shadow, and saves it as `test_images/synth_<name>.jpg`.
- Calls `detect_document` and compares the result with the true corners → prints the mean error (px), or
  "KHÔNG TÌM THẤY" ("NOT FOUND").

---

## 6. Tips for good scans

- Place the paper on a **contrasting** background (white paper on a dark table works best).
- Make sure all 4 corners are visible; avoid covering the paper's edges with your hands.
- Use even lighting; light shadows are handled, but harsh shadows can ruin the `bw` mode.
- If a picture is hard to detect automatically → use manual corner selection (`M` in camera mode; it appears automatically when scanning still images).
