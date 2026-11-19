import cv2, numpy as np
from scanner.detect import detect_document, order_points
rng = np.random.default_rng(0)
# 'tờ giấy': trang trắng có chữ/đường kẻ giả lập
page = np.full((1100, 800, 3), 245, np.uint8)
for y in range(80, 1050, 38):
    cv2.putText(page, "Lorem ipsum dolor sit amet consectetur %d" % y, (40, y),
                cv2.FONT_HERSHEY_SIMPLEX, 0.8, (30, 30, 30), 2)
cv2.rectangle(page, (40, 600), (760, 900), (20, 20, 20), 3)
cases = {
  "dark_bg_tilted":  ((60, 50, 40),   [[300,180],[1250,120],[1380,1020],[220,1100]]),
  "rotated_40deg":   ((70, 70, 90),   [[700,80],[1350,600],[850,1180],[200,640]]),
  "light_bg":        ((190,190,185),  [[260,150],[1300,200],[1260,1080],[300,1040]]),
  "strong_perspective":((40,40,40),   [[500,250],[1050,260],[1450,1100],[120,1080]]),
}
for name,(bg,dst) in cases.items():
    img = np.zeros((1200,1600,3),np.uint8); img[:] = bg
    img = cv2.add(img, rng.integers(0,25,img.shape,dtype=np.uint8))       # vân nền
    src = np.float32([[0,0],[799,0],[799,1099],[0,1099]]); dst = np.float32(dst)
    Hm = cv2.getPerspectiveTransform(src, dst)
    warped = cv2.warpPerspective(page, Hm, (1600,1200))
    mask = cv2.warpPerspective(np.full(page.shape[:2],255,np.uint8), Hm, (1600,1200))
    img[mask>0] = warped[mask>0]
    # bóng đổ nhẹ theo chiều ngang
    shade = np.linspace(1.0, 0.75, 1600)[None,:,None]
    img = (img*shade).astype(np.uint8)
    cv2.imwrite(f"test_images/synth_{name}.jpg", img)
    c = detect_document(img)
    if c is None: print(f"{name:20s} KHÔNG TÌM THẤY"); continue
    err = np.linalg.norm(order_points(c) - order_points(dst), axis=1).mean()
    print(f"{name:20s} sai số góc trung bình = {err:5.1f} px")