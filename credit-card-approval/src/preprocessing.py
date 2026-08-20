import json
import os
import zipfile
from dataclasses import dataclass
from typing import Dict, List, Tuple

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from constants import (
    APPLICATION_RECORD_RAW_PATH,
    CREDIT_RECORD_RAW_PATH,
    DATA_DIR,
    DATASET_ZIP_URL,
    FIGURES_DIR,
    MERGED_RAW_PATH,
    METADATA_PATH,
    MODELS_DIR,
    PREPROCESSOR_PATH,
    PROCESSED_DIR,
    PROCESSED_TEST_CSV,
    PROCESSED_TRAIN_CSV,
)

import urllib.request


BINARY_TARGET_REJECTED_STATUSES = {2, 3, 4, 5}


def _ensure_dirs():
    os.makedirs(os.path.join(DATA_DIR, "raw"), exist_ok=True)
    os.makedirs(PROCESSED_DIR, exist_ok=True)
    os.makedirs(MODELS_DIR, exist_ok=True)
    os.makedirs(FIGURES_DIR, exist_ok=True)


def download_and_extract_datasets():
    _ensure_dirs()

    zip_path = os.path.join(DATA_DIR, "datasets.zip")

    if not (os.path.exists(APPLICATION_RECORD_RAW_PATH) and os.path.exists(CREDIT_RECORD_RAW_PATH)):
        if not os.path.exists(zip_path):
            urllib.request.urlretrieve(DATASET_ZIP_URL, zip_path)

        with zipfile.ZipFile(zip_path, "r") as z:
            z.extractall(os.path.join(DATA_DIR, "raw"))

    # Handle extraction paths (dataset may be nested under datasets/)
    extracted_dir = os.path.join(DATA_DIR, "raw", "datasets")



    if os.path.isdir(extracted_dir):
        app_path = os.path.join(extracted_dir, "application_record.csv")
        cred_path = os.path.join(extracted_dir, "credit_record.csv")
        if os.path.exists(app_path) and os.path.exists(cred_path):
            # Move/copy to expected locations
            import shutil
            os.makedirs(os.path.dirname(APPLICATION_RECORD_RAW_PATH), exist_ok=True)
            shutil.copy2(app_path, APPLICATION_RECORD_RAW_PATH)

            shutil.copy2(cred_path, CREDIT_RECORD_RAW_PATH)



def load_and_merge() -> pd.DataFrame:
    app = pd.read_csv(APPLICATION_RECORD_RAW_PATH)
    cred = pd.read_csv(CREDIT_RECORD_RAW_PATH)

    # Build binary target: rejected if any status in {2,3,4,5}
    cred_grouped = cred.groupby("ID")["STATUS"].apply(
        lambda s: int(any(str(x).strip() in {"2", "3", "4", "5"} for x in s))
    )

    # cred_grouped currently 1 for rejected, 0 for approved; map to TARGET: 0 rejected, 1 approved
    target = cred_grouped.rename("target_rejected_flag")
    target_df = target.reset_index()
    target_df["TARGET"] = target_df["target_rejected_flag"].apply(lambda x: 0 if x == 1 else 1)

    merged = app.merge(target_df[["ID", "TARGET"]], on="ID", how="inner")
    merged = merged.drop_duplicates(subset=["ID"], keep="first")

    # Save merged for inspection
    os.makedirs(PROCESSED_DIR, exist_ok=True)
    merged.to_csv(MERGED_RAW_PATH, index=False)
    return merged


def engineer_features(df: pd.DataFrame) -> Tuple[pd.DataFrame, List[str], List[str]]:
    df = df.copy()

    # Fill missing occupation
    if "OCCUPATION_TYPE" in df.columns:
        df["OCCUPATION_TYPE"] = df["OCCUPATION_TYPE"].fillna("Unknown")

    # Remove duplicates excluding ID
    non_id_cols = [c for c in df.columns if c != "ID"]
    df = df.drop_duplicates(subset=non_id_cols, keep="first")

    # Sentinel conversion
    sentinel = 365243
    df["AGE_YEARS"] = df["DAYS_BIRTH"].apply(lambda x: 0 if x == sentinel else abs(x) / 365.25)
    df["EMPLOYED_YEARS"] = df["DAYS_EMPLOYED"].apply(lambda x: 0 if x == sentinel else max(0, abs(x)) / 365.25)

    # Encode simple binaries
    df["CODE_GENDER"] = df["CODE_GENDER"].map({"M": 1, "F": 0}).fillna(0).astype(int)
    df["FLAG_OWN_CAR"] = df["FLAG_OWN_CAR"].map({"Y": 1, "N": 0}).fillna(0).astype(int)
    df["FLAG_OWN_REALTY"] = df["FLAG_OWN_REALTY"].map({"Y": 1, "N": 0}).fillna(0).astype(int)

    # Drop constant/no-signal
    if "FLAG_MOBIL" in df.columns:
        df = df.drop(columns=["FLAG_MOBIL"])

    # Drop ID from features later in preprocessing pipeline
    return df, non_id_cols, []


def build_preprocessor(df: pd.DataFrame) -> Tuple[ColumnTransformer, Dict[str, List[str]]]:
    numeric_features = ["CNT_CHILDREN", "AMT_INCOME_TOTAL", "AGE_YEARS", "EMPLOYED_YEARS", "CNT_FAM_MEMBERS"]
    binary_features = ["CODE_GENDER", "FLAG_OWN_CAR", "FLAG_OWN_REALTY"]

    categorical_features = [
        "NAME_INCOME_TYPE",
        "NAME_EDUCATION_TYPE",
        "NAME_FAMILY_STATUS",
        "NAME_HOUSING_TYPE",
        "OCCUPATION_TYPE",
    ]

    preprocessor = ColumnTransformer(
        transformers=[
            ("num", StandardScaler(), numeric_features),
            ("bin", "passthrough", binary_features),
            ("cat", OneHotEncoder(handle_unknown="ignore"), categorical_features),
        ],
        remainder="drop",
    )

    meta = {
        "numeric_features": numeric_features,
        "binary_features": binary_features,
        "categorical_features": categorical_features,
        "all_feature_columns": numeric_features + binary_features + categorical_features,
    }
    return preprocessor, meta


def fit_transform_save(df: pd.DataFrame):
    os.makedirs(PROCESSED_DIR, exist_ok=True)
    os.makedirs(MODELS_DIR, exist_ok=True)

    # Target
    y = df["TARGET"].astype(int)
    X = df.drop(columns=["TARGET"])

    preprocessor, meta = build_preprocessor(df)

    # Split
    X_train, X_test, y_train, y_test = train_test_split(
        X,
        y,
        test_size=0.2,
        random_state=42,
        stratify=y,
    )

    # Fit only on train
    preprocessor.fit(X_train)

    X_train_proc = preprocessor.transform(X_train)
    X_test_proc = preprocessor.transform(X_test)

    # Save processed matrices as CSV for debugging (dense may be large; keep as ndarray)
    # We'll store as sparse-friendly arrays by writing dense for simplicity.
    # For large datasets this can be heavy, but manageable (~10k rows).
    pd.DataFrame(X_train_proc.toarray() if hasattr(X_train_proc, "toarray") else X_train_proc).assign(TARGET=y_train.values).to_csv(
        PROCESSED_TRAIN_CSV, index=False
    )
    pd.DataFrame(X_test_proc.toarray() if hasattr(X_test_proc, "toarray") else X_test_proc).assign(TARGET=y_test.values).to_csv(
        PROCESSED_TEST_CSV, index=False
    )

    joblib.dump(preprocessor, PREPROCESSOR_PATH)

    # Metadata for web form: list fields, types, dropdown options
    form_order = meta["all_feature_columns"]
    labels = {
        "CNT_CHILDREN": "Children count",
        "AMT_INCOME_TOTAL": "Total income",
        "AGE_YEARS": "Age (years)",
        "EMPLOYED_YEARS": "Employment duration (years)",
        "CNT_FAM_MEMBERS": "Family members",
        "CODE_GENDER": "Gender (M/F)",
        "FLAG_OWN_CAR": "Own car (Y/N)",
        "FLAG_OWN_REALTY": "Own realty (Y/N)",
        "NAME_INCOME_TYPE": "Income type",
        "NAME_EDUCATION_TYPE": "Education type",
        "NAME_FAMILY_STATUS": "Family status",
        "NAME_HOUSING_TYPE": "Housing type",
        "OCCUPATION_TYPE": "Occupation type",
    }

    # dropdown categories derived from original data
    categories = {}
    for c in meta["categorical_features"]:
        categories[c] = sorted([str(v) for v in X[c].fillna("Unknown").unique()])

    int_fields = ["CNT_CHILDREN", "CODE_GENDER", "FLAG_OWN_CAR", "FLAG_OWN_REALTY", "CNT_FAM_MEMBERS"]
    float_fields = ["AMT_INCOME_TOTAL", "AGE_YEARS", "EMPLOYED_YEARS"]

    required_fields = form_order

    metadata = {
        "required_fields": required_fields,
        "form_order": form_order,
        "labels": labels,
        "categoricals": meta["categorical_features"],
        "categories": categories,
        "int_fields": int_fields,
        "float_fields": float_fields,
    }

    with open(METADATA_PATH, "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2)

    return metadata


def main():
    download_and_extract_datasets()
    df = load_and_merge()
    df = engineer_features(df)[0]

    # Create AGE_YEARS / EMPLOYED_YEARS already
    # Ensure expected columns exist
    if "AGE_YEARS" not in df or "EMPLOYED_YEARS" not in df:
        raise RuntimeError("Feature engineering failed")

    # Drop original day-based columns and keep only derived columns
    df = df.drop(columns=["DAYS_BIRTH", "DAYS_EMPLOYED"], errors="ignore")

    fit_transform_save(df)
    print("Preprocessing complete.")


if __name__ == "__main__":
    main()

