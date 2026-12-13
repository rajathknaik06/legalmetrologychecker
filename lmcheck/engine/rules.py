"""JSON-driven rule engine. rules_data/*.json holds metadata + parameters; evaluators implement the checks."""
import json, re, statistics
from dataclasses import dataclass, field
from datetime import date
from difflib import SequenceMatcher
from pathlib import Path

from . import vision

RULES_PATH = Path(__file__).parent / "rules_data" / "lm_pc_rules_2011.json"
STATUSES = ("PASS", "FAIL", "WARN", "REVIEW", "NA")


def load_ruleset(path=RULES_PATH):
    return json.loads(Path(path).read_text(encoding="utf-8"))


@dataclass
class Ctx:
    text: str
    words: list
    ex: dict
    meta: dict
    ruleset: dict
    image: object = None          # working image (BGR) or None
    ocr_conf: float = 0.0


@dataclass
class Result:
    status: str
    message: str
    found: str = ""
    regions: list = field(default_factory=list)


EVAL = {}


def evaluator(name):
    def deco(fn):
        EVAL[name] = fn
        return fn
    return deco


# ----------------------------- helpers -----------------------------
def line_groups(words):
    g = {}
    for w in words:
        g.setdefault(w["line"], []).append(w)
    return {k: sorted(v, key=lambda w: w["x"]) for k, v in g.items()}


def _clean_num(t):
    return re.sub(r"[^\d.]", "", t)


def box(w):
    return (w["x"], w["y"], w["w"], w["h"])


def find_lines(words, rx):
    out = []
    for key, ws in line_groups(words).items():
        if re.search(rx, " ".join(w["t"] for w in ws), re.I):
            out.append(ws)
    return out


def digit_words(words, line_rx, value_str):
    """Words on lines matching line_rx whose digits equal value_str (or start with it, e.g. '500ml')."""
    target = re.sub(r"[^\d.]", "", value_str or "").rstrip(".")
    if not target:
        return []
    found = []
    for ws in find_lines(words, line_rx):
        for w in ws:
            c = _clean_num(w["t"])
            if c and (c == target or c.rstrip(".") == target):
                found.append(w)
        if found:
            break
    return found


def digit_height_px(img, w):
    """Tight height of the NUMERAL part of a word (handles tokens like '500ml' / '100g')."""
    t = w["t"]
    lead = re.match(r"[^\d]*(\d+)", t)          # first pure-digit run only (slashes/letters are taller or lower)
    b = list(box(w))
    if lead and lead.end() < len(t):
        b[2] = max(4, int(b[2] * lead.end() / len(t)))
    return vision.tight_height(img, tuple(b))


def fuzzy_contains(text, phrase, min_ratio):
    norm = lambda s: re.sub(r"[^a-z0-9 ]", "", s.lower())
    t, p = norm(text).split(), norm(phrase).split()
    if not p:
        return 0.0
    if norm(phrase) in norm(text):
        return 1.0
    best = 0.0
    n = len(p)
    for i in range(max(1, len(t) - n + 1)):
        best = max(best, SequenceMatcher(None, " ".join(t[i:i + n]), " ".join(p)).ratio())
    return best


def pdp_area_cm2(meta, tables):
    w, h = meta.get("panel_width_mm"), meta.get("panel_height_mm")
    if not w or not h:
        return None
    factor = tables["pdp_area_factor"].get((meta.get("panel_shape") or "flat").lower(), 1.0)
    return (w * h / 100.0) * factor


def min_height_mm(area, tables):
    for row in tables["rule7_table1"]["rows"]:
        if row["max_area_cm2"] is None or area <= row["max_area_cm2"]:
            return row["min_height_mm"]


# ----------------------------- text evaluators -----------------------------
@evaluator("manufacturer_present")
def _(c, p):
    m = c.ex["manufacturer"]
    note = " (Food: FSS Act also applies)" if c.meta.get("category") == "Food" else ""
    if m["found"]:
        return Result("PASS", f"Declaration found ('{m['label']}').{note}", m["block"][:160])
    if m.get("pin_anywhere"):
        return Result("PASS", "Address with PIN code found without 'Manufactured/Packed by' qualifier - presumed manufacturer (Rule 6(1)(a) Expl. I).", "PIN " + m["pin_anywhere"])
    if c.meta.get("category") == "Electronics":
        return Result("REVIEW", "Not found on text. For electronic products the address may be given via QR code (not decoded here).")
    return Result("FAIL", "No 'Manufactured/Packed/Marketed by' name and address found.")


@evaluator("address_pin")
def _(c, p):
    m = c.ex["manufacturer"]
    if m["found"]:
        return Result("PASS", "PIN code present in address.", m["pin"]) if m["pin"] else Result("FAIL", "Address has no 6-digit PIN code (complete address requires it).", m["block"][:120])
    if m.get("pin_anywhere"):
        return Result("PASS", "PIN code found.", m["pin_anywhere"])
    return Result("NA", "Not evaluated - no address found (see LM-01).")


@evaluator("importer_present")
def _(c, p):
    m = c.ex["manufacturer"]
    if (m["found"] and m.get("imported")) or m.get("importer_anywhere"):
        return Result("PASS", "Importer declaration found.", m.get("block", "")[:140])
    return Result("FAIL", "Package is marked imported but no 'Imported by' name and address was found.")


@evaluator("country_of_origin")
def _(c, p):
    o = c.ex["country_of_origin"]
    return Result("PASS", "Country of origin declared.", o["value"]) if o["found"] else Result("FAIL", "No 'Country of origin / Made in' declaration found.")


@evaluator("generic_name")
def _(c, p):
    name = c.meta.get("product_name")
    if not name:
        return Result("REVIEW", "Enter the product name to verify the common/generic name declaration.")
    r = fuzzy_contains(c.text, name, p.get("min_ratio", 0.75))
    if r >= p.get("min_ratio", 0.75):
        return Result("PASS", f"Product name found on label (match {r:.0%}).", name)
    return Result("REVIEW", f"Product name '{name}' not clearly found in the extracted text (best match {r:.0%}). Verify manually.")


@evaluator("net_quantity_present")
def _(c, p):
    nq = c.ex["net_quantity"]
    if not nq["found"]:
        return Result("FAIL", "No net quantity declaration found.")
    note = "" if nq["labelled"] else " (no 'Net Quantity/Net Wt.' heading detected)"
    return Result("PASS", "Net quantity declared." + note, f"{nq['value_str']} {nq['unit_raw']}")


@evaluator("net_quantity_unit")
def _(c, p):
    nq = c.ex["net_quantity"]
    if not nq["found"]:
        return Result("NA", "No net quantity found.")
    u, v, found = nq["unit"], nq["value"], f"{nq['value_str']} {nq['unit_raw']}"
    if u in ("oz", "lb", "cl"):
        return Result("FAIL", f"Non-SI unit '{nq['unit_raw']}' used (Rule 13(5)(i)).", found)
    if not nq["symbol_ok"]:
        return Result("WARN", f"Non-standard abbreviation '{nq['unit_raw']}'; use the symbol g / kg / ml / L (Rule 13).", found)
    if u == "mg":
        return Result("WARN", "Milligram is not a unit prescribed in Rule 13(2); gram expected.", found)
    if u in ("g", "ml") and v is not None and v > 1000:
        return Result("WARN", "Quantity above 1000 g/ml should be expressed in kg/L (Rule 13(3)).", found)
    if u in ("kg", "l") and v is not None and v < 1:
        return Result("WARN", "Quantity below 1 kg/L should be expressed in g/ml (Rule 13(2)).", found)
    return Result("PASS", "Standard unit in the correct band.", found)


@evaluator("net_quantity_qualifiers")
def _(c, p):
    nq = c.ex["net_quantity"]
    if not nq["found"]:
        return Result("NA", "No net quantity found.")
    hay = (nq["pre"] + " " + nq["line"]).lower()
    hits = [f for f in p["forbidden"] if re.search(r"\b" + re.escape(f.lower()).replace(r"\.", r"\.?"), hay)]
    if not hits:
        return Result("PASS", "No misleading qualifier next to net quantity.")
    if hits == ["when packed"]:
        return Result("REVIEW", "'When packed' is allowed only for Third Schedule items (soaps, lotions, creams, camphor).", nq["line"])
    return Result("FAIL", f"Qualifier {hits} may create an exaggerated/misleading impression of quantity (Rule 12(6)).", nq["line"])


@evaluator("mfg_date")
def _(c, p):
    d = c.ex["dates"]
    cat = c.meta.get("category")
    if cat in ("Food", "Cosmetics"):
        if d["mfg"]["found"] or d["best_before"]["found"]:
            return Result("PASS", f"Date declaration found ({'FSS Act' if cat == 'Food' else 'D&C Rules'} also applies).", d["mfg"].get("span") or d["best_before"]["span"])
        return Result("REVIEW", "No manufacture/packing or best-before date found. Date rules for this category follow other law - verify manually.")
    if not d["mfg"]["found"]:
        return Result("FAIL", "No month and year of manufacture/packing found.")
    mo, yr = d["mfg"]["month"], d["mfg"]["year"]
    if mo is None or not (1 <= mo <= 12) or yr is None:
        return Result("FAIL", "Manufacture date could not be read as a valid month/year.", d["mfg"]["span"])
    t = date.today()
    if (yr, mo) > (t.year, t.month):
        return Result("WARN", "Manufacture date is in the future - check the label.", d["mfg"]["span"])
    return Result("PASS", "Month and year of manufacture declared.", d["mfg"]["span"])


@evaluator("best_before")
def _(c, p):
    bb = c.ex["dates"]["best_before"]
    return Result("PASS", "Best before / use by declared.", bb["span"]) if bb["found"] else Result("FAIL", "Commodity marked perishable but no 'Best before / Use by' date found.")


@evaluator("mrp_present")
def _(c, p):
    m = c.ex["mrp"]
    if m["found"]:
        return Result("PASS", "Retail sale price declared.", m["span"])
    return Result("FAIL", "'MRP' keyword found but no amount could be read." if m["keyword"] else "No MRP / retail sale price declaration found.")


@evaluator("mrp_inclusive")
def _(c, p):
    m = c.ex["mrp"]
    if not m["found"]:
        return Result("NA", "No MRP found.")
    if not m["inclusive_taxes"]:
        return Result("FAIL", "MRP does not state 'inclusive of all taxes'.", m["span"])
    if not m["currency"]:
        return Result("WARN", "Indian currency (Rs / INR / rupee sign) not detected - OCR often misreads the rupee sign; verify.", m["span"])
    return Result("PASS", "MRP states inclusive of all taxes in Indian currency.", m["span"])


@evaluator("mrp_misleading")
def _(c, p):
    hits = [pat for pat in p["forbidden_patterns"] if re.search(pat, c.text, re.I)]
    if hits:
        s = re.search(hits[0], c.text, re.I).group(0)
        return Result("FAIL", "Wording suggests taxes are charged in addition to MRP (MRP must be inclusive of all taxes).", s)
    d = c.ex["mrp"]["distinct_amounts"]
    if len(d) > 1:
        return Result("REVIEW", f"Multiple different MRP values detected {d}. Only a lower revised-MRP sticker is allowed (Rule 6(3)).")
    return Result("PASS", "No 'taxes extra' wording or conflicting MRP values.")


@evaluator("consumer_care")
def _(c, p):
    care = c.ex["care"]
    missing = [n for n, ok in (("telephone number", care["phones"]), ("e-mail address", care["emails"])) if not ok]
    found = "; ".join(care["phones"][:1] + care["emails"][:1])
    if not missing:
        return Result("PASS", "Consumer care telephone and e-mail declared.", found)
    return Result("FAIL", "Consumer care details incomplete - missing " + " and ".join(missing) + " (Rule 6(2)).", found)


@evaluator("unit_price")
def _(c, p):
    if c.ex["unit_price"]["found"]:
        return Result("PASS", "Unit sale price declared.")
    return Result("WARN", "Unit sale price not found. Not required only if the retail sale price equals the unit sale price (Rule 6(11) proviso).")


@evaluator("exemption_notice")
def _(c, p):
    nq = c.ex["net_quantity"]
    if not nq["found"] or nq["value"] is None:
        return Result("NA", "No net quantity found.")
    v, u = nq["value"], nq["unit"]
    if u in ("g", "ml") and v <= 10:
        return Result("REVIEW", "Net quantity <= 10 g/ml: exempt under Rule 26(a) unless tobacco/pan masala. Confirm the value read by OCR.")
    if (u in ("kg", "l") and v > 25) or (u == "g" and v > 25000):
        return Result("REVIEW", "Package above 25 kg/L: Chapter II (retail) rules may not apply (Rule 3). Confirm.")
    return Result("NA", "No exemption indicated.")


# ----------------------------- image evaluators -----------------------------
def _nq_words(c):
    nq = c.ex["net_quantity"]
    if not nq["found"]:
        return [], None
    ws = digit_words(c.words, r"\bnet\b|n\.?\s*wt|" + re.escape(nq["unit_raw"]), nq["value_str"]) or digit_words(c.words, r".", nq["value_str"])
    return ws, nq


def _mrp_words(c):
    m = c.ex["mrp"]
    return (digit_words(c.words, r"m\.?r\.?p|retail", m["amount_str"]) if m["found"] else [])


def _date_words(c):
    d = c.ex["dates"]["mfg"]
    if not d["found"]:
        return []
    digits = re.findall(r"\d+", d["date"])
    for ws in find_lines(c.words, r"mfg|mfd|manufactur|pkd|packed|packing|date"):
        out = [w for w in ws if re.search(r"\d", w["t"])]
        if out:
            return out
    return []


@evaluator("font_height")
def _(c, p):
    if c.image is None:
        return Result("NA", "Needs a label image.")
    tables = c.ruleset["tables"]
    area = pdp_area_cm2(c.meta, tables)
    groups = [("Net quantity", _nq_words(c)[0]), ("MRP", _mrp_words(c)), ("Mfg date", _date_words(c))]
    meas = []
    for name, ws in groups:
        if ws:
            px = statistics.median(digit_height_px(c.image, w) for w in ws)
            meas.append((name, px, ws))
    if not meas:
        return Result("REVIEW", "Could not locate numerals of the key declarations to measure.")
    W = c.image.shape[1]
    photo_w = c.meta.get("photo_width_mm") or (c.meta.get("panel_width_mm") if (c.meta.get("panel_shape") or "flat").lower() == "flat" else None)
    if area is None or not photo_w:
        txt = ", ".join(f"{n}: {px:.0f}px" for n, px, _ in meas)
        return Result("REVIEW", "Font size cannot be converted to mm - enter the panel width and height (mm) for this scan. Measured " + txt + ".")
    mm_px = photo_w / W
    need = min_height_mm(area, tables)
    tol = p.get("measurement_tolerance", 0.10)
    status, lines, regions = "PASS", [], []
    for name, px, ws in meas:
        mm = px * mm_px
        st = "PASS" if mm >= need else ("WARN" if mm >= need * (1 - tol) else "FAIL")
        if st == "FAIL" or (st == "WARN" and status != "FAIL"):
            status = st
        lines.append(f"{name} {mm:.2f} mm")
        xs = [w["x"] for w in ws]; ys = [w["y"] for w in ws]
        x1 = max(w["x"] + w["w"] for w in ws); y1 = max(w["y"] + w["h"] for w in ws)
        regions.append((f"{name} {mm:.1f}mm", (min(xs), min(ys), x1 - min(xs), y1 - min(ys)), st))
    msg = f"Panel area {area:.0f} cm2 -> minimum {need} mm. Measured: " + "; ".join(lines) + (". Borderline within measurement tolerance." if status == "WARN" else ".")
    return Result(status, msg, "; ".join(lines), regions)


@evaluator("net_quantity_spacing")
def _(c, p):
    if c.image is None:
        return Result("NA", "Needs a label image.")
    ws, nq = _nq_words(c)
    if not ws:
        return Result("REVIEW", "Net quantity numerals not located - spacing not checked.")
    h = statistics.median(digit_height_px(c.image, w) for w in ws)
    line_ws = next((lw for lw in line_groups(c.words).values() if any(w is ws[0] for w in lw)), ws)
    i0 = next(i for i, w in enumerate(line_ws) if w is ws[0])
    start = i0
    while start > 0 and re.match(r"^(net|qty|quantity|wt\.?|weight|content|n\.?wt\.?)[:.\-]?$", line_ws[start - 1]["t"], re.I):
        start -= 1
    end = i0
    if end + 1 < len(line_ws) and re.match(r"^(" + r"kgs?|gms?|g|ml|l|ltrs?|litres?|set|nos?|pcs?|units?" + r")\.?$", line_ws[end + 1]["t"], re.I):
        end += 1
    decl = line_ws[start:end + 1]
    x0 = min(w["x"] for w in decl); y0 = min(w["y"] for w in decl)
    x1 = max(w["x"] + w["w"] for w in decl); y1 = max(w["y"] + w["h"] for w in decl)
    zx0, zx1, zy0, zy1 = x0 - 2 * h, x1 + 2 * h, y0 - h, y1 + h
    ids = {id(w) for w in decl}
    intr = [w for w in c.words if id(w) not in ids and w["c"] >= 30 and re.search(r"\w", w["t"])
            and w["x"] < zx1 and w["x"] + w["w"] > zx0 and w["y"] < zy1 and w["y"] + w["h"] > zy0]
    region = [("Net qty zone", (int(zx0), int(zy0), int(zx1 - zx0), int(zy1 - zy0)), "PASS" if not intr else "WARN")]
    if not intr:
        return Result("PASS", "Required clear space around net quantity (text check).", "", region)
    return Result("FAIL", "Other printed text lies inside the required free zone (above/below >= numeral height, left/right >= 2x numeral height): " + ", ".join(w["t"] for w in intr[:5]), "", [(r[0], r[1], "FAIL") for r in region])


@evaluator("contrast")
def _(c, p):
    if c.image is None:
        return Result("NA", "Needs a label image.")
    ws = _mrp_words(c) + _nq_words(c)[0]
    if not ws:
        return Result("REVIEW", "MRP / net quantity numerals not located - contrast not measured.")
    vals = [vision.contrast_ratio(c.image, box(w)) for w in ws]
    vals = [v for v in vals if v is not None]
    if not vals:
        return Result("REVIEW", "Contrast could not be measured.")
    lo = min(vals)
    ok = lo >= p.get("min_contrast_ratio", 3.0)
    return Result("PASS" if ok else "FAIL", f"Lowest contrast ratio of MRP/net-quantity numerals {lo:.1f}:1 (minimum {p.get('min_contrast_ratio', 3.0)}:1 used as a conspicuousness proxy).", f"{lo:.1f}:1")


@evaluator("legibility")
def _(c, p):
    if c.image is None:
        return Result("NA", "Needs a label image.")
    low = [w for w in c.words if w["c"] < 50]
    ok = c.ocr_conf >= p.get("min_mean_confidence", 60)
    msg = f"Mean OCR confidence {c.ocr_conf:.0f}%; {len(low)} of {len(c.words)} words below 50%."
    return Result("PASS" if ok else "WARN", msg + ("" if ok else " Image may be blurred, curved or low resolution - retake photo."), f"{c.ocr_conf:.0f}%")


# ----------------------------- engine entry -----------------------------
def applies(rule, meta):
    cond = rule.get("applies_if")
    return {None: True, "imported": bool(meta.get("imported")), "not_ecommerce": not meta.get("ecommerce"), "perishable": bool(meta.get("perishable"))}.get(cond, True)


def evaluate(ctx):
    out = []
    for rule in ctx.ruleset["rules"]:
        if rule.get("enabled", True) is False:
            continue
        if not applies(rule, ctx.meta):
            res = Result("NA", "Not applicable for this scan.")
        elif rule.get("requires_image") and ctx.image is None:
            res = Result("NA", "Needs a label image (listing-text scan).")
        else:
            try:
                res = EVAL[rule["evaluator"]](ctx, rule.get("params", {}))
            except Exception as exc:                      # never let one rule break the scan
                res = Result("REVIEW", f"Rule could not be evaluated automatically ({exc.__class__.__name__}).")
        out.append({"rule_id": rule["id"], "title": rule["title"], "ref": rule["ref"], "severity": rule["severity"],
                    "status": res.status, "message": res.message, "found": res.found, "regions": res.regions})
    return out


def verdict(checks):
    """checks: dicts with status (effective) and severity. Returns (verdict, score)."""
    pts, tot = 0.0, 0.0
    fails = warns = 0
    for ch in checks:
        s = ch["status"]
        if s == "NA":
            continue
        w = 2 if ch["severity"] == "major" else 1
        tot += w
        pts += w * {"PASS": 1, "WARN": 0.5, "REVIEW": 0.5, "FAIL": 0}[s]
        fails += s == "FAIL"
        warns += s in ("WARN", "REVIEW")
    score = round(100 * pts / tot) if tot else 0
    v = "NON_COMPLIANT" if fails else ("NEEDS_REVIEW" if warns else "COMPLIANT")
    return v, score, fails, warns
