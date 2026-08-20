# Credit Card Approval ML Web App - TODO

## Step 1: Create project skeleton
- [x] Create `credit-card-approval/` directory structure
- [x] Add Flask app entrypoint (`app.py`)
- [x] Add templates and static assets
- [x] Add project-local `requirements.txt`


## Step 2: Dataset + preprocessing pipeline
- [x] Implement dataset download/merge
- [x] Engineer binary TARGET
- [x] Save trained preprocessor (`preprocessor.pkl`) + `metadata.json`
- [ ] Save processed CSV artifacts



## Step 3: EDA
- [ ] Implement EDA script generating PNGs into `notebooks/figures/`

## Step 4: Model training + evaluation
- [ ] Train 4 models with imbalance handling
- [ ] Evaluate using minority-class F1 + ROC-AUC
- [ ] Save best model (`best_model.pkl`)
- [ ] Save comparison table + plots

## Step 5: Flask prediction (local fallback)
- [ ] Build form using `metadata.json`
- [ ] Add prediction result page
- [ ] Add prediction history view

## Step 6: IBM Watson ML deployment docs
- [ ] Add packaging guidance + Watson deployment instructions in README

## Step 7: Final verification
- [ ] Run training pipeline once
- [ ] Run Flask app (`python app.py`) and validate prediction flow
- [ ] Ensure repository remains intact (Django unaffected)

