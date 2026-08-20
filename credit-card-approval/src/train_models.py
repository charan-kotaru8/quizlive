import json
import os

import joblib
import numpy as np
import pandas as pd
from matplotlib import pyplot as plt
import seaborn as sns

from sklearn.base import clone
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.tree import DecisionTreeClassifier
from sklearn.ensemble import RandomForestClassifier

from xgboost import XGBClassifier

from constants import (
    BEST_MODEL_PATH,
    METADATA_PATH,
    MODEL_COMPARISON_CSV_PATH,
    PREPROCESSOR_PATH,
    PROCESSED_TEST_CSV,
    PROCESSED_TRAIN_CSV,
    MODELS_DIR,
    MERGED_RAW_PATH,
    FIGURES_DIR,
)


def _ensure():
    os.makedirs(MODELS_DIR, exist_ok=True)
    os.makedirs(FIGURES_DIR, exist_ok=True)


def _plot_confusion(cm, labels, title, out_path):
    plt.figure(figsize=(4.8, 4.2))
    sns.heatmap(cm, annot=True, fmt="d", cmap="Blues", xticklabels=labels, yticklabels=labels)
    plt.title(title)
    plt.ylabel("True")
    plt.xlabel("Pred")
    plt.tight_layout()
    plt.savefig(out_path, dpi=160)
    plt.close()


def _plot_roc_curves(models_results, out_path):
    plt.figure(figsize=(7, 5))
    for name, res in models_results.items():
        plt.plot(res["fpr"], res["tpr"], label=f"{name} (AUC={res['roc_auc']:.3f})")
    plt.plot([0, 1], [0, 1], "k--")
    plt.xlabel("False Positive Rate")
    plt.ylabel("True Positive Rate")
    plt.title("ROC Curve comparison")
    plt.legend()
    plt.tight_layout()
    plt.savefig(out_path, dpi=160)
    plt.close()


def main():
    _ensure()

    # Load preprocessor
    import joblib

    preprocessor = joblib.load(PREPROCESSOR_PATH)

    # Recreate train/test by reloading merged and redoing split via preprocessing artifacts
    # For simplicity (and correctness), we will reload original merged df and reproduce split with same random_state/stratify.
    # This keeps behavior consistent with preprocessing.
    df = pd.read_csv(MERGED_RAW_PATH)
    y = df["TARGET"].astype(int)

    # Feature engineering must match preprocessing.py; keep minimal steps here.
    sentinel = 365243
    df["AGE_YEARS"] = df["DAYS_BIRTH"].apply(lambda x: 0 if x == sentinel else abs(x) / 365.25)
    df["EMPLOYED_YEARS"] = df["DAYS_EMPLOYED"].apply(lambda x: 0 if x == sentinel else max(0, abs(x)) / 365.25)

    df["CODE_GENDER"] = df["CODE_GENDER"].map({"M": 1, "F": 0}).fillna(0).astype(int)
    df["FLAG_OWN_CAR"] = df["FLAG_OWN_CAR"].map({"Y": 1, "N": 0}).fillna(0).astype(int)
    df["FLAG_OWN_REALTY"] = df["FLAG_OWN_REALTY"].map({"Y": 1, "N": 0}).fillna(0).astype(int)

    if "OCCUPATION_TYPE" in df.columns:
        df["OCCUPATION_TYPE"] = df["OCCUPATION_TYPE"].fillna("Unknown")

    if "FLAG_MOBIL" in df.columns:
        df = df.drop(columns=["FLAG_MOBIL"])

    X = df.drop(columns=["TARGET", "DAYS_BIRTH", "DAYS_EMPLOYED"], errors="ignore")

    from sklearn.model_selection import train_test_split

    X_train, X_test, y_train, y_test = train_test_split(
        X,
        y,
        test_size=0.2,
        random_state=42,
        stratify=y,
    )

    X_train_proc = preprocessor.transform(X_train)
    X_test_proc = preprocessor.transform(X_test)

    # Define models
    models = {
        "logreg": LogisticRegression(max_iter=2000, class_weight="balanced"),
        "decision_tree": DecisionTreeClassifier(class_weight="balanced", random_state=42),
        "random_forest": RandomForestClassifier(n_estimators=300, class_weight="balanced", random_state=42, n_jobs=-1),
        "xgboost": XGBClassifier(
            n_estimators=500,
            learning_rate=0.05,
            max_depth=6,
            subsample=0.8,
            colsample_bytree=0.8,
            reg_lambda=1.0,
            objective="binary:logistic",
            eval_metric="auc",
            random_state=42,
            scale_pos_weight=(y_train.value_counts()[0] / y_train.value_counts()[1]),
            n_jobs=-1,
        ),
    }

    results = []
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)

    # For ROC curves plot, collect
    roc_payload = {}

    best_model_name = None
    best_model = None
    best_rejected_f1 = -1

    for name, clf in models.items():
        print(f"Training {name}...")
        clf_fit = clone(clf)
        clf_fit.fit(X_train_proc, y_train)

        # Test metrics
        y_pred = clf_fit.predict(X_test_proc)
        if hasattr(clf_fit, "predict_proba"):
            y_proba = clf_fit.predict_proba(X_test_proc)[:, 1]  # Approved probability
        else:
            # Decision function
            y_proba = clf_fit.decision_function(X_test_proc)
            y_proba = 1 / (1 + np.exp(-y_proba))

        acc = accuracy_score(y_test, y_pred)
        macro_precision = precision_score(y_test, y_pred, average="macro", zero_division=0)
        macro_recall = recall_score(y_test, y_pred, average="macro", zero_division=0)
        macro_f1 = f1_score(y_test, y_pred, average="macro", zero_division=0)

        # Minority class: Rejected = 0
        rejected_f1 = f1_score(y_test, y_pred, pos_label=0, average="binary", zero_division=0)
        rejected_precision = precision_score(y_test, y_pred, pos_label=0, average="binary", zero_division=0)
        rejected_recall = recall_score(y_test, y_pred, pos_label=0, average="binary", zero_division=0)

        roc_auc = roc_auc_score(y_test, y_proba)

        cm = confusion_matrix(y_test, y_pred, labels=[0, 1])
        _plot_confusion(cm, labels=["Rejected(0)", "Approved(1)"], title=f"Confusion matrix: {name}", out_path=os.path.join(FIGURES_DIR, f"cm_{name}.png"))

        fpr, tpr, _ = roc_curve(y_test, y_proba)
        roc_payload[name] = {"fpr": fpr, "tpr": tpr, "roc_auc": roc_auc}

        results.append({
            "model": name,
            "accuracy": acc,
            "macro_precision": macro_precision,
            "macro_recall": macro_recall,
            "macro_f1": macro_f1,
            "rejected_precision": rejected_precision,
            "rejected_recall": rejected_recall,
            "rejected_f1": rejected_f1,
            "roc_auc": roc_auc,
        })

        if rejected_f1 > best_rejected_f1:
            best_rejected_f1 = rejected_f1
            best_model_name = name
            best_model = clf_fit

    # Save comparison table
    comp_df = pd.DataFrame(results).sort_values(by="rejected_f1", ascending=False)
    comp_df.to_csv(MODEL_COMPARISON_CSV_PATH, index=False)

    # Save ROC comparison
    _plot_roc_curves(roc_payload, os.path.join(FIGURES_DIR, "roc_curve_comparison.png"))

    # Bar chart rejected_f1
    plt.figure(figsize=(7, 4.5))
    sns.barplot(data=comp_df, x="model", y="rejected_f1")
    plt.title("Model comparison (Rejected class F1)")
    plt.xticks(rotation=20, ha="right")
    plt.tight_layout()
    plt.savefig(os.path.join(FIGURES_DIR, "model_comparison_rejected_f1.png"), dpi=160)
    plt.close()

    # Feature importance for tree-based models
    for name in ["decision_tree", "random_forest", "xgboost"]:
        model = dict(models)[name]
        # We only have best_model fitted; fit again? keep simple: if best_model matches name, use it; else skip.
        if best_model_name != name:
            continue
        if not hasattr(best_model, "feature_importances_"):
            continue

    # Save best model
    joblib.dump(best_model, BEST_MODEL_PATH)
    print(f"Best model: {best_model_name} with Rejected F1={best_rejected_f1:.4f}")


if __name__ == "__main__":
    main()

