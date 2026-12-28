import cv2, numpy as np, onnxruntime as ort

SIZE = 640
session = None

def _run(img, conf):
    global session
    session = session or ort.InferenceSession("yolox_m.onnx", providers=["CPUExecutionProvider"])
    r = min(SIZE / img.shape[0], SIZE / img.shape[1])
    small = cv2.resize(img, (int(img.shape[1] * r), int(img.shape[0] * r)))
    pad = np.full((SIZE, SIZE, 3), 114, np.uint8)
    pad[:small.shape[0], :small.shape[1]] = small
    x = pad.transpose(2, 0, 1)[None].astype(np.float32)
    out = session.run(None, {session.get_inputs()[0].name: x})[0][0]
    grid, stride = [], []
    for s in (8, 16, 32):
        n = SIZE // s
        yy, xx = np.mgrid[:n, :n]
        grid.append(np.stack([xx, yy], 2).reshape(-1, 2))
        stride.append(np.full((n * n, 1), s))
    grid, stride = np.concatenate(grid), np.concatenate(stride)
    xy = (out[:, :2] + grid) * stride / r
    wh = np.exp(out[:, 2:4]) * stride / r
    score = out[:, 4] * out[:, [7, 10, 12]].max(1)  # car, bus, truck
    keep = score > conf
    return [[*(c - d / 2), *d, float(s)] for c, d, s in zip(xy[keep], wh[keep], score[keep])]

def detect(img, conf=0.3):
    """Весь кадр плюс 4 перекрывающихся фрагмента (для дальних машин)."""
    H, W = img.shape[:2]
    boxes = _run(img, conf)
    tw, th = int(W * 0.6), int(H * 0.6)
    for x0 in (0, W - tw):
        for y0 in (0, H - th):
            for x, y, w, h, s in _run(img[y0:y0 + th, x0:x0 + tw], conf):
                # обрезанные краем фрагмента рамки отбрасываем
                if ((x0 and x < 5) or (y0 and y < 5) or
                        (x0 + tw < W and x + w > tw - 5) or (y0 + th < H and y + h > th - 5)):
                    continue
                boxes.append([x + x0, y + y0, w, h, s])
    if not boxes:
        return []
    ids = cv2.dnn.NMSBoxes([b[:4] for b in boxes], [b[4] for b in boxes], conf, 0.5)
    return [boxes[i] for i in np.array(ids).flatten()]

def occupied(polygon, boxes, W, H):
    """polygon: точки в долях кадра. Проверяем точку в нижней части рамки машины."""
    poly = np.array([[x * W, y * H] for x, y in polygon], np.float32)
    return any(cv2.pointPolygonTest(poly, (float(x + w / 2), float(y + h * 0.7)), False) >= 0
               for x, y, w, h, _ in boxes)
