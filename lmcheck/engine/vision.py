"""OpenCV helpers: image loading, scaling, tight text-height measurement, contrast, annotation."""
import cv2
import numpy as np

MIN_W, MAX_W = 1400, 2600


def load_image(path):
    img = cv2.imread(str(path), cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError("Could not read image file")
    return img


def to_working_image(img):
    """Scale so the width is within [MIN_W, MAX_W]. All measurements use THIS image's pixels."""
    h, w = img.shape[:2]
    if w < MIN_W:
        s = MIN_W / w
        return cv2.resize(img, None, fx=s, fy=s, interpolation=cv2.INTER_CUBIC)
    if w > MAX_W:
        s = MAX_W / w
        return cv2.resize(img, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
    return img


def enhance_gray(img):
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    g = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(g)
    return cv2.fastNlMeansDenoising(g, None, h=7, templateWindowSize=5, searchWindowSize=15)


def _crop(img, box, pad=2):
    x, y, w, h = box
    H, W = img.shape[:2]
    x0, y0 = max(0, x - pad), max(0, y - pad)
    x1, y1 = min(W, x + w + pad), min(H, y + h + pad)
    return img[y0:y1, x0:x1], (x0, y0)


def tight_height(img, box):
    """Height in pixels of the actual ink inside an OCR word box (Otsu, rows containing ink)."""
    crop, _ = _crop(img, box)
    if crop.size == 0:
        return float(box[3])
    g = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY) if crop.ndim == 3 else crop
    _, th = cv2.threshold(g, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    if th.mean() > 127:          # more white than black -> text is dark on light; invert so ink = 255
        th = 255 - th
    ink = (th > 0).sum(axis=1)
    if ink.max() == 0:
        return float(box[3])
    rows = np.where(ink >= max(2, 0.15 * ink.max()))[0]     # ignore antialias fringe / glyph overshoot rows
    return float(rows.max() - rows.min() + 1)


def _lum(bgr):
    b, g, r = [c / 255.0 for c in bgr]
    f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def contrast_ratio(img, box):
    """WCAG-style contrast ratio between ink colour and background colour inside a word box."""
    crop, _ = _crop(img, box, pad=3)
    if crop.size == 0:
        return None
    pix = crop.reshape(-1, 3).astype(np.float32)
    if len(pix) < 10:
        return None
    crit = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 15, 1.0)
    _, labels, centers = cv2.kmeans(pix, 2, None, crit, 3, cv2.KMEANS_PP_CENTERS)
    counts = np.bincount(labels.flatten(), minlength=2)
    bg = centers[int(np.argmax(counts))]
    ink = centers[int(np.argmin(counts))]
    l1, l2 = _lum(bg), _lum(ink)
    hi, lo = max(l1, l2), min(l1, l2)
    return round((hi + 0.05) / (lo + 0.05), 2)


COLORS = {"PASS": (60, 158, 46), "FAIL": (40, 40, 220), "WARN": (0, 165, 255), "REVIEW": (200, 130, 0), "INFO": (150, 150, 150)}


def annotate(img, regions):
    """regions: list of (label, (x, y, w, h), status). Returns annotated copy."""
    out = img.copy()
    t = max(2, out.shape[1] // 700)
    for label, (x, y, w, h), status in regions:
        col = COLORS.get(status, COLORS["INFO"])
        cv2.rectangle(out, (x - 4, y - 4), (x + w + 4, y + h + 4), col, t)
        scale = max(0.6, out.shape[1] / 2200)
        (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, scale, 2)
        ty = max(th + 6, y - 8)
        cv2.rectangle(out, (x - 4, ty - th - 6), (x - 4 + tw + 8, ty + 4), col, -1)
        cv2.putText(out, label, (x, ty - 2), cv2.FONT_HERSHEY_SIMPLEX, scale, (255, 255, 255), 2, cv2.LINE_AA)
    return out


def save_jpeg(img, path, quality=85):
    cv2.imwrite(str(path), img, [cv2.IMWRITE_JPEG_QUALITY, quality])
