"""Synthetic tests: no original housing transactions are required."""

import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from VentaDeViviendas import clean_sales_data, load_sales_data, run_pipeline


def example_houses(n=60):
    idx = np.arange(n)
    prices = 200_000 + idx * 7_000
    return pd.DataFrame({
        "year": 2014 + idx % 2,
        "month": idx % 12 + 1,
        "price": prices.astype(float),
        "luxury": (prices > 500_000).astype(int),
        "bedrooms": 2 + idx % 4,
        "bathrooms": 1 + (idx % 5) * 0.5,
        "sqft_living": 1_200 + idx * 13.0,
        "sqft_lot": 5_000 + idx * 11.0,
        "sqft_above": 1_000 + idx * 9.0,
        "floors": 1 + (idx % 6) * 0.5,
        "waterfront": idx % 2,
        "view": idx % 2,
        "condition": np.where(idx % 4 == 0, "D", "B"),
        "yr_built": 1980 + idx % 20,
        "yr_renovated": np.where(idx % 10 == 0, 2008, 0),
        "basement": idx % 2,
        "lat": 47.40 + idx * 0.0001,
        "long": -122.3 + idx * 0.0001,
    })


class TestHousingCleaning(unittest.TestCase):
    def test_renovated_keeps_true_zeros(self):
        data = example_houses()
        cleaned, report, _, _ = clean_sales_data(data)
        self.assertEqual(cleaned.loc[1, "renovated"], "0")
        self.assertEqual(cleaned.loc[0, "renovated"], "1")
        self.assertNotIn("yr_renovated", cleaned)
        self.assertEqual(report["luxury_price_mismatches"], 0)

    def test_invalid_values_and_groups(self):
        data = example_houses()
        data.loc[1, "sqft_lot"] = -1
        data.loc[2, "waterfront"] = -1
        data.loc[3, "condition"] = "?"
        data.loc[4, "bedrooms"] = 0
        data.loc[5, "bathrooms"] = 4
        data.loc[6, "floors"] = 3.5
        cleaned, _, _, before = clean_sales_data(data)
        self.assertTrue(pd.isna(before.loc[1, "sqft_lot"]))
        self.assertGreater(cleaned.loc[1, "sqft_lot"], 0)
        self.assertEqual(cleaned.loc[2, "waterfront"], "Desconocido")
        self.assertEqual(cleaned.loc[4, "bedrooms"], "0-1")
        self.assertEqual(cleaned.loc[5, "bathrooms"], "3+")
        self.assertEqual(cleaned.loc[6, "floors"], "2.5+")
        self.assertTrue(cleaned.loc[1, "prop_missings"] > 0)
        self.assertTrue(pd.api.types.is_numeric_dtype(cleaned["prop_missings"]))
        self.assertEqual(int(cleaned.drop(columns=["price", "luxury"]).isna().sum().sum()), 0)

    def test_implausible_bedrooms_detected_before_grouping(self):
        data = example_houses()
        data.loc[1, "bedrooms"] = 42
        cleaned, report, _, before = clean_sales_data(data, seed=3)
        self.assertEqual(report["implausible_bedrooms_set_missing"], 1)
        self.assertEqual(report["bedroom_review_threshold"], 10)
        self.assertTrue(pd.isna(before.loc[1, "bedrooms"]))
        self.assertIn(cleaned.loc[1, "bedrooms"], {"0-1", "2", "3", "4", "5+"})

    def test_duplicate_rows_are_flagged_but_not_dropped(self):
        data = example_houses()
        data.loc[3] = data.loc[2]
        cleaned, report, _, _ = clean_sales_data(data)
        self.assertEqual(report["identical_duplicate_rows_identified_not_removed"], 1)
        self.assertEqual(len(cleaned), len(data))

    def test_construction_year_imputation_is_integer(self):
        data = example_houses()
        data.loc[1, "yr_built"] = 2020  # Sale in 2015: impossible date.
        cleaned, _, _, before = clean_sales_data(data)
        self.assertTrue(pd.isna(before.loc[1, "yr_built"]))
        self.assertEqual(float(cleaned.loc[1, "yr_built"]) % 1, 0)

    def test_flag_outliers_vs_replace(self):
        data = example_houses()
        data.loc[20, "sqft_lot"] = 1_000_000
        kept, _, audit, _ = clean_sales_data(data, outlier_policy="flag")
        replaced, _, audit_replaced, _ = clean_sales_data(data, outlier_policy="replace")
        self.assertEqual(kept.loc[20, "sqft_lot"], 1_000_000)
        self.assertLess(replaced.loc[20, "sqft_lot"], 10_000)
        self.assertIn("sqft_lot", audit["column"].tolist())
        self.assertEqual(len(audit), len(audit_replaced))

    def test_random_imputation_is_reproducible(self):
        data = example_houses()
        data.loc[[3, 5, 7, 9], "condition"] = "?"
        result_a, *_ = clean_sales_data(data, seed=123)
        result_b, *_ = clean_sales_data(data, seed=123)
        pd.testing.assert_frame_equal(result_a, result_b)

    def test_targets_are_not_imputed(self):
        data = example_houses()
        data.loc[2, "price"] = np.nan
        cleaned, _, _, _ = clean_sales_data(data)
        self.assertTrue(pd.isna(cleaned.loc[2, "price"]))
        self.assertEqual(len(cleaned), len(data))

    def test_pipeline_reads_excel_and_exports_audit(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            example_houses().rename(columns={"price": "Price", "luxury": "Luxury"}).to_excel(
                tmp / "VentaViviendas.xlsx", index=False
            )
            loaded = load_sales_data(tmp / "VentaViviendas.xlsx")
            self.assertIn("price", loaded)
            report = run_pipeline(tmp / "VentaViviendas.xlsx", tmp / "outputs")
            self.assertEqual(report["final_rows"], 60)
            self.assertTrue((tmp / "outputs" / "housing_cleaned.csv").is_file())
            self.assertTrue((tmp / "outputs" / "cleaning_report.json").is_file())
            self.assertTrue((tmp / "outputs" / "outlier_review.csv").is_file())
            self.assertTrue((tmp / "outputs" / "implausible_bedrooms_review.csv").is_file())

    def test_missing_excel_gives_helpful_error(self):
        with self.assertRaisesRegex(FileNotFoundError, "--input"):
            load_sales_data(Path("/missing/housing-data.xlsx"))


if __name__ == "__main__":
    unittest.main()
