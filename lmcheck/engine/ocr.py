"""OCR layer. Backends: PaddleOCR (if installed) or Tesseract. Returns word boxes in WORKING-image pixels."""
import os
from dataclasses import dataclass, field


class OCRUnavailable(Exception):
    pass


@dataclass
class OCRResult:
    words: list = field(default_factory=list)   # {t, c, x, y, w, h, line}
    text: str = ""
    confidence: float = 0.0
    backend: str = ""


def build_text(words):
    """Rebuild reading-order text: one text line per OCR line."""
    lines = {}
    for w in words:
        lines.setdefault(w["line"], []).append(w)
    ordered = sorted(lines.values(), key=lambda ws: sum(w["y"] + w["h"] / 2 for w in ws) / len(ws))
    return "\n".join(" ".join(w["t"] for w in sorted(ws, key=lambda w: w["x"])) for ws in ordered)


def _tesseract(gray_img, psm):
    import pytesseract
    from pytesseract import Output
    try:
        d = pytesseract.image_to_data(gray_img, lang=os.environ.get("TESS_LANG", "eng"),
                                      config=f"--oem 3 --psm {psm}", output_type=Output.DICT)
    except pytesseract.TesseractNotFoundError as e:
        raise OCRUnavailable("Tesseract binary not found. Install tesseract-ocr or use text entry.") from e
    words = []
    for i, t in enumerate(d["text"]):
        t = (t or "").strip()
        conf = float(d["conf"][i])
        if not t or conf < 0:
            continue
        words.append({"t": t, "c": conf, "x": int(d["left"][i]), "y": int(d["top"][i]), "w": int(d["width"][i]),
                      "h": int(d["height"][i]), "line": f'{d["block_num"][i]}-{d["par_num"][i]}-{d["line_num"][i]}'})
    return words


def _overlaps(w, others):
    cx, cy = w["x"] + w["w"] / 2, w["y"] + w["h"] / 2
    return any(o["x"] - 4 <= cx <= o["x"] + o["w"] + 4 and o["y"] - 4 <= cy <= o["y"] + o["h"] + 4 for o in others)


def _tesseract_multipass(gray):
    """Pass A: enhanced image (psm 6). Pass B: adaptive threshold (catches pale/low-contrast text).
    Pass C: sparse mode (catches very large brand text). Words from B/C are added only where A found nothing."""
    import cv2
    words = _tesseract(gray, int(os.environ.get("OCR_PSM", 6)))
    adaptive = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 51, 15)
    for tag, src, psm, big_only in (("b", adaptive, 6, False), ("c", gray, 11, True)):
        try:
            extra = _tesseract(src, psm)
        except Exception:
            continue
        med_h = sorted(w["h"] for w in words)[len(words) // 2] if words else 0
        for i, w in enumerate(extra):
            if w["c"] < 55 or _overlaps(w, words):
                continue
            if big_only and w["h"] < 1.8 * med_h:
                continue
            w = dict(w); w["line"] = f"{tag}-{w['line']}" if not big_only else f"{tag}-{i}"
            words.append(w)
    return words


def _score(words):
    if not words:
        return 0.0
    return sum(w["c"] for w in words) / len(words) * min(len(words), 200)


def _paddle(img_bgr):
    try:
        from paddleocr import PaddleOCR
    except Exception as e:
        raise OCRUnavailable("PaddleOCR not installed") from e
    global _PADDLE
    if "_PADDLE" not in globals():
        try:
            _PADDLE = PaddleOCR(use_angle_cls=True, lang="en", show_log=False)
        except TypeError:
            _PADDLE = PaddleOCR(use_textline_orientation=True, lang="en")
    res = _PADDLE.ocr(img_bgr) if hasattr(_PADDLE, "ocr") else _PADDLE.predict(img_bgr)
    words, line_no = [], 0
    page = res[0] if res else []
    if isinstance(page, dict):          # PaddleOCR 3.x style
        polys, texts, scores = page.get("rec_polys", []), page.get("rec_texts", []), page.get("rec_scores", [])
        items = [(p, t, s) for p, t, s in zip(polys, texts, scores)]
    else:                               # PaddleOCR 2.x style
        items = [(it[0], it[1][0], it[1][1]) for it in (page or [])]
    for poly, text, score in items:
        xs = [p[0] for p in poly]; ys = [p[1] for p in poly]
        x, y, w, h = int(min(xs)), int(min(ys)), int(max(xs) - min(xs)), int(max(ys) - min(ys))
        parts = text.split()
        if not parts:
            continue
        step = w / len(parts)
        for j, part in enumerate(parts):      # split a text line into words with proportional boxes
            words.append({"t": part, "c": float(score) * 100, "x": int(x + j * step), "y": y, "w": int(step), "h": h, "line": f"p-{line_no}"})
        line_no += 1
    return words


def run_ocr(gray_img, color_img=None):
    backend = os.environ.get("OCR_BACKEND", "auto").lower()
    errors = []
    if backend in ("auto", "paddle"):
        try:
            words = _paddle(color_img if color_img is not None else gray_img)
            if words:
                return _pack(words, "paddleocr")
        except OCRUnavailable as e:
            errors.append(str(e))
            if backend == "paddle":
                raise
        except Exception as e:      # model download / runtime problem -> fall back
            errors.append(f"PaddleOCR failed: {e}")
    if backend in ("auto", "tesseract", "paddle"):
        return _pack(_tesseract_multipass(gray_img), "tesseract")
    raise OCRUnavailable("; ".join(errors) or "No OCR backend available")


def _pack(words, backend):
    conf = sum(w["c"] for w in words) / len(words) if words else 0.0
    return OCRResult(words=words, text=build_text(words), confidence=round(conf, 1), backend=backend)
