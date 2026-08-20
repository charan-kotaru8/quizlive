import json
import os
from dataclasses import dataclass
from typing import Any, Dict, List

import joblib
import numpy as np
import pandas as pd
import requests
from flask import Flask, redirect, render_template, request, url_for


APP_DIR = os.path.dirname(os.path.abspath(__file__))
MODELS_DIR = os.path.join(APP_DIR, "models")

PREPROCESSOR_PATH = os.path.join(MODELS_DIR, "preprocessor.pkl")
BEST_MODEL_PATH = os.path.join(MODELS_DIR, "best_model.pkl")
METADATA_PATH = os.path.join(MODELS_DIR, "metadata.json")

WATSON_SCORING_URL = os.environ.get("WATSON_SCORING_URL", "").strip()
WATSON_API_KEY = os.environ.get("WATSON_API_KEY", "").strip()


def _load_metadata() -> Dict[str, Any]:
    with open(METADATA_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def _load_local_artifacts():
    preprocessor = joblib.load(PREPROCESSOR_PATH)
    model = joblib.load(BEST_MODEL_PATH)
    return preprocessor, model


def _predict_local(record: Dict[str, Any], preprocessor, model):
    df = pd.DataFrame([record])
    X = preprocessor.transform(df)

    if hasattr(model, "predict_proba"):
        proba = model.predict_proba(X)
        # class 1 = Approved, class 0 = Rejected
        prob_approved = float(proba[0][list(model.classes_).index(1)]) if 1 in model.classes_ else float(proba[0][1])
        prob_rejected = float(proba[0][list(model.classes_).index(0)]) if 0 in model.classes_ else 1.0 - prob_approved
    else:
        # fallback: use decision_function + sigmoid
        score = float(model.decision_function(X)[0])
        prob_approved = 1.0 / (1.0 + np.exp(-score))
        prob_rejected = 1.0 - prob_approved

    pred = int(model.predict(X)[0])
    label = "Approved" if pred == 1 else "Rejected"

    return {
        "prediction": pred,
        "label": label,
        "prob_approved": prob_approved,
        "prob_rejected": prob_rejected,
    }


def _predict_watson(record: Dict[str, Any]) -> Dict[str, Any]:
    if not WATSON_SCORING_URL:
        raise RuntimeError("WATSON_SCORING_URL not configured")

    headers = {"Content-Type": "application/json"}
    if WATSON_API_KEY:
        headers["Authorization"] = f"Bearer {WATSON_API_KEY}"

    # expected by scoring script: {"fields": {...}} or direct record.
    payload = {"record": record}
    resp = requests.post(WATSON_SCORING_URL, headers=headers, json=payload, timeout=60)
    resp.raise_for_status()
    data = resp.json()
    return data


@dataclass
class AppState:
    metadata: Dict[str, Any]
    preprocessor: Any
    model: Any


def create_app() -> Flask:
    app = Flask(__name__)

    # Load artifacts
    metadata = _load_metadata()
    preprocessor, model = _load_local_artifacts()
    state = AppState(metadata=metadata, preprocessor=preprocessor, model=model)

    @app.get("/")
    def home():
        return render_template("home.html")

    @app.get("/predict")
    def predict_form():
        return render_template("predict.html", metadata=state.metadata)

    @app.post("/predict")
    def predict():
        form = request.form.to_dict()
        required = state.metadata["required_fields"]

        missing: List[str] = [k for k in required if k not in form or form[k] == ""]
        if missing:
            return render_template(
                "predict.html",
                metadata=state.metadata,
                error=f"Missing fields: {', '.join(missing)}",
                form=form,
            )

        # Convert types
        record: Dict[str, Any] = {}
        for k in required:
            v = form[k]
            if k in state.metadata["int_fields"]:
                record[k] = int(v)
            elif k in state.metadata["float_fields"]:
                record[k] = float(v)
            else:
                record[k] = v

        try:
            if WATSON_SCORING_URL:
                result = _predict_watson(record)
            else:
                result = _predict_local(record, state.preprocessor, state.model)
        except Exception as e:
            return render_template(
                "predict.html",
                metadata=state.metadata,
                error=f"Prediction failed: {type(e).__name__}: {e}",
                form=form,
            )

        # history (file-based)
        history_path = os.path.join(MODELS_DIR, "prediction_history.json")
        try:
            if os.path.exists(history_path):
                with open(history_path, "r", encoding="utf-8") as f:
                    history = json.load(f)
            else:
                history = []
        except Exception:
            history = []

        entry = {"record": record, "result": result}
        history.insert(0, entry)
        history = history[:50]
        with open(history_path, "w", encoding="utf-8") as f:
            json.dump(history, f, indent=2)

        return render_template("result.html", result=result)

    @app.get("/history")
    def history():
        history_path = os.path.join(MODELS_DIR, "prediction_history.json")
        history = []
        if os.path.exists(history_path):
            with open(history_path, "r", encoding="utf-8") as f:
                history = json.load(f)
        return render_template("history.html", history=history)

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=True)

