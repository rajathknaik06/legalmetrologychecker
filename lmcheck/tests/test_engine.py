"""Pure-engine tests (no Django). Run: python -m unittest tests.test_engine -v"""
import shutil, sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from engine import extract, rules
from engine.pipeline import analyze

RS = rules.load_ruleset()
HAS_TESS = shutil.which("tesseract") is not None


def run(text, **meta):
    meta.setdefault("category", "Household")
    ex = extract.extract_all(text)
    ctx = rules.Ctx(text=text, words=[], ex=ex, meta=meta, ruleset=RS)
    return {c["rule_id"]: c for c in rules.evaluate(ctx)}


GOOD = """CleanWave Dishwash Liquid
Net Quantity: 500 ml
MRP Rs. 120.00 (Inclusive of all taxes)
Unit Sale Price: Rs. 0.24 per ml
Mfg. Date: 08/2026
Manufactured & Marketed by:
BrightHome Products Pvt. Ltd.,
Plot 21, Peenya Industrial Area,
Bengaluru, Karnataka - 560058
Customer Care: 1800 123 4567
Email: care@brighthome.in"""


class TestExtraction(unittest.TestCase):
    def test_mrp_variants(self):
        for t in ["MRP Rs. 120.00 (Inclusive of all taxes)", "M.R.P. Rs 99/- incl. of all taxes", "Maximum Retail Price: Rs. 250 inclusive of all taxes"]:
            m = extract.extract_mrp(t)
            self.assertTrue(m["found"], t); self.assertTrue(m["inclusive_taxes"], t); self.assertTrue(m["currency"], t)

    def test_mrp_amount_with_thousands(self):
        self.assertEqual(extract.extract_mrp("MRP Rs. 1,299.00")["amount"], 1299.0)

    def test_net_quantity_units(self):
        self.assertEqual(extract.extract_net_quantity("Net Wt. 100 g")["unit"], "g")
        self.assertEqual(extract.extract_net_quantity("Net Content: 1.5 L")["unit"], "l")
        nq = extract.extract_net_quantity("Net Qty: 12 Nos")
        self.assertEqual((nq["unit"], nq["kind"]), ("number", "number"))
        self.assertFalse(extract.extract_net_quantity("Net Wt. 100 gm")["symbol_ok"])

    def test_date_not_confused_with_manufacturer_line(self):
        ex = extract.extract_all("Mfg. Date: 08/2026\nManufactured by: ABC Ltd, Pune 411001")
        self.assertEqual((ex["dates"]["mfg"]["month"], ex["dates"]["mfg"]["year"]), (8, 2026))
        self.assertTrue(ex["manufacturer"]["found"])
        self.assertEqual(ex["manufacturer"]["pin"], "411001")


class TestRules(unittest.TestCase):
    def test_compliant_text(self):
        r = run(GOOD, product_name="CleanWave Dishwash Liquid")
        bad = [k for k, v in r.items() if v["status"] in ("FAIL",)]
        self.assertEqual(bad, [])
        self.assertEqual(r["LM-11"]["status"], "PASS")

    def test_missing_inclusive_taxes(self):
        r = run("Net Qty: 100 g\nMRP Rs. 50")
        self.assertEqual(r["LM-12"]["status"], "FAIL")

    def test_taxes_extra(self):
        self.assertEqual(run("MRP Rs. 189 + local taxes extra")["LM-13"]["status"], "FAIL")
        self.assertEqual(run("MRP Rs. 189 (Exclusive of all taxes)")["LM-13"]["status"], "FAIL")

    def test_net_quantity_rules(self):
        self.assertEqual(run("Net Qty: 2 oz")["LM-07"]["status"], "FAIL")
        self.assertEqual(run("Net weight 1500 g")["LM-07"]["status"], "WARN")
        self.assertEqual(run("Net Qty: 0.5 kg")["LM-07"]["status"], "WARN")
        self.assertEqual(run("Net Qty: 1000 g")["LM-07"]["status"], "PASS")
        self.assertEqual(run("Net Content: approx 250 ml")["LM-08"]["status"], "FAIL")
        self.assertEqual(run("Net Content: 250 ml (when packed)")["LM-08"]["status"], "REVIEW")

    def test_unit_exemption_notice(self):
        self.assertEqual(run("Net Wt. 8 g")["LM-20"]["status"], "REVIEW")

    def test_address_needs_pin(self):
        r = run("Marketed by: ABC Co., Bengaluru\nNet Wt. 100 g")
        self.assertEqual(r["LM-01"]["status"], "PASS"); self.assertEqual(r["LM-02"]["status"], "FAIL")
        r = run("Net Wt. 100 g")
        self.assertEqual(r["LM-01"]["status"], "FAIL"); self.assertEqual(r["LM-02"]["status"], "NA")

    def test_unqualified_address_presumed_manufacturer(self):
        self.assertEqual(run("ABC Foods Pvt Ltd, Hosur Road, Bengaluru 560068")["LM-01"]["status"], "PASS")

    def test_consumer_care_needs_phone_and_email(self):
        self.assertEqual(run("Helpline: 98450 12345")["LM-14"]["status"], "FAIL")
        self.assertEqual(run("Helpline: 98450 12345 care@abc.in")["LM-14"]["status"], "PASS")

    def test_dates(self):
        self.assertEqual(run("Mfg: 08/2026")["LM-09"]["status"], "PASS")
        self.assertEqual(run("Mfg: 13/2026")["LM-09"]["status"], "FAIL")
        self.assertEqual(run("no date here")["LM-09"]["status"], "FAIL")
        self.assertEqual(run("no date here", category="Food")["LM-09"]["status"], "REVIEW")
        self.assertEqual(run("Mfg: 08/2090")["LM-09"]["status"], "WARN")
        self.assertEqual(run("x", ecommerce=True)["LM-09"]["status"], "NA")

    def test_import_rules_only_when_imported(self):
        self.assertEqual(run("x")["LM-04"]["status"], "NA")
        r = run("x", imported=True)
        self.assertEqual((r["LM-03"]["status"], r["LM-04"]["status"]), ("FAIL", "FAIL"))
        r = run("Imported by: XYZ Ltd, Delhi 110001\nCountry of Origin: Germany", imported=True)
        self.assertEqual((r["LM-03"]["status"], r["LM-04"]["status"]), ("PASS", "PASS"))

    def test_perishable_needs_best_before(self):
        self.assertEqual(run("x", perishable=True)["LM-10"]["status"], "FAIL")
        self.assertEqual(run("Best before 6 months from packing", perishable=True)["LM-10"]["status"], "PASS")

    def test_image_rules_na_without_image(self):
        for rid in ("LM-16", "LM-17", "LM-18", "LM-19"):
            self.assertEqual(run(GOOD)[rid]["status"], "NA")


class TestFontTable(unittest.TestCase):
    """Rule 7(2) Table I and Rule 7(4) area method (text of Rules as amended to Feb 2026)."""
    def test_table(self):
        t = RS["tables"]
        for area, mm in [(10, 1.0), (50, 1.0), (50.1, 1.5), (100, 1.5), (140, 2.5), (500, 2.5), (501, 4.0), (2500, 4.0), (2501, 6.0)]:
            self.assertEqual(rules.min_height_mm(area, t), mm, area)

    def test_area_factor(self):
        t = RS["tables"]
        self.assertAlmostEqual(rules.pdp_area_cm2({"panel_width_mm": 100, "panel_height_mm": 140, "panel_shape": "flat"}, t), 140)
        self.assertAlmostEqual(rules.pdp_area_cm2({"panel_width_mm": 200, "panel_height_mm": 100, "panel_shape": "cylindrical"}, t), 80)
        self.assertIsNone(rules.pdp_area_cm2({}, t))


class TestVerdict(unittest.TestCase):
    def test_verdict(self):
        mk = lambda *s: [{"status": x, "severity": "major"} for x in s]
        self.assertEqual(rules.verdict(mk("PASS", "PASS"))[0], "COMPLIANT")
        self.assertEqual(rules.verdict(mk("PASS", "WARN"))[0], "NEEDS_REVIEW")
        self.assertEqual(rules.verdict(mk("PASS", "FAIL", "REVIEW"))[0], "NON_COMPLIANT")
        self.assertEqual(rules.verdict(mk("NA", "NA"))[1], 0)


@unittest.skipUnless(HAS_TESS, "tesseract not installed")
class TestImagePipeline(unittest.TestCase):
    META = dict(category="Household", panel_width_mm=100, panel_height_mm=140)

    def failing(self, name, **extra):
        r = analyze(str(ROOT / "samples" / name), meta={**self.META, **extra})
        return r, {c["rule_id"] for c in r["checks"] if c["status"] == "FAIL"}

    def test_compliant_label(self):
        r, fails = self.failing("sample_compliant.png", product_name="CleanWave Dishwash Liquid")
        self.assertEqual(fails, set()); self.assertEqual(r["verdict"], "COMPLIANT")
        font = next(c for c in r["checks"] if c["rule_id"] == "LM-16")
        self.assertEqual(font["status"], "PASS")

    def test_noncompliant_label(self):
        r, fails = self.failing("sample_noncompliant.png")
        for expected in ("LM-02", "LM-08", "LM-09", "LM-12", "LM-13", "LM-14", "LM-16", "LM-17"):
            self.assertIn(expected, fails)
        self.assertEqual(r["verdict"], "NON_COMPLIANT")

    def test_low_contrast_detected(self):
        r, fails = self.failing("sample_noncompliant.png")
        self.assertIn("LM-18", fails)

    def test_imported_label(self):
        r, fails = self.failing("sample_imported.png", imported=True)
        self.assertEqual(fails, {"LM-03", "LM-04"})

    def test_font_needs_calibration(self):
        r = analyze(str(ROOT / "samples" / "sample_compliant.png"), meta={"category": "Household"})
        font = next(c for c in r["checks"] if c["rule_id"] == "LM-16")
        self.assertEqual(font["status"], "REVIEW")

    def test_listing_only(self):
        r = analyze(listing_text=GOOD, meta={"category": "Household", "product_name": "CleanWave Dishwash Liquid"})
        self.assertIsNone(r["image_size"])
        self.assertEqual({c["rule_id"]: c["status"] for c in r["checks"]}["LM-09"], "NA")


if __name__ == "__main__":
    unittest.main()
