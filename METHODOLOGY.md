# Methodology and cleaning rationale

## Scope

Based on the exercise `EjercicioDia1.pdf`. The aim is to prepare data, not to infer market-level effects or train a price model.

| Decision | Implemented rule | Reason / caveat |
|---|---|---|
| Column names | Trim, lowercase, replace spaces with `_` | Portable, deterministic field references. |
| Unknown values | `?`, `nan`, `NS/NC`, etc. become null | Preserve missingness instead of treating strings as categories. |
| Binary features | Admit only 0 or 1, otherwise null | Disallow invalid codes such as `waterfront = -1`. |
| Floor area, price | Values <= 0 become null | Non-positive price/areas are not meaningful for sales records. |
| Geography and dates | Latitude/longitude outside geographic ranges and implausible construction/renovation years become null | Domain-specific bounds instead of generic outlier treatment. |
| Bedroom plausibility | Set counts >10 to missing *in this file* before grouping | 29 records reported 29–70 bedrooms, with no records between 11 and 28; the threshold is dataset-specific and auditable. |
| Number of rooms | Group remaining bedrooms 0–1, 2, 3, 4, 5+ | Reduce sparse levels; this loses information and is task-specific. |
| Bathrooms | Group 0–1, intermediate values, 3+ | Group rare extreme levels while preserving the half-bath convention. |
| Floors | Keep values below 2.5; group >=2.5 as `2.5+` | More accurate category label than the original `2+`. |
| Condition | Group C and D as `C-D` | Combine infrequent poorer conditions. |
| Renovated flag | Renovation year 0 = `0`; >0 = `1`; null stays null | Avoid incorrect comparison between strings and integers. |
| Outliers | Combined skew-aware z/MAD cutoff and 3×IQR fence, area columns only | Conservative exploratory criterion. `flag` by default; `replace` optional. |
| Missingness | Calculate row-level proportion before imputation; remove rows and inputs with >50% nulls | Consistent auditable threshold; do not remove targets as features. |
| `waterfront` missing | Use `Desconocido` category | Preserve explicit unknown status. |
| Numeric imputation | Mean of observed predictor values; construction years rounded to an integer | Follows exercise requirements while retaining a valid year type; mean may be sensitive to skew. |
| Categorical imputation | Randomly draw categories with observed frequencies; fixed seed | Follows exercise requirements while making runs reproducible. |
| Outcomes | Do not fill missing `price` or `luxury` | Prevent fabricated training labels. |

## What the outputs mean

- `numeric_profile_original.csv`: original numeric summary including skewness, kurtosis, distinct values.
- `categorical_profile_original.csv`: original categorical frequencies.
- `recoding_frequencies_original.csv`: frequencies of bedrooms, bathrooms, floors and renovation years before recoding.
- `outlier_review.csv`: original values and action (`flag` or `replace`) for observations selected by the dual screening rule.
- `implausible_bedrooms_review.csv`: input row index, original bedroom count and living-area value for review; generated locally, not committed to the public repository.
- `missingness_before_imputation.png`: proportion missing **after** structural cleaning and row/column filtering, **before** imputation (generated when missingness exists).
- `missingness_correlations.png`: association between missingness indicators (only when multiple fields have variable missingness).
- `numeric_profile_cleaned.csv` and `categorical_profile_cleaned.csv`: summaries after preprocessing.
- `housing_cleaned.csv`: resulting table. Target nulls, if any, are deliberately retained.
- `cleaning_report.json`: counts, deletion choices, remaining missingness and outcome consistency check.

## Review flags, not automatic conclusions

- A flagged area value can be valid (e.g. a very large property).
- Missingness due to data collection may not be missing completely at random; empirical-frequency imputation is not a causal model.
- Keeping `renovated` but dropping `yr_renovated` sacrifices historical information as explicitly requested by the exercise.
- The prepared categories and target definitions belong to the coursework's business rules and should be adapted to a new dataset.
- The 29 implausible bedroom counts were corrected by treating them as missing; grouping them directly into `5+` would hide the data errors.
- One exact duplicate occurs in the Excel; without a transaction identifier we leave it flagged rather than assuming it is a duplicate sale.
- Lot-size values are highly right-skewed; the exercise-required mean imputation (~14,869) is substantially higher than the observed median (~7,618) and is not necessarily the best business choice.

## Reproducibility and attribution

The original exercise used functions distributed to students in `FuncionesMineria.py`. This independent version uses pandas and NumPy directly and does not include that instructor-provided source file. Ten synthetic tests validate coding behaviour. The complete 5,000-row workbook was then processed successfully; see `RESULTS.md` for the real-data audit. The original workbook and row-level outputs remain outside the distributable package.
