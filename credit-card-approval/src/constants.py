import os

APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(APP_DIR, "data")
RAW_DIR = os.path.join(DATA_DIR, "raw")
PROCESSED_DIR = os.path.join(DATA_DIR, "processed")
MODELS_DIR = os.path.join(APP_DIR, "models")
FIGURES_DIR = os.path.join(APP_DIR, "notebooks", "figures")

DATASET_ZIP_URL = "https://raw.githubusercontent.com/bmariasirine/Credit_Card_Approval_Prediction/main/datasets.zip"

APPLICATION_RECORD_CSV = "application_record.csv"
CREDIT_RECORD_CSV = "credit_record.csv"

APPLICATION_RECORD_RAW_PATH = os.path.join(RAW_DIR, APPLICATION_RECORD_CSV)
CREDIT_RECORD_RAW_PATH = os.path.join(RAW_DIR, CREDIT_RECORD_CSV)

MERGED_RAW_PATH = os.path.join(PROCESSED_DIR, "merged_application_credit.csv")
PROCESSED_TRAIN_CSV = os.path.join(PROCESSED_DIR, "train_processed.csv")
PROCESSED_TEST_CSV = os.path.join(PROCESSED_DIR, "test_processed.csv")

PREPROCESSOR_PATH = os.path.join(MODELS_DIR, "preprocessor.pkl")
BEST_MODEL_PATH = os.path.join(MODELS_DIR, "best_model.pkl")
METADATA_PATH = os.path.join(MODELS_DIR, "metadata.json")
MODEL_COMPARISON_CSV_PATH = os.path.join(MODELS_DIR, "model_comparison.csv")

