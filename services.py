import re
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest


def read_dataset(filepath):
    path = str(filepath)
    if path.lower().endswith(".csv"):
        return pd.read_csv(path)
    return pd.read_excel(path)


def empty_string_count(df):
    return int(df.astype("object").apply(
        lambda column: column.map(lambda value: isinstance(value, str) and value.strip() == "")
    ).to_numpy().sum())


def outlier_count(series):
    numeric = pd.to_numeric(series, errors="coerce").dropna()
    if len(numeric) < 4:
        return 0
    q1 = numeric.quantile(0.25)
    q3 = numeric.quantile(0.75)
    iqr = q3 - q1
    if iqr == 0:
        return 0
    lower = q1 - 1.5 * iqr
    upper = q3 + 1.5 * iqr
    return int(((numeric < lower) | (numeric > upper)).sum())


def quality_score(df):
    if df.empty:
        return 0.0
    rows = len(df)
    columns = len(df.columns)
    total_cells = rows * columns
    missing = int(df.isna().sum().sum())
    completeness = ((total_cells - missing) / total_cells) * 100 if total_cells else 100
    duplicate_penalty = (int(df.duplicated().sum()) / rows) * 20 if rows else 0

    empty_cells = empty_string_count(df)
    empty_penalty = (empty_cells / total_cells) * 10 if total_cells else 0

    constant_columns = sum(1 for column in df.columns if df[column].nunique(dropna=True) <= 1)
    constant_penalty = (constant_columns / columns) * 10 if columns else 0

    score = completeness - duplicate_penalty - empty_penalty - constant_penalty
    return round(max(0.0, min(100.0, score)), 2)


def analyse_dataset(df):
    total_rows = len(df)
    total_columns = len(df.columns)
    missing_values = int(df.isna().sum().sum())
    duplicate_rows = int(df.duplicated().sum())
    empty_strings = empty_string_count(df)
    total_cells = total_rows * total_columns
    completeness = round(((total_cells - missing_values) / total_cells) * 100, 2) if total_cells else 100.0

    column_results = []
    for column in df.columns:
        series = df[column]
        missing = int(series.isna().sum())
        unique = int(series.nunique(dropna=True))
        dtype = str(series.dtype)
        outliers = outlier_count(series) if pd.api.types.is_numeric_dtype(series) else 0
        missing_pct = round((missing / total_rows) * 100, 2) if total_rows else 0
        empty_col = bool(series.notna().sum() == 0)
        constant = bool(unique <= 1 and total_rows > 0)
        high_cardinality = bool(total_rows > 0 and unique / total_rows >= 0.9)
        issues = missing + empty_strings
        status = "Good"
        if empty_col:
            status = "Empty"
        elif missing_pct >= 20 or outliers or constant or high_cardinality:
            status = "Needs Review"
        column_results.append({
            "name": str(column),
            "dtype": dtype,
            "total": total_rows,
            "missing": missing,
            "missing_pct": missing_pct,
            "unique": unique,
            "outliers": outliers,
            "constant": constant,
            "high_cardinality": high_cardinality,
            "status": status,
        })

    return {
        "total_rows": total_rows,
        "total_columns": total_columns,
        "missing_values": missing_values,
        "duplicate_rows": duplicate_rows,
        "empty_strings": empty_strings,
        "completeness": completeness,
        "quality_score": quality_score(df),
        "column_results": column_results,
    }


def preview_dataframe(df, page=1, per_page=25, search=""):
    page = max(1, int(page or 1))
    per_page = max(10, min(100, int(per_page or 25)))
    filtered = df
    if search:
        mask = df.astype("string").apply(
            lambda column: column.str.contains(search, case=False, na=False, regex=False)
        ).any(axis=1)
        filtered = df.loc[mask]
    total = len(filtered)
    pages = max(1, (total + per_page - 1) // per_page)
    page = min(page, pages)
    start = (page - 1) * per_page
    end = start + per_page
    records = filtered.iloc[start:end].where(pd.notna(filtered.iloc[start:end]), None).to_dict(orient="records")
    return records, total, pages, page, per_page


def clean_dataset(df, options, numeric_method="median", categorical_fill="Unknown"):
    cleaned = df.copy()
    applied = []

    if "standardize_names" in options:
        cleaned.columns = [
            re.sub(r"[^a-zA-Z0-9]+", "_", str(column).strip()).strip("_").lower()
            for column in cleaned.columns
        ]
        applied.append("Standardized column names")

    if "remove_empty_columns" in options:
        before = len(cleaned.columns)
        cleaned = cleaned.dropna(axis=1, how="all")
        cleaned = cleaned.loc[:, ~(cleaned.astype("string").fillna("").apply(lambda column: column.str.strip().eq("").all()).to_numpy())]
        if len(cleaned.columns) < before:
            applied.append("Removed fully empty columns")

    if "remove_empty_rows" in options:
        before = len(cleaned)
        cleaned = cleaned.dropna(axis=0, how="all")
        cleaned = cleaned[~cleaned.astype("string").fillna("").apply(lambda row: row.str.strip().eq("").all(), axis=1)]
        if len(cleaned) < before:
            applied.append("Removed fully empty rows")

    if "trim_whitespace" in options:
        for column in cleaned.select_dtypes(include=["object"]).columns:
            cleaned[column] = cleaned[column].map(
                lambda value: value.strip() if isinstance(value, str) else value
            )
        applied.append("Removed surrounding whitespace")

    if "normalize_text" in options:
        for column in cleaned.select_dtypes(include=["object"]).columns:
            cleaned[column] = cleaned[column].map(
                lambda value: re.sub(r"\s+", " ", value).lower() if isinstance(value, str) else value
            )
        applied.append("Normalized text values")

    if "convert_types" in options:
        cleaned = cleaned.apply(lambda column: pd.to_numeric(column, errors="ignore") if column.dtype == "object" else column)
        for column in cleaned.select_dtypes(include=["object"]).columns:
            converted = pd.to_datetime(cleaned[column], errors="coerce")
            ratio = converted.notna().sum() / max(cleaned[column].notna().sum(), 1)
            if ratio >= 0.8:
                cleaned[column] = converted
        applied.append("Converted safe numeric and date types")

    if "fill_numeric" in options:
        count = 0
        for column in cleaned.select_dtypes(include=[np.number]).columns:
            if cleaned[column].isna().any():
                value = cleaned[column].median() if numeric_method == "median" else cleaned[column].mean()
                if pd.isna(value):
                    value = 0
                cleaned[column] = cleaned[column].fillna(value)
                count += 1
        if count:
            applied.append(f"Filled missing numeric values using {numeric_method}")

    if "fill_categorical" in options:
        count = 0
        for column in cleaned.columns:
            if cleaned[column].isna().any() and not pd.api.types.is_numeric_dtype(cleaned[column]):
                if categorical_fill == "__mode__":
                    modes = cleaned[column].mode(dropna=True)
                    value = modes.iloc[0] if not modes.empty else "Unknown"
                else:
                    value = categorical_fill or "Unknown"
                cleaned[column] = cleaned[column].fillna(value)
                count += 1
        if count:
            applied.append("Filled missing categorical values")

    if "remove_duplicates" in options:
        before = len(cleaned)
        cleaned = cleaned.drop_duplicates()
        if len(cleaned) < before:
            applied.append("Removed duplicate rows")

    return cleaned, applied


def detect_anomalies(df, columns, contamination=0.05):
    available = [column for column in columns if column in df.columns]
    if not available:
        return df.assign(anomaly=-1, anomaly_score=0.0), "No numeric columns selected."

    numeric = df[available].apply(pd.to_numeric, errors="coerce")
    usable = numeric.dropna(axis=1, how="all")
    usable = usable.fillna(usable.median(numeric_only=True)).fillna(0)
    if usable.empty or len(usable) < 2:
        return df.assign(anomaly=-1, anomaly_score=0.0), "Not enough numeric data to run Isolation Forest."

    model = IsolationForest(contamination=contamination, random_state=42)
    labels = model.fit_predict(usable)
    scores = model.score_samples(usable)
    result = df.copy()
    result["anomaly"] = labels
    result["anomaly_score"] = scores
    return result, None
