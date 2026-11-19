# export/save.py
import cv2
from pathlib import Path

def save_png(image, out_dir="output", filename="scan.png"):
    Path(out_dir).mkdir(exist_ok=True)
    path = f"{out_dir}/{filename}"
    cv2.imwrite(path, image)
    print(f"Saved PNG: {path}")
    return path

def save_pdf(images, out_path="output/scan.pdf"):
    """Lưu nhiều ảnh scan thành một file PDF."""
    try:
        import img2pdf, PIL.Image
        imgs_bytes = []
        for img in images:
            # Convert numpy array -> PIL -> bytes
            pil = PIL.Image.fromarray(
                cv2.cvtColor(img, cv2.COLOR_BGR2RGB) if len(img.shape)==3 else img
            )
            import io
            buf = io.BytesIO(); pil.save(buf, format="PNG")
            imgs_bytes.append(buf.getvalue())
        with open(out_path, "wb") as f:
            f.write(img2pdf.convert(imgs_bytes))
        print(f"Saved PDF: {out_path}")
    except ImportError:
        print("Cài img2pdf: pip install img2pdf")