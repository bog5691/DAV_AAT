# EV Charging Demand Prediction (DAV AAT)

Samith M S (1BM24AI143), Sathwik Niranjan (1BM24AI147)

## Files
| File | What it is |
|---|---|
| `DAV_AAT_EV_Charging_Report.docx` / `.pdf` | Final project report (filled template) |
| `EV_Charging_Demand_Prediction.ipynb` | Full notebook: EDA, cleaning, features, models, evaluation, SHAP |
| `dashboard.html` | Interactive Plotly dashboard (open in a browser) |
| `data/ChargingRecords.csv` | Dataset: Baek, Lee & Kim (2024), Scientific Data; https://doi.org/10.6084/m9.figshare.22495141 (CC BY 4.0) |
| `figures/` | All charts used in the report |
| `outputs/` | Processed data and results used by the dashboard |
| `build_notebook.py`, `dashboard.py`, `build_report.py` | Scripts that generate the notebook, dashboard and report |

## Re-run
```
pip install pandas numpy matplotlib seaborn scikit-learn xgboost shap plotly jupyter python-docx
jupyter nbconvert --to notebook --execute --inplace EV_Charging_Demand_Prediction.ipynb
python dashboard.py
```
