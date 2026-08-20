# Credit Card Approval Prediction System (Flask + ML)

End-to-end web application that predicts **Approved (1)** vs **Rejected (0)** for credit card applicants.

## Tech
- Python 3.10+
- Flask (web)
- scikit-learn + XGBoost (ML)
- joblib (model artifacts)
- Designed for IBM Watson Machine Learning deployment

## Project layout
- `data/`: raw + processed CSV artifacts
- `models/`: `preprocessor.pkl`, `best_model.pkl`, `metadata.json`, evaluation tables
- `notebooks/figures/`: EDA and evaluation plots (PNG)
- `src/`: `eda.py`, `preprocessing.py`, `train_models.py`
- `templates/` + `static/`: Flask UI

## Setup
```bash
cd credit-card-approval
python -m venv .venv
# Windows
.venv\Scripts\activate
pip install -r requirements.txt
```

## Train (one-time)
```bash
python src/preprocessing.py
python src/train_models.py
```

Artifacts will be saved to `data/` and `models/`.

## Run Flask app
```bash
python app.py
```
Open the printed URL (typically http://127.0.0.1:5000/).

## IBM Watson Machine Learning deployment
1. Ensure you have trained artifacts:
   - `models/preprocessor.pkl`
   - `models/best_model.pkl`
   - `models/metadata.json`
2. Package for deployment:
   - Upload the artifacts to **IBM Cloud Object Storage (COS)**.
3. Create a Watson Machine Learning deployment
   - Use Watson ML with a custom scoring script that loads `preprocessor.pkl` and `best_model.pkl`.
   - Route web requests to the scoring endpoint.
4. Wiring from this Flask app
   - The app includes a `WATSON_SCORING_URL` env var for production scoring.
   - If `WATSON_SCORING_URL` is set, it will call the endpoint; otherwise it uses the local model.

### Scoring contract
This app sends a JSON payload containing a single applicant record as model inputs.
Your Watson scoring should:
- load `preprocessor.pkl` + `best_model.pkl`
- transform the record and return probability + label.

## Notes on evaluation
Due to class imbalance (Approved dominates), model selection prioritizes:
- **F1 / recall for the Rejected (minority) class**
- **ROC-AUC**
Not raw accuracy.

