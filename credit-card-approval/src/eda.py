import os

import matplotlib.pyplot as plt
import seaborn as sns
import pandas as pd

from constants import MERGED_RAW_PATH, FIGURES_DIR


def ensure_fig_dirs():
    os.makedirs(FIGURES_DIR, exist_ok=True)


def save_plot(path):
    plt.tight_layout()
    plt.savefig(path, dpi=160)
    plt.close()


def main():
    ensure_fig_dirs()

    df = pd.read_csv(MERGED_RAW_PATH)
    df["TARGET"] = df["TARGET"].astype(int)

    # Derived features for EDA
    sentinel = 365243
    df["AGE_YEARS"] = df["DAYS_BIRTH"].apply(lambda x: 0 if x == sentinel else abs(x) / 365.25)
    df["EMPLOYED_YEARS"] = df["DAYS_EMPLOYED"].apply(lambda x: 0 if x == sentinel else max(0, abs(x)) / 365.25)

    # Basic target balance
    plt.figure(figsize=(6, 4))
    sns.countplot(data=df, x="TARGET")
    plt.title("Target balance (0=Rejected, 1=Approved)")
    save_plot(os.path.join(FIGURES_DIR, "target_balance.png"))

    # Categorical counts split
    categorical_cols = [
        "CODE_GENDER",
        "FLAG_OWN_CAR",
        "FLAG_OWN_REALTY",
        "NAME_INCOME_TYPE",
        "NAME_EDUCATION_TYPE",
        "NAME_FAMILY_STATUS",
        "NAME_HOUSING_TYPE",
        "OCCUPATION_TYPE",
    ]

    for col in categorical_cols:
        if col not in df.columns:
            continue
        plt.figure(figsize=(10, 4))
        sns.countplot(data=df, x=col, hue="TARGET")
        plt.xticks(rotation=35, ha="right")
        plt.title(f"{col} distribution by TARGET")
        save_plot(os.path.join(FIGURES_DIR, f"cat_{col}_by_target.png".replace("/", "_")))

    # Numeric distributions
    numeric_cols = ["AMT_INCOME_TOTAL", "AGE_YEARS", "EMPLOYED_YEARS", "CNT_CHILDREN", "CNT_FAM_MEMBERS"]
    for col in numeric_cols:
        if col not in df.columns:
            continue
        plt.figure(figsize=(7, 4))
        sns.histplot(data=df, x=col, hue="TARGET", element="step", stat="density", common_norm=False)
        plt.title(f"{col} distribution by TARGET")
        save_plot(os.path.join(FIGURES_DIR, f"num_{col}_by_target.png".replace("/", "_")))

    # Correlation heatmap of numeric features
    corr_cols = ["CNT_CHILDREN", "AMT_INCOME_TOTAL", "AGE_YEARS", "EMPLOYED_YEARS", "CNT_FAM_MEMBERS", "TARGET"]
    corr = df[corr_cols].corr(numeric_only=True)
    plt.figure(figsize=(8, 6))
    sns.heatmap(corr, annot=True, cmap="coolwarm", fmt=".2f")
    save_plot(os.path.join(FIGURES_DIR, "correlation_heatmap.png"))

    print("EDA complete. Plots saved.")


if __name__ == "__main__":
    main()

