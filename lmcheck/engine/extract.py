"""Regex-based extraction of Legal Metrology declarations from label / listing text."""
import re

MONTHS = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*"
DATE_VAL = (rf"(?:\d{{1,2}}\s*[/\-.]\s*\d{{1,2}}\s*[/\-.]\s*\d{{2,4}}|\d{{1,2}}\s*[/\-.]\s*\d{{2,4}}"
            rf"|\d{{1,2}}\s*{MONTHS}[\s,.\-/]*\d{{2,4}}|{MONTHS}[\s,.\-/]*\d{{2,4}})")

UNITS = r"kgs?|gms?|grams?|g|mg|ml|ltrs?|lt|litres?|liters?|l|oz|lbs?|cl|nos?|pcs?|pieces?|units?|sets?|pairs?|n|u"
NQ_KW = r"(?:net\s*(?:quantity|qty|wt|weight|content|contents|vol|volume)\b\.?|n\.?\s*wt\b\.?|net\b\.?)"
NQ_RE = re.compile(NQ_KW + r"[\s:\-.]*(?P<pre>(?:[A-Za-z.:\-]+\s*){0,4}?)(?P<v>\d+(?:[.,]\d+)?)\s*(?P<u>" + UNITS + r")\b", re.I)
BARE_RE = re.compile(r"(?<![\w.])(?P<v>\d+(?:[.,]\d+)?)\s*(?P<u>kg|g|gm|ml|l|ltr|litre)\b", re.I)

MRP_KW = r"(?:m\.?\s*r\.?\s*p\.?|maximum\s*retail\s*price|max\.?\s*retail\s*price|retail\s*sale\s*price|r\.?\s*s\.?\s*p\.?)"
MRP_RE = re.compile(MRP_KW + r"\s*[:\-]?\s*(?:\([^)]{0,30}\)\s*)?(?P<cur>₹|rs\.?|inr|rupees)?\s*[:\-]?\s*(?P<amt>\d[\d,]*(?:\.\d{1,2})?)", re.I)
MRP_ANY_RE = re.compile(MRP_KW + r"(?![a-z])", re.I)
INCL_RE = re.compile(r"incl(?:usive|\.)?\s*(?:of\s*)?(?:all\s*)?tax(?:es)?", re.I)
CUR_RE = re.compile(r"₹|\brs\b\.?|\binr\b|\brupees?\b", re.I)

MFG_KW = (r"(?:date\s*of\s*(?:mfg|manufacture|manufacturing|packing|pkg|import)|mfg\.?(?:\s*date)?|mfd\.?(?:\s*date)?"
          r"|manufactur(?:ed|ing)\s*(?:date|on)|pkd\.?(?:\s*date)?|packed\s*(?:on|date)|packing\s*date"
          r"|month\s*(?:and|&)\s*year\s*of\s*(?:mfg|manufacture|manufacturing|packing|import(?:ing)?)|imp(?:orted)?\.?\s*date)")
MFG_RE = re.compile(MFG_KW + r"[\s:\-.]*(?:on\s*)?(?P<d>" + DATE_VAL + r")", re.I)
BB_RE = re.compile(r"(?:best\s*before|use\s*by|use\s*before|expiry(?:\s*date)?|exp\.?|expires?)[^\n]{0,40}?(?:\d|month)", re.I)

MFR_LABEL = re.compile(r"^\W*(?:(?:manufactured|mfd\.?|mfg\.?|packed|pkd\.?|marketed|imported|produced|distributed|manufacturer|packer|importer)\b[\s,&/]*(?:and\s+)?)+(?:by\b|at\b|:|-)", re.I)
STOP_LINE = re.compile(r"\b(mrp|m\.r\.p|net\s*(?:quantity|qty|wt|weight|content)|customer|consumer|mfg|mfd|date|price|tel|phone|e-?mail|for\s*(?:any\s*)?complaints|unit\s*sale|country|best\s*before|batch|exp)\b", re.I)
PIN_RE = re.compile(r"(?<!\d)[1-9]\d{2}\s?\d{3}(?!\d)")
IMPORT_RE = re.compile(r"\bimport(?:ed|er)\b", re.I)

PHONE_RE = re.compile(r"(?<!\d)(?:(?:\+?91[\s-]?)?[6-9]\d{4}[\s-]?\d{5}|1800[\s-]?\d{3}[\s-]?\d{3,4}|0\d{2,4}[\s-]?\d{6,8})(?!\d)")
EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
CARE_KW = re.compile(r"(?:customer|consumer)\s*(?:care|support|service|complaints?)|for\s*(?:any\s*)?(?:complaints?|feedback|queries)|contact\s*us|helpline", re.I)
ORIGIN_RE = re.compile(r"(?:country\s*of\s*origin|made\s*in|product\s*of|manufactured\s*in|assembled\s*in)\s*[:\-]?\s*(?P<c>[A-Za-z][A-Za-z ]{2,25})", re.I)
USP_RE = re.compile(r"unit\s*(?:sale\s*)?price|\busp\b|(?:rs\.?|₹)\s*\d+(?:\.\d+)?\s*(?:/|per)\s*(?:g|gm|kg|ml|l|ltr|litre|cm|m|number|no|unit|piece)\b", re.I)

UNIT_CANON = {
    "kg": ("kg", True), "kgs": ("kg", False), "g": ("g", True), "gm": ("g", False), "gms": ("g", False), "gram": ("g", True), "grams": ("g", True),
    "mg": ("mg", True), "ml": ("ml", True), "l": ("l", True), "ltr": ("l", False), "ltrs": ("l", False), "lt": ("l", False),
    "litre": ("l", True), "litres": ("l", True), "liter": ("l", True), "liters": ("l", True),
    "oz": ("oz", False), "lb": ("lb", False), "lbs": ("lb", False), "cl": ("cl", False),
}
NUMBER_UNITS = {"n", "no", "nos", "pc", "pcs", "piece", "pieces", "unit", "units", "set", "sets", "pair", "pairs", "u"}


def _line_of(text, pos):
    s = text.rfind("\n", 0, pos) + 1
    e = text.find("\n", pos)
    return text[s: e if e != -1 else len(text)]


def _num(s):
    return float(s.replace(",", "")) if s else None


def _nq_value(s):
    if re.fullmatch(r"\d{1,3},\d{3}", s):        # 1,500 -> thousands separator
        return float(s.replace(",", ""))
    return float(s.replace(",", "."))


def extract_mrp(text):
    amts, first = [], None
    for m in MRP_RE.finditer(text):
        a = _num(m.group("amt"))
        if a is not None:
            amts.append({"amount": a, "amount_str": m.group("amt"), "cur": bool(m.group("cur"))})
            first = first or m
    kw = MRP_ANY_RE.search(text)
    window = text[(first or kw).start(): (first or kw).start() + 220] if (first or kw) else ""
    distinct = sorted({a["amount"] for a in amts})
    return {"keyword": bool(kw), "found": bool(amts), "amount": amts[0]["amount"] if amts else None,
            "amount_str": amts[0]["amount_str"] if amts else None, "distinct_amounts": distinct,
            "currency": bool(amts and amts[0]["cur"]) or bool(CUR_RE.search(window)),
            "inclusive_taxes": bool(INCL_RE.search(window)) or bool(INCL_RE.search(text)),
            "span": first.group(0).strip() if first else ""}


def extract_net_quantity(text):
    m = NQ_RE.search(text)
    labelled = True
    if not m:
        mrp_line = [(x.start(), x.end()) for x in MRP_ANY_RE.finditer(text)]
        m = None
        for cand in BARE_RE.finditer(text):
            if not any(s - 5 <= cand.start() <= e + 40 for s, e in mrp_line):
                m = cand
                break
        labelled = False
    if not m:
        return {"found": False}
    raw_u = m.group("u").lower()
    if raw_u in NUMBER_UNITS:
        canon, symbol_ok, kind = "number", True, "number"
    else:
        canon, symbol_ok = UNIT_CANON.get(raw_u, (raw_u, False))
        kind = "mass" if canon in ("g", "kg", "mg", "oz", "lb") else "volume" if canon in ("ml", "l", "cl") else "other"
    line = _line_of(text, m.start())
    return {"found": True, "labelled": labelled, "value": _nq_value(m.group("v")),
            "value_str": m.group("v"), "unit_raw": m.group("u"), "unit": canon, "symbol_ok": symbol_ok, "kind": kind,
            "pre": (m.groupdict().get("pre") or "").strip(), "line": line.strip(), "span": m.group(0).strip()}


def _parse_month_year(d):
    s = re.sub(r"\s+", "", d.lower())
    nums = re.findall(r"\d+", s)
    mon = re.search(MONTHS, s)
    month = year = None
    if mon:
        month = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"].index(mon.group(0)[:3]) + 1
        year = int(nums[-1]) if nums else None
    elif len(nums) == 3:
        month, year = int(nums[1]), int(nums[2])
    elif len(nums) == 2:
        month, year = int(nums[0]), int(nums[1])
    if year is not None and year < 100:
        year += 2000
    return month, year


def extract_dates(text):
    m = MFG_RE.search(text)
    out = {"mfg": {"found": False}, "best_before": {"found": bool(BB_RE.search(text)), "span": (BB_RE.search(text).group(0).strip() if BB_RE.search(text) else "")}}
    if m:
        month, year = _parse_month_year(m.group("d"))
        out["mfg"] = {"found": True, "span": m.group(0).strip(), "date": m.group("d").strip(), "month": month, "year": year}
    return out


def extract_manufacturer(text):
    lines = text.split("\n")
    for i, ln in enumerate(lines):
        m = MFR_LABEL.match(ln)
        if not m:
            continue
        rest = ln[m.end():].strip()
        if re.match(DATE_VAL, rest, re.I):
            continue
        block = [ln.strip()]
        for nxt in lines[i + 1: i + 4]:
            if not nxt.strip() or MFR_LABEL.match(nxt) or STOP_LINE.search(nxt):
                break
            block.append(nxt.strip())
        btxt = " ".join(block)
        return {"found": True, "label": m.group(0).strip(" :-"), "block": btxt, "pin": (PIN_RE.search(btxt).group(0) if PIN_RE.search(btxt) else None),
                "imported": bool(IMPORT_RE.search(m.group(0)))}
    return {"found": False, "pin_anywhere": (PIN_RE.search(text).group(0) if PIN_RE.search(text) else None)}


def extract_care(text):
    phones = [p.group(0).strip() for p in PHONE_RE.finditer(text)]
    emails = EMAIL_RE.findall(text)
    return {"phones": phones, "emails": emails, "keyword": bool(CARE_KW.search(text))}


def extract_all(text):
    text = text.replace("\u20b9", "₹")
    mf = extract_manufacturer(text)
    mf["importer_anywhere"] = bool(IMPORT_RE.search(text))
    origin = ORIGIN_RE.search(text)
    return {
        "mrp": extract_mrp(text), "net_quantity": extract_net_quantity(text), "dates": extract_dates(text),
        "manufacturer": mf, "care": extract_care(text),
        "country_of_origin": {"found": bool(origin), "value": origin.group("c").strip() if origin else ""},
        "unit_price": {"found": bool(USP_RE.search(text))},
    }
