# Rule coverage (Legal Metrology (Packaged Commodities) Rules, 2011, as amended to 13 Feb 2026)

| ID | Check | Provision | Severity | Notes |
|---|---|---|---|---|
| LM-01 | Manufacturer / packer / importer name and address | 6(1)(a), 10 | major | An unqualified address is presumed the manufacturer (Expl. I). Electronics may use QR (-> REVIEW) |
| LM-02 | PIN code in address | 10(1) Expl. 1 | major | |
| LM-03 | Importer declaration (imported) | 6(1)(a), 10(1) | major | |
| LM-04 | Country of origin (imported) | 6(1)(aa) | major | |
| LM-05 | Common / generic name | 6(1)(b) | major | Fuzzy match against the entered product name; otherwise REVIEW |
| LM-06 | Net quantity declared | 6(1)(c) | major | |
| LM-07 | SI unit, correct band (g<1 kg, kg>=1 kg; ml<1 L, L>=1 L) | 13(2), 13(3), 13(5) | major | oz/lb = FAIL; gm/ltr = WARN |
| LM-08 | No misleading qualifiers (approx, minimum, ...) | 12(6) | major | "when packed" -> REVIEW (Third Schedule only) |
| LM-09 | Month and year of manufacture | 6(1)(d) | major | Food/Cosmetics follow other law -> REVIEW; not required for online listings |
| LM-10 | Best before / use by (perishable) | 6(1)(da) | major | only if "perishable" ticked |
| LM-11 | Retail sale price declared | 6(1)(e) | major | |
| LM-12 | "Inclusive of all taxes", Indian currency | 6(1)(e), 2(m) | major | rupee sign is often misread by OCR -> WARN |
| LM-13 | No "taxes extra" / conflicting MRPs | 2(m), 6(3) | major | |
| LM-14 | Consumer care telephone **and** e-mail | 6(2) | major | |
| LM-15 | Unit sale price | 6(11) | minor | proviso: not needed if RSP = unit price -> WARN |
| LM-16 | Minimum numeral height, Table I | 7(2), 7(4) | major | needs panel size; +/-10 % |
| LM-17 | Free space around net quantity | 8(1) proviso | minor | text-only (graphics not detected) |
| LM-18 | Contrast of MRP / net quantity numerals | 9(1)(b) | minor | WCAG-style ratio, threshold 3:1 is a proxy |
| LM-19 | Legibility (OCR confidence) | 9(1)(a) | minor | |
| LM-20 | Possible exemption (<=10 g/ml; >25 kg/L) | 3, 26(a) | minor | notice only |

## Rule 7(2) Table I (min. height of numerals and letters)
A <= 50 cm2: 1.0 mm - 50 < A <= 100: 1.5 mm - 100 < A <= 500: 2.5 mm - 500 < A <= 2500: 4.0 mm - A > 2500: 6.0 mm (embossed/moulded: 2 / 3 / 4 / 6 / 6 mm; not yet used).

## Not automated (inspector must verify)
Rule 6(3) stickers over declarations - 9(1)(a) hand-written clarity - 9(2) reading through liquid - 9(4) Hindi/Devanagari - 6(7)-(8) GM, veg/non-veg dot -
Rule 8(1) that declarations sit on the *principal display panel* - 11/12 whether the declared quantity is physically correct - standard-pack/Fourth Schedule unit choice per commodity -
6(1)(f) dimensions - 14-17 commodity-specific declarations - QR-code content - actual net-content testing (Rules 19-23).

**Always check the Gazette:** rule text changes (the Rules were amended in 2025 and 2026). Edit `engine/rules_data/lm_pc_rules_2011.json` to follow amendments.
