# Housing Sales Data Cleaning | Python & Pandas

A reproducible, auditable **data-cleaning case study** based on a graduate-level data mining exercise. The goal is to turn raw housing transaction records into a consistent dataset for subsequent statistical analysis or predictive modelling.

**Focus:** exploratory profiling, data quality, missing-value handling, category engineering, conservative outlier review, and reproducible imputations. This is a preprocessing project, **not** a house-price prediction model.

## Workflow

1. **Explore** the original dataset: numeric distributions, skewness, kurtosis, unique values and category frequencies.
2. **Validate** data types and standardise missing-value markers (`?`, `nan`, `NS/NC`), invalid binary codes, negative areas and other impossible values.
3. **Validate bedroom counts before recoding:** flag the 29–70 bedroom values as implausible for their recorded house sizes; only then group bedrooms, bathrooms, floors and condition categories. Derive `renovated` from the renovation year and remove the source column.
4. **Review anomalous records:** conservatively flag extreme living/lot/above-ground areas. Geographic coordinates and years are excluded from generic outlier rules because rare values can be legitimate.
5. **Analyse missingness:** calculate missing proportions per row; drop records/features with over 50% missing values (excluding the outcome variables).
6. **Impute inputs:** numerical missing values by the mean, categorical missing values through seeded sampling from observed categories, and an explicit `Desconocido` level for `waterfront`.
7. **Export an audit trail:** cleaned CSV, a JSON cleaning report, outlier review list, before/after profiles, frequencies used to justify recoding, and missingness plots when applicable.

## Project structure

```text
housing-sales-data-cleaning/
├── VentaDeViviendas.py   # End-to-end preprocessing pipeline
├── README.md
├── METHODOLOGY.md        # Cleaning rules and limitations
├── requirements.txt
├── .gitignore
├── data/README.md        # Dataset permission and paths
├── data/SYNTHETIC_example.xlsx  # Public, generated demo input
├── results/              # Aggregated audit and charts, no row-level data
├── RESULTS.md            # Real-dataset findings and interpretation
└── tests/test_cleaning.py
```

## How to run

```bash
python -m pip install -r requirements.txt
# First, try the included synthetic demonstration dataset:
python VentaDeViviendas.py --input data/SYNTHETIC_example.xlsx

# If you have the original coursework file locally:
python VentaDeViviendas.py --input data/VentaViviendas.xlsx
```

By default, unusual but potentially valid house sizes are **flagged**, not deleted. If the task calls for treating sufficiently extreme values as missing, explicitly use:

```bash
python VentaDeViviendas.py --input data/VentaViviendas.xlsx --outliers replace
```

Results are written to `outputs/` (ignored by Git). The random imputation uses a fixed seed (`--seed 42` by default).

Run the synthetic, data-independent tests with:

```bash
python -m unittest discover -s tests -v
```

## Key technical decisions

- Missing values are kept as actual nulls rather than the string `"nan"`.
- `yr_renovated == 0` correctly maps to `renovated = "0"`; positive years map to `"1"`. The original coursework script compared strings to numeric `0`, which risked labelling all houses as renovated.
- `price` and `luxury` are treated as **targets**; they are not imputed or automatically removed based on extreme predictor values. The `cleaning_report.json` checks whether `luxury` matches the rule `price > $500,000`.
- The numeric `prop_missings` feature is kept as a proportion, not turned into dozens of arbitrary text categories.
- In this specific dataset, bedroom counts jumped from 10 directly to 29–70; 29 implausible counts were converted to missing before category grouping. The >10 threshold is empirically chosen for this dataset, **not** a universal housing rule.
- Outlier screening is intentionally limited to area measurements. It is an exploratory rule, not evidence that an observation is wrong.
- No custom code from the instructor's `FuncionesMineria.py` is redistributed. The necessary functionality has been implemented independently with standard libraries.

## Verified results from the 5,000-row Excel

| Check | Result |
|---|---:|
| Original / retained properties | 5,000 / 5,000 |
| Unreasonable bedroom counts (29–70) set to missing | 29 |
| Lot-size missing codes (`-1`) | 382 |
| Waterfront missing codes (`-1`) | 106 |
| Unknown condition codes (`?`) | 40 |
| Construction / renovation dates after sale | 3 / 1 |
| Extreme area measurements flagged (not deleted) | 269 |
| Input-feature missing values after imputation | 0 |
| Duplicate rows found (kept for review) | 1 |
| `luxury` / `price` target inconsistencies | 0 |

The 269 area flags comprise 266 lot-size values, two living-area values, and one above-ground-area value. A flag does not imply a data entry error. See the [complete results and caveats](RESULTS.md).

![Missing values after validation, before imputation](results/missingness_before_imputation.png)

## Dataset and limitations

The original source workbook **`VentaViviendas.xlsx` is not included** because its public redistribution rights have not been established. The accompanying 60-row `SYNTHETIC_example.xlsx` was independently generated and is safe to share. The code **was executed on all 5,000 original rows** to verify the cleaning behaviour, and only aggregated statistics and charts are included in `results/`. See [RESULTS.md](RESULTS.md). Obtain permission before publishing the original workbook or the row-level cleaned data.

This study documents a cleaning workflow rather than establishing that the resulting data are suitable for every downstream model. In particular:

- Automatically removing statistical outliers can discard genuine luxury homes, so the default policy flags them for review.
- Mean and random-category imputation can affect distributions and correlations; more advanced modelling may need different strategies.
- If these data are used for prediction, split training/test sets **before fitting** imputers or any data-driven preprocessing to avoid leakage.
- `luxury` is derived from price. **Never use price to predict luxury or luxury to predict price** when assessing independent predictive ability.
- The actual 5,000-row file has now been analysed and verified with the pipeline. Ten automated tests also check key behaviours using synthetic fixtures. Results and figures refer to the real dataset unless labelled *synthetic*.

## Context

Refactored from my data-mining coursework exercise to demonstrate hands-on data-quality reasoning and maintainable Python. The original task covered exploratory summaries, recoding, missingness patterns, outliers, and imputation.
