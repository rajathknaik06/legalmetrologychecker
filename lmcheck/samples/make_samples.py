"""Generate synthetic label images (20 px per mm, 100 mm x 140 mm panel) for demos and tests.
Usage: python samples/make_samples.py   -> writes samples/*.png"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

PX_PER_MM = 20
W, H = 100 * PX_PER_MM, 140 * PX_PER_MM
FD = "/usr/share/fonts/truetype/dejavu/"
OUT = Path(__file__).parent


def font(px, bold=False):
    return ImageFont.truetype(FD + ("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"), int(px))


def numeral_font_px(mm):          # DejaVu digits are ~0.729 em tall
    return mm * PX_PER_MM / 0.729


def canvas(bg=(255, 255, 255)):
    im = Image.new("RGB", (W, H), bg)
    return im, ImageDraw.Draw(im)


def make_compliant():
    im, d = canvas()
    d.rectangle([40, 40, W - 40, H - 40], outline=(20, 90, 70), width=8)
    d.text((150, 100), "CleanWave", font=font(190, True), fill=(15, 110, 95))
    d.text((150, 360), "Dishwash Liquid", font=font(120), fill=(30, 30, 30))
    d.text((150, 720), "Net Quantity: 500 ml", font=font(numeral_font_px(4.5), True), fill=(0, 0, 0))
    d.text((150, 1020), "MRP Rs. 120.00", font=font(numeral_font_px(4.0), True), fill=(0, 0, 0))
    d.text((150, 1160), "(Inclusive of all taxes)", font=font(75), fill=(0, 0, 0))
    d.text((150, 1330), "Unit Sale Price: Rs. 0.24 per ml", font=font(75), fill=(0, 0, 0))
    d.text((150, 1480), "Mfg. Date: 08/2026", font=font(numeral_font_px(3.2)), fill=(0, 0, 0))
    y = 1680
    for t in ["Manufactured & Marketed by:", "BrightHome Products Pvt. Ltd.,", "Plot 21, Peenya Industrial Area,", "Bengaluru, Karnataka - 560058"]:
        d.text((150, y), t, font=font(75), fill=(0, 0, 0)); y += 100
    y += 60
    for t in ["Customer Care: 1800 123 4567", "Email: care@brighthome.in", "Consumer Care Cell, BrightHome Products Pvt. Ltd."]:
        d.text((150, y), t, font=font(75), fill=(0, 0, 0)); y += 100
    im.save(OUT / "sample_compliant.png")


def make_noncompliant():
    im, d = canvas((250, 250, 245))
    d.text((150, 100), "SparkleClean", font=font(190, True), fill=(180, 60, 20))
    d.text((150, 360), "Floor Cleaner", font=font(120), fill=(30, 30, 30))
    d.text((150, 760), "Net Qty: approx 1200 gm", font=font(numeral_font_px(1.5)), fill=(0, 0, 0))
    d.text((150, 826), "Fresh Lemon Fragrance - Kills 99.9% germs", font=font(80), fill=(0, 0, 0))
    d.text((150, 1100), "MRP Rs. 189 + local taxes extra", font=font(numeral_font_px(2.0)), fill=(170, 170, 170))
    d.text((150, 1500), "Marketed by: SparkleClean Co., Bengaluru", font=font(80), fill=(0, 0, 0))
    d.text((150, 1700), "Helpline: 98450 12345", font=font(80), fill=(0, 0, 0))
    im.save(OUT / "sample_noncompliant.png")


def make_imported():
    im, d = canvas()
    d.text((150, 100), "Nordic Chef", font=font(190, True), fill=(20, 60, 120))
    d.text((150, 360), "Knife Set", font=font(120), fill=(30, 30, 30))
    d.text((150, 720), "Net Qty: 1 Set", font=font(numeral_font_px(4.5), True), fill=(0, 0, 0))
    d.text((150, 1020), "MRP Rs. 899.00", font=font(numeral_font_px(4.0), True), fill=(0, 0, 0))
    d.text((150, 1160), "(Inclusive of all taxes)", font=font(75), fill=(0, 0, 0))
    d.text((150, 1330), "Imp. Date: 07/2026", font=font(numeral_font_px(3.2)), fill=(0, 0, 0))
    y = 1500
    for t in ["Marketed by: HomeStyle Retail Pvt. Ltd.,", "12 MG Road, Bengaluru - 560001"]:
        d.text((150, y), t, font=font(75), fill=(0, 0, 0)); y += 100
    d.text((150, y + 100), "Care: 1800 456 7890, help@homestyle.in", font=font(75), fill=(0, 0, 0))
    im.save(OUT / "sample_imported.png")


if __name__ == "__main__":
    make_compliant(); make_noncompliant(); make_imported()
    print("Samples written to", OUT)
