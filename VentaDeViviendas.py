"""Auditoría y depuración reproducible de datos de venta de viviendas.

Ejecutar: python VentaDeViviendas.py --input data/VentaViviendas.xlsx
No requiere el módulo FuncionesMineria.py del material docente.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd


REQUIRED_COLUMNS = {
    "price", "luxury", "bedrooms", "bathrooms", "floors", "condition",
    "yr_renovated", "sqft_lot", "waterfront", "month",
}
NUMERIC_COLUMNS = {
    "year", "month", "price", "luxury", "bedrooms", "bathrooms",
    "sqft_living", "sqft_lot", "sqft_above", "floors", "waterfront",
    "view", "yr_built", "yr_renovated", "basement", "lat", "long",
}
BINARY_COLUMNS = ("luxury", "waterfront", "view", "basement")
OUTLIER_COLUMNS = ("sqft_living", "sqft_lot", "sqft_above")
BEDROOMS_REVIEW_THRESHOLD = 10  # Data-specific: observed levels jump from 10 to 29.
MISSING_MARKERS = {"", "?", "nan", "none", "null", "n/a", "na", "ns/nc", "nsnc"}


def load_sales_data(path: Path) -> pd.DataFrame:
    """Carga Excel y normaliza los nombres de las columnas."""
    if not path.is_file():
        raise FileNotFoundError(
            f"No se encuentra el Excel: {path}\n"
            "Guarda VentaViviendas.xlsx en data/ o indica su ruta con --input."
        )
    frame = pd.read_excel(path)
    frame.columns = [str(name).strip().lower().replace(" ", "_") for name in frame.columns]
    if not frame.columns.is_unique:
        raise ValueError("El Excel contiene columnas duplicadas tras normalizar sus nombres.")
    missing = REQUIRED_COLUMNS - set(frame.columns)
    if missing:
        raise ValueError(f"Faltan columnas necesarias: {', '.join(sorted(missing))}")
    if frame.empty:
        raise ValueError("El archivo de datos no contiene observaciones.")
    return frame


def numeric_profile(frame: pd.DataFrame) -> pd.DataFrame:
    """Resumen numérico: nulos, cardinalidad, asimetría y curtosis."""
    numeric = frame.select_dtypes(include="number")
    profile = numeric.describe().T if not numeric.empty else pd.DataFrame()
    if profile.empty:
        return profile
    profile["missing"] = numeric.isna().sum()
    profile["distinct"] = numeric.nunique(dropna=True)
    profile["skewness"] = numeric.skew()
    profile["excess_kurtosis"] = numeric.kurtosis()
    profile["range"] = numeric.max() - numeric.min()
    return profile


def categorical_profile(frame: pd.DataFrame) -> pd.DataFrame:
    """Frecuencias absolutas y porcentajes, incluyendo categorías ausentes."""
    columns = frame.select_dtypes(include=["object", "string", "category"]).columns
    rows = []
    for column in columns:
        freq = frame[column].astype("string").fillna("<MISSING>").value_counts()
        for value, count in freq.items():
            rows.append({
                "column": column, "value": str(value), "count": int(count),
                "percentage": round(100 * count / len(frame), 2),
            })
    return pd.DataFrame(rows, columns=["column", "value", "count", "percentage"])


def frequency_profile(frame: pd.DataFrame, columns: tuple[str, ...]) -> pd.DataFrame:
    """Revisa niveles de variables numéricas que podrían agruparse."""
    rows = []
    for column in columns:
        if column not in frame:
            continue
        counts = frame[column].astype("string").fillna("<MISSING>").value_counts()
        for value, count in counts.items():
            rows.append({
                "column": column, "value": str(value), "count": int(count),
                "percentage": round(100 * count / len(frame), 2),
            })
    return pd.DataFrame(rows, columns=["column", "value", "count", "percentage"])


def as_category(series: pd.Series) -> pd.Series:
    """Convierte categorías numéricas a texto sin crear el falso valor 'nan'."""
    values = pd.to_numeric(series, errors="coerce")
    return values.astype("Int64").astype("string")


def format_number(value: float) -> str:
    return f"{value:g}"


def group_bedrooms(series: pd.Series) -> pd.Series:
    result = pd.Series(pd.NA, index=series.index, dtype="string")
    valid = series.notna()
    result.loc[valid & (series <= 1)] = "0-1"
    result.loc[valid & (series >= 5)] = "5+"
    middle = valid & series.gt(1) & series.lt(5)
    result.loc[middle] = series.loc[middle].map(format_number)
    return result


def group_bathrooms(series: pd.Series) -> pd.Series:
    result = pd.Series(pd.NA, index=series.index, dtype="string")
    valid = series.notna()
    result.loc[valid & (series <= 1)] = "0-1"
    result.loc[valid & (series >= 3)] = "3+"
    middle = valid & series.gt(1) & series.lt(3)
    result.loc[middle] = series.loc[middle].map(format_number)
    return result


def group_floors(series: pd.Series) -> pd.Series:
    result = pd.Series(pd.NA, index=series.index, dtype="string")
    valid = series.notna()
    result.loc[valid & (series >= 2.5)] = "2.5+"
    lower = valid & series.lt(2.5)
    result.loc[lower] = series.loc[lower].map(format_number)
    return result


def outlier_mask(series: pd.Series) -> pd.Series:
    """Marca atípicos muy extremos por un criterio de dispersión y otro IQR.

    Para asimetría leve usa |z| > 3; para asimetría fuerte usa MAD > 8.
    En ambos casos exige también estar fuera de Q1-3·IQR / Q3+3·IQR.
    """
    flag = pd.Series(False, index=series.index)
    valid = series.dropna()
    if len(valid) < 8 or valid.nunique() < 4:
        return flag

    q1, q3 = valid.quantile([0.25, 0.75])
    iqr = q3 - q1
    if iqr <= 0:
        return flag
    iqr_extreme = series.lt(q1 - 3 * iqr) | series.gt(q3 + 3 * iqr)

    if abs(valid.skew()) < 1:
        std = valid.std()
        dispersion_extreme = (series - valid.mean()).abs() / std > 3 if std > 0 else flag
    else:
        median = valid.median()
        mad = 1.4826 * (valid - median).abs().median()
        dispersion_extreme = (series - median).abs() / mad > 8 if mad > 0 else flag
    return (iqr_extreme & dispersion_extreme).fillna(False)


def impute_categorical(series: pd.Series, rng: np.random.Generator) -> pd.Series:
    """Imputación aleatoria reproducible con probabilidades empíricas."""
    result = series.astype("string").copy()
    missing = result.isna()
    if not missing.any():
        return result
    probabilities = result.dropna().value_counts(normalize=True)
    if probabilities.empty:
        return result
    sampled = rng.choice(
        probabilities.index.to_numpy(dtype=str),
        size=int(missing.sum()),
        p=probabilities.to_numpy(),
    )
    result.loc[missing] = sampled
    return result


def prepare_columns(raw: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Normalización de nulos, reglas de dominio y recodificación."""
    df = raw.copy()
    initial_missing = int(df.isna().sum().sum())
    duplicated_transactions = int(df.duplicated().sum())

    # 1. Identificar marcadores de ausencia y convertir campos numéricos.
    for column in df.columns:
        if df[column].dtype == "object" or pd.api.types.is_string_dtype(df[column]):
            cleaned = df[column].astype("string").str.strip()
            df[column] = cleaned.mask(cleaned.str.lower().isin(MISSING_MARKERS))
        if column in NUMERIC_COLUMNS:
            df[column] = pd.to_numeric(df[column], errors="coerce")

    # 2. Tratar códigos inválidos y valores imposibles como faltantes.
    for column in ("price", "sqft_living", "sqft_lot", "sqft_above"):
        if column in df:
            df.loc[df[column] <= 0, column] = np.nan
    for column in ("bedrooms", "bathrooms"):
        df.loc[df[column] < 0, column] = np.nan
    df.loc[df["bedrooms"].notna() & (df["bedrooms"] % 1 != 0), "bedrooms"] = np.nan
    df.loc[df["floors"] <= 0, "floors"] = np.nan
    df.loc[~df["month"].between(1, 12) | (df["month"] % 1 != 0), "month"] = np.nan
    for column in BINARY_COLUMNS:
        if column in df:
            df.loc[~df[column].isin([0, 1]) & df[column].notna(), column] = np.nan
    df.loc[df["yr_renovated"] < 0, "yr_renovated"] = np.nan
    for column, low, high in (("lat", -90, 90), ("long", -180, 180)):
        if column in df:
            df.loc[df[column].notna() & ~df[column].between(low, high), column] = np.nan
    if "year" in df:
        df.loc[df["year"] < 1800, "year"] = np.nan
    if "yr_built" in df:
        df.loc[df["yr_built"] < 1800, "yr_built"] = np.nan
    if "year" in df and "yr_built" in df:
        df.loc[df["yr_built"] > df["year"], "yr_built"] = np.nan
    if "year" in df:
        df.loc[df["yr_renovated"] > df["year"], "yr_renovated"] = np.nan
    if "condition" in df:
        df["condition"] = df["condition"].astype("string").str.upper()
        df.loc[~df["condition"].isin(["A", "B", "C", "D"]) & df["condition"].notna(), "condition"] = pd.NA

    # 3. Marcar recuentos inverosímiles antes de agrupar habitaciones.
    # En estos datos aparecen valores 0..10 y después 29..70, sin ningún 11..28.
    # No son viviendas de 29–70 habitaciones plausibles para sus superficies.
    suspect_bedrooms = df["bedrooms"].gt(BEDROOMS_REVIEW_THRESHOLD)
    suspect_bedroom_count = int(suspect_bedrooms.sum())
    df.loc[suspect_bedrooms, "bedrooms"] = np.nan

    # 4. Agrupar categorías poco frecuentes y crear la variable de renovación.
    df["bedrooms"] = group_bedrooms(df["bedrooms"])
    df["bathrooms"] = group_bathrooms(df["bathrooms"])
    df["floors"] = group_floors(df["floors"])
    df["condition"] = df["condition"].replace({"C": "C-D", "D": "C-D"})
    renovation = df["yr_renovated"]
    df["renovated"] = pd.Series(pd.NA, index=df.index, dtype="string")
    df.loc[renovation.notna(), "renovated"] = np.where(renovation.dropna() > 0, "1", "0")
    df = df.drop(columns="yr_renovated")
    for column in (*BINARY_COLUMNS, "year", "month"):
        if column in df:
            df[column] = as_category(df[column])

    annotations = {
        "missing_cells_in_original_excel": initial_missing,
        "missing_cells_after_validation": int(df.isna().sum().sum()),
        "implausible_bedrooms_set_missing": suspect_bedroom_count,
        "bedroom_review_threshold": BEDROOMS_REVIEW_THRESHOLD,
        "identical_duplicate_rows_identified_not_removed": duplicated_transactions,
    }
    return df, annotations


def clean_sales_data(
    raw: pd.DataFrame,
    *,
    seed: int = 42,
    outlier_policy: str = "flag",
    missing_limit: float = 0.5,
) -> tuple[pd.DataFrame, dict, pd.DataFrame, pd.DataFrame]:
    """Realiza la depuración y devuelve datos, informe, auditoría y datos preimputación."""
    if outlier_policy not in ("flag", "replace"):
        raise ValueError("outlier_policy debe ser 'flag' o 'replace'.")
    if not 0 <= missing_limit < 1:
        raise ValueError("missing_limit debe estar en [0, 1).")

    df, annotations = prepare_columns(raw)
    original_count = len(df)
    audit = []

    # 5. Detectar atípicos en superficies (no automáticamente en geografía o fechas).
    for column in OUTLIER_COLUMNS:
        if column not in df:
            continue
        flagged = outlier_mask(df[column])
        for idx, value in df.loc[flagged, column].items():
            audit.append({"row_index": int(idx), "column": column,
                          "original_value": float(value), "action": outlier_policy})
        if outlier_policy == "replace":
            df.loc[flagged, column] = np.nan
    outlier_audit = pd.DataFrame(audit, columns=["row_index", "column", "original_value", "action"])

    # 6. Estudiar y filtrar filas y variables con demasiados valores perdidos.
    targets = [name for name in ("price", "luxury") if name in df]
    features = df.drop(columns=targets)
    df["prop_missings"] = features.isna().mean(axis=1)
    keep_rows = df["prop_missings"] <= missing_limit
    df = df.loc[keep_rows].copy()
    feature_missing = df.drop(columns=[*targets, "prop_missings"]).isna().mean()
    dropped_columns = feature_missing[feature_missing > missing_limit].index.tolist()
    df = df.drop(columns=dropped_columns)
    before_imputation = df.copy()

    # 7. Conservar 'Desconocido' para waterfront e imputar el resto.
    if "waterfront" in df:
        df["waterfront"] = df["waterfront"].fillna("Desconocido")
    rng = np.random.default_rng(seed)
    for column in df.drop(columns=[*targets, "prop_missings"]).columns:
        if pd.api.types.is_numeric_dtype(df[column]):
            if df[column].isna().any():
                mean_value = df[column].mean()
                if column == "yr_built":
                    # Construction years are integers even when mean-imputed.
                    mean_value = round(mean_value)
                df[column] = df[column].fillna(mean_value)
        else:
            df[column] = impute_categorical(df[column], rng)

    # 8. Validar resultados y documentar la depuración realizada.
    remaining_input_nulls = int(df.drop(columns=targets).isna().sum().sum())
    if remaining_input_nulls:
        raise RuntimeError(f"Quedan {remaining_input_nulls} valores faltantes en variables predictoras.")

    inconsistent_luxury = 0
    if "luxury" in df and "price" in df:
        valid_targets = df["luxury"].isin(["0", "1"]) & df["price"].notna()
        expected = (df.loc[valid_targets, "price"] > 500_000).astype(int).astype(str)
        inconsistent_luxury = int((df.loc[valid_targets, "luxury"] != expected).sum())

    report = {
        "original_rows": original_count,
        "final_rows": int(len(df)),
        "removed_rows": int(original_count - len(df)),
        "removed_columns": dropped_columns,
        "extreme_outliers_identified": int(len(outlier_audit)),
        "outlier_policy": outlier_policy,
        "missing_limit": missing_limit,
        "seed": seed,
        "missing_before_imputation": {k: int(v) for k, v in before_imputation.isna().sum().items()},
        "missing_after_imputation": {k: int(v) for k, v in df.isna().sum().items()},
        "luxury_price_mismatches": inconsistent_luxury,
        **annotations,
    }
    return df, report, outlier_audit, before_imputation


def save_missingness_chart(frame: pd.DataFrame, output_dir: Path) -> None:
    """Genera una gráfica de la proporción de ausencia previa a imputación."""
    missing = frame.isna().mean().sort_values(ascending=False)
    missing = missing[missing > 0]
    if missing.empty:
        return
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(9, max(3.5, len(missing) * 0.35)))
    ax.barh(missing.index[::-1], (100 * missing)[::-1])
    ax.set_xlabel("Porcentaje de datos faltantes")
    ax.set_title("Valores faltantes antes de la imputación")
    fig.tight_layout()
    fig.savefig(output_dir / "missingness_before_imputation.png", dpi=150)
    plt.close(fig)


def save_missingness_correlations(frame: pd.DataFrame, output_dir: Path) -> None:
    """Estudia si varios campos tienden a estar ausentes conjuntamente."""
    indicators = frame.isna()
    varying = indicators.columns[indicators.nunique() > 1]
    if len(varying) < 2:
        return
    correlation = indicators[varying].astype(int).corr()
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(max(5, 0.6 * len(varying)), max(4, 0.6 * len(varying))))
    image = ax.imshow(correlation, vmin=-1, vmax=1, cmap="coolwarm")
    ax.set_xticks(range(len(varying)), varying, rotation=60, ha="right")
    ax.set_yticks(range(len(varying)), varying)
    ax.set_title("Correlación entre indicadores de ausencia")
    fig.colorbar(image, ax=ax, shrink=0.8)
    fig.tight_layout()
    fig.savefig(output_dir / "missingness_correlations.png", dpi=150)
    plt.close(fig)


def run_pipeline(input_path: Path, output_dir: Path, *, seed: int = 42,
                 outlier_policy: str = "flag") -> dict:
    """Ejecuta el proyecto desde el Excel hasta sus resultados auditables."""
    raw = load_sales_data(input_path)
    output_dir.mkdir(parents=True, exist_ok=True)

    # Los recuentos inverosímiles se auditan antes de convertirlos en nulos.
    suspect = raw.loc[raw["bedrooms"].gt(BEDROOMS_REVIEW_THRESHOLD),
                      ["bedrooms", "sqft_living"]].copy()
    suspect.index.name = "original_row_index"
    suspect.to_csv(output_dir / "implausible_bedrooms_review.csv")

    # 1. Describir las variables originales.
    numeric_profile(raw).to_csv(output_dir / "numeric_profile_original.csv")
    categorical_profile(raw).to_csv(output_dir / "categorical_profile_original.csv", index=False)
    frequency_profile(raw, ("bedrooms", "bathrooms", "floors", "yr_renovated")).to_csv(
        output_dir / "recoding_frequencies_original.csv", index=False
    )

    # 2. Depurar variables, analizar ausencias e imputar.
    cleaned, report, outliers, pre_imputation = clean_sales_data(
        raw, seed=seed, outlier_policy=outlier_policy,
    )

    # 3. Exportar datos y documentación para su revisión.
    cleaned.to_csv(output_dir / "housing_cleaned.csv", index=False)
    outliers.to_csv(output_dir / "outlier_review.csv", index=False)
    categorical_profile(cleaned).to_csv(output_dir / "categorical_profile_cleaned.csv", index=False)
    numeric_profile(cleaned).to_csv(output_dir / "numeric_profile_cleaned.csv")
    save_missingness_chart(pre_imputation, output_dir)
    save_missingness_correlations(pre_imputation, output_dir)
    (output_dir / "cleaning_report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return report


def main() -> None:
    root = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=root / "data" / "VentaViviendas.xlsx")
    parser.add_argument("--output-dir", type=Path, default=root / "outputs")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--outliers", choices=("flag", "replace"), default="flag",
                        help="'flag' para revisar; 'replace' para convertir extremos a NaN")
    args = parser.parse_args()
    report = run_pipeline(args.input, args.output_dir, seed=args.seed,
                          outlier_policy=args.outliers)
    print(f"Depuración terminada: {report['original_rows']} → {report['final_rows']} viviendas.")
    print(f"Atípicos marcados: {report['extreme_outliers_identified']}; "
          f"resultados en {args.output_dir.resolve()}")


if __name__ == "__main__":
    main()
