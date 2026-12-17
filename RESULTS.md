# Real-dataset audit — 5,000 housing sales

The revised preprocessing script was run on the original course workbook (`VentaViviendas.xlsx`) on 17 December 2026. **No individual sales records are distributed in this repository.** The accompanying Excel is entirely synthetic and intended only to demonstrate functionality.

## Validation and cleaning outcome

| Finding | Observations | Treatment |
|---|---:|---|
| Original sales records | 5,000 | All retained. |
| Missing cells on initial Excel import | 0 | All 561 missing/invalid cells initially used encoded values or were detected by validation rules. |
| Invalid lot area (`sqft_lot = -1`) | 382 | Treated as missing, mean-imputed per coursework requirements. |
| Invalid waterfront (`waterfront = -1`) | 106 | Kept as explicit `Desconocido` category. |
| Unknown condition (`condition = ?`) | 40 | Missing, then seeded category-frequency imputation. |
| Implausible bedrooms (29–70; no 11–28 values) | 29 | Set to missing before grouping, then category-frequency imputation. |
| Construction year after sale year | 3 | Set to missing, mean-imputed per coursework requirements. |
| Renovation year after sale year | 1 | Set to missing before deriving binary indicator; indicator then imputed. |
| Extreme area values flagged | 269 | Reported, **not automatically deleted**. |
| Duplicate records | 1 extra identical row | Flagged for review; no evidence of duplicate transaction IDs. |
| `luxury` / price rule inconsistencies | 0 | Checked against `price > $500,000`. |
| Missing predictor cells after cleaning | 0 | Original targets not imputed. |

## Outliers are not automatically errors

Of the **269 extreme area values**, 266 concern `sqft_lot`, two concern `sqft_living`, and one concerns `sqft_above`. A large lot or building can be a genuine transaction; flags require contextual verification. The default CLI policy is `--outliers flag`, not replacement. Note that counts are per *flagged cell*, not necessarily distinct sales.

## Mean imputation tradeoff

The **observed** lot area has mean approximately **14,868.5 square feet** and median **7,617.5 square feet**. The strong right skew makes mean imputation a consequential choice. This example follows the assignment's instruction to use the mean for numerical missing values; robust alternatives could be better for production work.

## Missing-value profiles

The chart covers validation and recoding **before** imputation. It does not show surviving gaps after the cleaned output, where all predictor nulls are resolved.

![Missing before imputation](results/missingness_before_imputation.png)

![Relationships between missing-value indicators](results/missingness_correlations.png)

## Reproducibility

- Full real dataset: 5,000 input rows, 5,000 output rows, zero remaining input nulls.
- Ten automated tests run against data-independent synthetic fixtures.
- Executable 60-row synthetic example included; use it to inspect transformations without accessing course data.
- This project demonstrates **data cleaning**, not causal claims or predictive modelling.
