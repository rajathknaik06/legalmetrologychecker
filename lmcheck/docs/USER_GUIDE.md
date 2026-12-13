# User guide

## Roles
| Role | Dashboard / repository / reports | New scan, evidence, overrides, re-evaluate | Delete scan, manage users |
|---|---|---|---|
| Officer (read-only) | yes | no | no |
| Inspector | yes | yes | no |
| Administrator | yes | yes | yes (`/admin/` -> Users: set the role in the *User profile* block) |

## 1. Photograph the label
* Photograph the **principal display panel** flat, straight-on, sharp and evenly lit; avoid glare and strong curvature. Crop so the panel fills the photo.
* For a bottle or can use several photos, or tick *Cylindrical* and give the visible width (see below).

## 2. New scan
1. **Product:** name as printed, brand, category. Tick *Imported* and/or *Perishable* where applicable (these switch on Rules 6(1)(a)/(aa) and 6(1)(da)).
2. **Photo and/or listing text:** upload the image; for an online listing, paste its text (date of manufacture is not required online, Rule 6(10)).
3. **Size calibration (needed for the font check):** enter panel width and height in mm from a ruler. Flat panel: area = W x H. Cylindrical / other shape: the tool uses 40 % of W x H (Rule 7(4)) - enter W = circumference, H = height - and fill *Real width covered by the photo*.
   If you skip this, LM-16 shows **Review** with measured pixel heights instead of pass/fail.
4. Add evidence photos (shop shelf, price tag, batch code) and notes. Press **Scan & check compliance** (10-30 s).

## 3. Read the result
* **Verdict:** *Non-compliant* (at least one violation), *Needs review* (warnings or items the tool cannot decide), *Compliant*.
* **Annotated image:** boxes show measured numerals (with mm), the net-quantity free-space zone; colour = result.
* **Checks:** each shows rule reference, finding and the text found. Failed checks are shown in red.
* **Declarations extracted:** MRP, net quantity, date, manufacturer, consumer care. If these look wrong, OCR misread the label.

## 4. Apply inspector judgement
* **Inspector decision** (link on each check): mark *compliant*, *violation confirmed* or *not applicable* with a reason. The verdict and reports use your decision; the automatic result stays visible.
* **Correct OCR text & re-evaluate:** edit the text box (e.g. fix "1O0 g" to "100 g") and re-run. Your overrides are kept.

## 5. Reports
* **PDF report** - for records / notices. **Word report** - editable. Both contain verdict, violations, all checks, extracted declarations, annotated image, evidence, notes, signature block and disclaimer.
* **Scan repository** - search by product, brand, text, location; filter by verdict, category, dates; **Export CSV**.
* **Products** - every product with its scan history (shows repeat offenders).

## 6. Dashboard
Totals, compliance rate, verdict split, inspections per day, most frequent violations, category breakdown, products with most non-compliant scans, inspector activity, recent inspections. Filter by date and category.

## Troubleshooting
| Problem | Fix |
|---|---|
| "OCR engine unavailable" | Install Tesseract (`apt install tesseract-ocr`) or paste the label text in the listing box |
| Many "not found" results / low confidence (LM-19) | Retake the photo: flatter, sharper, more light, closer |
| LM-16 says *Review* | Enter panel width/height (mm) |
| Rupee sign flagged (LM-12 warning) | OCR often misreads the rupee symbol; confirm on the pack and use an inspector decision |
| Product name not matched (LM-05) | Check spelling of the name you entered vs. the label, or confirm manually |
