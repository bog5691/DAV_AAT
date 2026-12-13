"""Builds EV_Charging_Demand_Prediction.ipynb from the cell list below.
Run:  python build_notebook.py   then execute the notebook with nbconvert."""
import nbformat as nbf

cells = []
md = lambda s: cells.append(nbf.v4.new_markdown_cell(s.strip()))
code = lambda s: cells.append(nbf.v4.new_code_cell(s.strip()))

md("""
# Electric Vehicle Charging Demand Prediction Using Machine Learning
**Course:** Data Analytics and Visualization (24AM5PCDAV) - AAT Lab
**Team:** Samith M S (1BM24AI143), Sathwik Niranjan (1BM24AI147)

**Goal:** understand EV charging behaviour, find peak-demand periods, and forecast the
**total charging energy demand (kWh) for the next hour** across the charging network.

**Dataset:** Baek, Lee & Kim (2024), *"A dataset for multi-faceted analysis of electric vehicle
charging transactions"*, Scientific Data 11, 262. Real charging sessions from a South Korean
charge-point operator, 30 Sep 2021 - 30 Sep 2022. Licence CC BY 4.0.
Download: https://doi.org/10.6084/m9.figshare.22495141 (file `ChargingRecords.csv`).
""")

md("## 1. Setup and data loading")
code("""
import os, warnings
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns

from sklearn.linear_model import LinearRegression
from sklearn.tree import DecisionTreeRegressor
from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from xgboost import XGBRegressor

warnings.filterwarnings('ignore')
sns.set_theme(style='whitegrid', palette='deep')
plt.rcParams['figure.dpi'] = 110
os.makedirs('figures', exist_ok=True)
RANDOM_STATE = 42

def save(name):
    \"\"\"Save the current figure into figures/ (used in the report) and show it.\"\"\"
    plt.tight_layout()
    plt.savefig(f'figures/{name}.png', dpi=150, bbox_inches='tight')
    plt.show()

df_raw = pd.read_csv('data/ChargingRecords.csv')
df_raw.head()
""")

md("""
### Column meanings (from the dataset paper)
| Column | Meaning |
|---|---|
| UserID | EV user ID (0 = non-member / other company's member) |
| ChargerID | Charger (station) ID - 2,119 chargers |
| ChargerCompany | 1 = operator's own charger, 0 = other company's charger |
| Location | Type of place where the charger is installed (14 types) |
| ChargerType | 1 = fast charger, 0 = slow charger |
| StartDatetime / EndDatetime | Plug-in and plug-out time |
| Duration | Connection duration in minutes |
| Demand | Energy delivered in kWh (**our base target**) |

**Limitation:** the dataset has **no weather, price, battery or GPS information**, so weather vs demand
cannot be analysed. We do not invent such data.
""")

md("## 2. Data inspection")
code("""
print('Shape:', df_raw.shape)
print()
df_raw.info()
""")
code("df_raw.describe().T.round(2)")
code("""
# Missing values and duplicates
print('Missing values per column:')
print(df_raw.isna().sum())
print('\\nExact duplicate rows:', df_raw.duplicated().sum())
print('Unique users   :', df_raw.UserID.nunique())
print('Unique chargers:', df_raw.ChargerID.nunique())
""")
code("""
# Validity checks on duration (minutes) and demand (kWh)
print('Sessions with Duration <= 0 :', (df_raw.Duration <= 0).sum())
print('Sessions with Duration < 0  :', (df_raw.Duration < 0).sum())
print('Sessions with Demand <= 0   :', (df_raw.Demand <= 0).sum())
""")

md("""
## 3. Data cleaning
Decisions:
1. **Timestamps** -> converted to `datetime` with `pd.to_datetime`.
2. **Duplicates** -> exact duplicate rows are the same session logged twice, so they are dropped.
3. **Invalid sessions** -> a session cannot end before (or at the same minute as) it starts, so rows with
   `Duration <= 0` are timestamp errors and are removed.
4. **Missing values** -> none exist, so no imputation is needed.
""")
code("""
df = df_raw.copy()
df['StartDatetime'] = pd.to_datetime(df['StartDatetime'])
df['EndDatetime'] = pd.to_datetime(df['EndDatetime'])

n0 = len(df)
df = df.drop_duplicates()
n1 = len(df)
df = df[df['Duration'] > 0]
n2 = len(df)
print(f'Original rows          : {n0}')
print(f'After dropping duplicates: {n1}  (removed {n0-n1})')
print(f'After removing Duration<=0: {n2}  (removed {n1-n2})')

# Readable labels for coded columns
df['ChargerTypeName'] = df['ChargerType'].map({0: 'Slow', 1: 'Fast'})
df['CompanyName'] = df['ChargerCompany'].map({0: 'Other company', 1: 'Own company'})
""")

md("""
### Outlier detection (IQR method)
We flag values outside `[Q1 - 1.5*IQR, Q3 + 1.5*IQR]`. We also compute the average charging power
(kWh / hours) to spot physically impossible sessions.
""")
code("""
def iqr_bounds(s):
    q1, q3 = s.quantile([0.25, 0.75])
    iqr = q3 - q1
    return q1 - 1.5 * iqr, q3 + 1.5 * iqr

for col in ['Demand', 'Duration']:
    lo, hi = iqr_bounds(df[col])
    n_out = ((df[col] < lo) | (df[col] > hi)).sum()
    print(f'{col:8s}: bounds = ({lo:.1f}, {hi:.1f}), outliers = {n_out} ({100*n_out/len(df):.1f}%), max = {df[col].max()}')

df['AvgPower_kW'] = df['Demand'] / (df['Duration'] / 60)
print()
print(df.groupby('ChargerTypeName')['AvgPower_kW'].describe(percentiles=[.5, .99]).round(1))

fig, axes = plt.subplots(1, 2, figsize=(11, 3.5))
sns.boxplot(x=df['Demand'], ax=axes[0], color='tab:blue'); axes[0].set_title('Demand (kWh) - boxplot')
sns.boxplot(x=df['Duration'], ax=axes[1], color='tab:orange'); axes[1].set_title('Duration (min) - boxplot')
save('01_outlier_boxplots')
""")
md("""
**Insight:** about 5% of sessions are IQR outliers for Demand (> 46.5 kWh) and Duration (> 446 min). These are
long overnight or full-battery sessions, which are real behaviour, so they are kept. Slow chargers run at a median of
about 6.5 kW and fast chargers at about 33 kW. A few sessions show impossible power values (up to 1,658 kW), which
means their durations were logged wrongly.
""")
code("""
# Treatment: high Demand / Duration values are physically plausible (a full battery is ~60-100 kWh,
# and cars often stay plugged in overnight), so they are KEPT.
# Only sessions with an impossible average power are removed.
# Limit: 200 kW is above what the fast chargers of that period deliver; anything higher means the
# duration was logged wrongly (e.g. a 1-minute session that delivered 40 kWh).
MAX_KW = 200
bad_power = df['AvgPower_kW'] > MAX_KW
print('Sessions with average power >', MAX_KW, 'kW:', bad_power.sum())
df = df[~bad_power].reset_index(drop=True)
print('Final clean dataset shape:', df.shape)
""")

md("## 4. Exploratory Data Analysis (EDA)\n### 4.1 Distributions of numerical features")
code("""
fig, axes = plt.subplots(1, 2, figsize=(12, 4))
sns.histplot(df['Demand'], bins=60, kde=True, ax=axes[0], color='tab:blue')
axes[0].set_title('Energy per session (kWh)')
sns.histplot(df['Duration'] / 60, bins=60, kde=True, ax=axes[1], color='tab:orange')
axes[1].set_title('Connection duration (hours)')
save('02_distributions')
print('Skewness  Demand: %.2f   Duration: %.2f' % (df.Demand.skew(), df.Duration.skew()))
""")
md("""
**Insight:** both distributions are right-skewed (skewness 1.2 and 1.9). Most sessions deliver 7-23 kWh (a partial
top-up) and last under 3.5 hours. A long tail of overnight sessions exists.
""")

md("### 4.2 Categorical features")
code("""
fig, axes = plt.subplots(1, 3, figsize=(16, 4.8), gridspec_kw={'width_ratios': [3, 1, 1]})
order = df['Location'].value_counts().index
sns.countplot(y='Location', data=df, order=order, ax=axes[0], color='tab:blue')
axes[0].set_title('Sessions by location type')
sns.countplot(x='ChargerTypeName', data=df, ax=axes[1], palette=['tab:green', 'tab:red'])
axes[1].set_title('Sessions by charger type')
sns.countplot(x='CompanyName', data=df, ax=axes[2], palette=['tab:purple', 'tab:gray'])
axes[2].set_title('Sessions by charger owner'); axes[2].tick_params(axis='x', rotation=15)
save('03_categorical')
print(df['Location'].value_counts(normalize=True).mul(100).round(1).head(6))
""")
md("""
**Insight:** public areas and apartments each account for about 19% of sessions. Slow chargers dominate (about 80% of
sessions), and 63% of sessions happen on the operator's own chargers.
""")
code("""
# Energy per session by charger type and location
fig, axes = plt.subplots(1, 2, figsize=(14, 4.8), gridspec_kw={'width_ratios': [1, 3]})
sns.boxplot(x='ChargerTypeName', y='Demand', data=df, ax=axes[0], palette=['tab:green', 'tab:red'], showfliers=False)
axes[0].set_title('Energy per session by charger type')
med_order = df.groupby('Location')['Demand'].median().sort_values(ascending=False).index
sns.boxplot(y='Location', x='Demand', data=df, order=med_order, ax=axes[1], color='tab:blue', showfliers=False)
axes[1].set_title('Energy per session by location (outliers hidden)')
save('04_demand_by_type_location')
print(df.groupby('ChargerTypeName')[['Demand', 'Duration']].median())
""")
md("""
**Insight:** fast-charger sessions deliver more energy (median 17.3 vs 13.2 kWh) in a quarter of the time (37 vs
151 min). Bus garages, accommodation and camping sites have the largest sessions (median 24-30 kWh), because vehicles
stay parked for long periods. Markets, hotels and sightseeing spots have the smallest sessions (about 12 kWh).
""")

md("### 4.3 Correlation analysis")
code("""
df['StartHour'] = df['StartDatetime'].dt.hour
df['StartWeekday'] = df['StartDatetime'].dt.dayofweek
corr_cols = ['Demand', 'Duration', 'AvgPower_kW', 'ChargerType', 'ChargerCompany', 'StartHour', 'StartWeekday']
plt.figure(figsize=(7.5, 6))
sns.heatmap(df[corr_cols].corr(), annot=True, fmt='.2f', cmap='coolwarm', center=0, square=True)
plt.title('Correlation matrix (session level)')
save('05_correlation')
""")
md("""
**Insight:** Demand is strongly correlated with Duration, since longer connections deliver more energy. That is why
Duration must **not** be used to predict demand: it is only known after the session ends (data leakage).
ChargerType correlates with average power, as expected. The time-of-day correlations are weak because the hour
relationship is non-linear (two peaks), which motivates tree-based models.
""")

md("### 4.4 Demand by hour, weekday, week and month")
code("""
df['Date'] = df['StartDatetime'].dt.date
n_days = df['Date'].nunique()
days = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']

fig, axes = plt.subplots(1, 2, figsize=(14, 4))
hourly = df.groupby('StartHour')['Demand'].sum() / n_days
axes[0].bar(hourly.index, hourly.values, color='tab:blue')
axes[0].set(title='Average energy demand by start hour', xlabel='Hour of day', ylabel='kWh per day')
wd = df.groupby('StartWeekday')['Demand'].sum() / (n_days / 7)
axes[1].bar(days, wd.values, color='tab:orange')
axes[1].set(title='Average daily energy demand by weekday', ylabel='kWh per day')
save('06_hour_weekday')
print('Top 5 hours by demand:', hourly.sort_values(ascending=False).head(5).round(0).to_dict())
""")
md("""
**Insight:** demand has two daily peaks: a morning peak at 08:00 (about 198 kWh/day), when people arrive at work, and
a larger evening peak at 17:00-21:00 that tops out at 18:00 (about 325 kWh/day), when people return home. 02:00-04:00
is almost empty. Weekdays (about 3,574 kWh/day) are about 12% busier than weekends (about 3,178 kWh/day), and
Thursday is the busiest day.
""")
code("""
daily = df.groupby(df['StartDatetime'].dt.floor('D'))['Demand'].sum()
weekly = df.set_index('StartDatetime')['Demand'].resample('W').sum()
monthly = df.set_index('StartDatetime')['Demand'].resample('MS').sum()

fig, axes = plt.subplots(2, 1, figsize=(13, 7))
axes[0].plot(daily.index, daily.values, alpha=0.4, label='Daily total')
axes[0].plot(daily.index, daily.rolling(7).mean(), color='red', label='7-day rolling mean')
axes[0].set(title='Daily energy demand trend', ylabel='kWh'); axes[0].legend()
axes[1].bar(monthly.index.strftime('%b %y'), monthly.values / 1000, color='tab:green')
axes[1].set(title='Monthly energy demand (Sep 2021 is a single day)', ylabel='MWh')
save('07_daily_monthly_trend')
print((monthly / 1000).round(1))
""")
md("""
**Insight:** monthly energy grew from 64.6 MWh (Oct 2021) to 143.0 MWh (Aug 2022), more than doubling as more users
joined the network. The September 2022 dip is only partly a real drop. This upward trend matters for modelling:
the test period (Jul-Sep 2022) has higher demand than most of the training data.
""")

md("### 4.5 Hour x weekday heatmap and peak vs off-peak")
code("""
pivot = df.pivot_table(index='StartWeekday', columns='StartHour', values='Demand', aggfunc='sum') / (n_days / 7)
pivot.index = days
plt.figure(figsize=(14, 4))
sns.heatmap(pivot, cmap='YlOrRd', cbar_kws={'label': 'avg kWh'})
plt.title('Average energy demand: weekday x start hour')
plt.xlabel('Hour of day'); plt.ylabel('')
save('08_heatmap_hour_weekday')
""")
code("""
# Peak hours = hours whose average demand is in the top 25% of the 24 hourly values
peak_threshold = hourly.quantile(0.75)
peak_hours_eda = sorted(hourly[hourly >= peak_threshold].index.tolist())
print('Peak hours (EDA, full data):', peak_hours_eda)
df['Period'] = np.where(df['StartHour'].isin(peak_hours_eda), 'Peak', 'Off-peak')
summary = df.groupby('Period').agg(sessions=('Demand', 'size'), total_kWh=('Demand', 'sum'), mean_kWh=('Demand', 'mean'))
summary['share_of_energy_%'] = (100 * summary.total_kWh / summary.total_kWh.sum()).round(1)
print(summary.round(1))

plt.figure(figsize=(5, 4))
plt.pie(summary['total_kWh'], labels=summary.index, autopct='%1.1f%%', colors=['tab:gray', 'tab:red'])
plt.title(f'Energy share: {len(peak_hours_eda)} peak hours vs rest')
save('09_peak_offpeak')
""")
md("""
**Insight:** the 6 peak hours (16:00-21:00) make up only 25% of the day, but they carry 48% of all energy. Sessions
in that window are also larger (19.1 vs 16.4 kWh), which makes it the most important window for grid planning.
""")

md("### 4.6 Station-level demand")
code("""
station = df.groupby('ChargerID').agg(total_kWh=('Demand', 'sum'), sessions=('Demand', 'size'),
                                      location=('Location', 'first'), type=('ChargerTypeName', 'first'))
top = station.sort_values('total_kWh', ascending=False)
share_top10 = 100 * top.total_kWh.head(int(len(top) * 0.10)).sum() / top.total_kWh.sum()
print(f'Top 10% of chargers deliver {share_top10:.1f}% of all energy')

fig, axes = plt.subplots(1, 2, figsize=(14, 4.5))
t15 = top.head(15)
axes[0].barh([f'{i} ({r.location}, {r.type})' for i, r in t15.iterrows()][::-1], t15.total_kWh[::-1] / 1000, color='tab:blue')
axes[0].set(title='Top 15 chargers by total energy', xlabel='MWh')
loc_energy = df.groupby('Location')['Demand'].sum().sort_values() / 1000
axes[1].barh(loc_energy.index, loc_energy.values, color='tab:green')
axes[1].set(title='Total energy by location type', xlabel='MWh')
save('10_station_demand')
""")
md("""
**Insight:** demand is highly concentrated: the top 10% of chargers deliver 66% of all energy. The busiest chargers
are slow chargers at apartments, resorts and camping sites (over 10 MWh each in a year). Investment should focus on
these high-use sites.
""")

md("""
## 5. Preprocessing and feature engineering for forecasting
**Prediction task:** forecast the *total energy demand (kWh) of sessions starting in the next hour* across
the network. Predicting a single session's kWh from its duration would leak information (duration is only
known after the car leaves), so we forecast aggregated hourly demand instead - this is what an operator
needs for planning.

Steps:
1. Aggregate sessions to an hourly series (empty hours = 0 kWh). Start from 1 Oct 2021 because 30 Sep 2021 is a partial day.
2. Calendar features: hour, weekday, month, day of month, weekend flag, season.
3. **Lag features** from charging history: demand 1 h, 2 h, 24 h and 168 h (1 week) earlier, and the
   mean of the previous 24 h. All lags use `shift()` so only *past* values are used (no leakage).
4. **Chronological split:** first 80% of hours for training, last 20% for testing (no shuffling).
5. **Peak-hour flag** computed from the *training period only*, then applied to the test set.
6. Scaling (StandardScaler) only for Linear Regression, fitted on training data inside a pipeline.
   Tree models do not need scaling. Categorical time features are already integers; for trees this is fine,
   season is one-hot encoded so Linear Regression does not treat it as ordered.
""")
code("""
hourly_ts = (df.set_index('StartDatetime')
               .resample('h')
               .agg({'Demand': 'sum', 'UserID': 'size'})
               .rename(columns={'Demand': 'demand_kwh', 'UserID': 'sessions'}))
hourly_ts = hourly_ts.loc['2021-10-01':].copy()
print('Hourly series shape:', hourly_ts.shape, '| hours with zero demand:', (hourly_ts.demand_kwh == 0).sum())
hourly_ts.head()
""")
code("""
def add_features(ts):
    out = ts.copy()
    idx = out.index
    out['hour'] = idx.hour
    out['weekday'] = idx.dayofweek
    out['month'] = idx.month
    out['day'] = idx.day
    out['is_weekend'] = (idx.dayofweek >= 5).astype(int)
    season_map = {12: 'Winter', 1: 'Winter', 2: 'Winter', 3: 'Spring', 4: 'Spring', 5: 'Spring',
                  6: 'Summer', 7: 'Summer', 8: 'Summer', 9: 'Autumn', 10: 'Autumn', 11: 'Autumn'}
    out['season'] = idx.month.map(season_map)
    # History features: only past values (shift) -> no leakage
    out['lag_1h'] = out['demand_kwh'].shift(1)
    out['lag_2h'] = out['demand_kwh'].shift(2)
    out['lag_24h'] = out['demand_kwh'].shift(24)
    out['lag_168h'] = out['demand_kwh'].shift(168)
    out['rolling_mean_24h'] = out['demand_kwh'].shift(1).rolling(24).mean()
    out['sessions_lag_1h'] = out['sessions'].shift(1)
    return out

data = add_features(hourly_ts).dropna()        # first week dropped (no 168h lag yet)
data = pd.get_dummies(data, columns=['season'], dtype=int)

# Chronological 80/20 split
split_idx = int(len(data) * 0.8)
train, test = data.iloc[:split_idx].copy(), data.iloc[split_idx:].copy()
print('Train:', train.index.min(), '->', train.index.max(), len(train), 'hours')
print('Test :', test.index.min(), '->', test.index.max(), len(test), 'hours')

# Peak-hour flag learned from TRAINING data only
train_hour_mean = train.groupby('hour')['demand_kwh'].mean()
peak_hours = sorted(train_hour_mean[train_hour_mean >= train_hour_mean.quantile(0.75)].index.tolist())
print('Peak hours (from training data):', peak_hours)
for part in (train, test):
    part['is_peak_hour'] = part['hour'].isin(peak_hours).astype(int)

# 'sessions' of the current hour is NOT a feature (it is not known in advance)
FEATURES = [c for c in train.columns if c not in ('demand_kwh', 'sessions')]
TARGET = 'demand_kwh'
X_train, y_train = train[FEATURES], train[TARGET]
X_test, y_test = test[FEATURES], test[TARGET]
print('Features:', FEATURES)
""")

md("""
## 6. Model training
Models: a **seasonal-naive baseline** (demand = same hour yesterday), Linear Regression, Decision Tree,
Random Forest, Gradient Boosting and XGBoost. Tree depths are limited to reduce overfitting.
""")
code("""
models = {
    'Linear Regression': make_pipeline(StandardScaler(), LinearRegression()),
    'Decision Tree': DecisionTreeRegressor(max_depth=8, min_samples_leaf=20, random_state=RANDOM_STATE),
    'Random Forest': RandomForestRegressor(n_estimators=300, max_depth=12, min_samples_leaf=5,
                                           n_jobs=-1, random_state=RANDOM_STATE),
    'Gradient Boosting': GradientBoostingRegressor(n_estimators=300, max_depth=4, learning_rate=0.05,
                                                   subsample=0.8, random_state=RANDOM_STATE),
    'XGBoost': XGBRegressor(n_estimators=400, max_depth=4, learning_rate=0.05, subsample=0.8,
                            colsample_bytree=0.8, random_state=RANDOM_STATE),
}

def metrics(y_true, y_pred):
    mse = mean_squared_error(y_true, y_pred)
    return {'MAE': mean_absolute_error(y_true, y_pred), 'MSE': mse,
            'RMSE': np.sqrt(mse), 'R2': r2_score(y_true, y_pred)}

rows, preds = [], {}
# Baseline: same hour on the previous day
rows.append({'Model': 'Baseline (lag 24h)', 'Set': 'Train', **metrics(y_train, X_train['lag_24h'])})
rows.append({'Model': 'Baseline (lag 24h)', 'Set': 'Test', **metrics(y_test, X_test['lag_24h'])})
preds['Baseline (lag 24h)'] = X_test['lag_24h'].values

for name, model in models.items():
    model.fit(X_train, y_train)
    p_tr = np.clip(model.predict(X_train), 0, None)   # demand cannot be negative
    p_te = np.clip(model.predict(X_test), 0, None)
    preds[name] = p_te
    rows.append({'Model': name, 'Set': 'Train', **metrics(y_train, p_tr)})
    rows.append({'Model': name, 'Set': 'Test', **metrics(y_test, p_te)})

results = pd.DataFrame(rows)
""")

md("## 7. Model evaluation")
code("""
test_res = results[results.Set == 'Test'].set_index('Model').drop(columns='Set').sort_values('RMSE')
print('TEST SET PERFORMANCE')
print(test_res.round(3))
test_res.round(3).to_csv('figures/model_results_test.csv')
""")
code("""
# Overfitting check: compare train vs test
ov = results.pivot(index='Model', columns='Set', values=['RMSE', 'R2']).round(3)
ov['R2 gap (train-test)'] = (ov[('R2', 'Train')] - ov[('R2', 'Test')]).round(3)
print(ov)
ov.to_csv('figures/model_train_vs_test.csv')
""")
md("""
**Interpretation:**
* **XGBoost is the best model** (test RMSE 80.0 kWh, MAE 58.0, R² 0.665). It captures the non-linear hour-of-day shape
  and its interactions with lagged demand.
* All ML models clearly beat the naive "same hour yesterday" baseline (R² 0.43), so the models learn real structure.
* **Overfitting:** Random Forest (train R² 0.83 vs test 0.64) and the boosting models show a moderate train-test gap.
  This is partly caused by the growth trend: tree models cannot extrapolate to the higher demand levels of the test period.
* **Linear Regression** has almost no gap (0.64 vs 0.64). It is simple and stable but cannot model the two-peak daily shape.
* An R² of about 0.67 is reasonable for hourly demand. Individual drivers' arrivals are random, so a single hour's total
  is noisy. The high spikes are under-predicted (see the scatter plot).
""")
code("""
fig, axes = plt.subplots(1, 3, figsize=(16, 4.2))
plot_df = test_res.reset_index()
for ax, m, c in zip(axes, ['MAE', 'RMSE', 'R2'], ['tab:blue', 'tab:orange', 'tab:green']):
    sns.barplot(y='Model', x=m, data=plot_df, ax=ax, color=c)
    ax.set_title(f'Test {m}'); ax.set_ylabel('')
    for i, v in enumerate(plot_df[m]):
        ax.text(v, i, f' {v:.2f}', va='center', fontsize=9)
save('11_model_comparison')
""")
code("""
best_name = test_res.index[0] if test_res.index[0] != 'Baseline (lag 24h)' else test_res.index[1]
print('Best model by test RMSE:', best_name)
best_model = models[best_name]

window = slice(-24 * 14, None)   # last two weeks of the test period
fig, axes = plt.subplots(1, 2, figsize=(16, 4.5), gridspec_kw={'width_ratios': [3, 1]})
axes[0].plot(y_test.index[window], y_test.values[window], label='Actual', color='black', lw=1.2)
axes[0].plot(y_test.index[window], preds[best_name][window], label=f'Predicted ({best_name})', color='tab:red', lw=1.2)
axes[0].set(title='Actual vs predicted hourly demand (last 2 weeks of test set)', ylabel='kWh'); axes[0].legend()
axes[1].scatter(y_test, preds[best_name], s=6, alpha=0.4)
lim = max(y_test.max(), preds[best_name].max())
axes[1].plot([0, lim], [0, lim], 'k--', lw=1)
axes[1].set(title='Predicted vs actual (whole test set)', xlabel='Actual kWh', ylabel='Predicted kWh')
save('12_actual_vs_predicted')
""")
code("""
# Residual analysis of the best model, by hour of day
res = y_test - preds[best_name]
fig, axes = plt.subplots(1, 2, figsize=(14, 4))
sns.histplot(res, bins=50, kde=True, ax=axes[0]); axes[0].set_title('Residual distribution (test)')
pd.DataFrame({'hour': X_test['hour'], 'abs_err': res.abs()}).groupby('hour').abs_err.mean().plot(kind='bar', ax=axes[1], color='tab:purple')
axes[1].set(title='Mean absolute error by hour of day', ylabel='kWh')
save('13_residuals')
""")

md("## 8. Model interpretation")
code("""
# Impurity-based importance from the tree ensembles
imp = pd.DataFrame({
    'Random Forest': models['Random Forest'].feature_importances_,
    'XGBoost': models['XGBoost'].feature_importances_,
    'Gradient Boosting': models['Gradient Boosting'].feature_importances_,
}, index=FEATURES)
imp = imp.sort_values(best_name if best_name in imp.columns else 'Random Forest', ascending=True)
imp.plot(kind='barh', figsize=(9, 6), width=0.8)
plt.title('Feature importance (tree ensembles)'); plt.xlabel('Importance')
save('14_feature_importance')
print(imp.sort_values('Random Forest', ascending=False).round(3).head(8))
""")
code("""
import shap
shap_model = models['XGBoost']           # TreeExplainer is fast and exact for XGBoost
sample = X_test.sample(800, random_state=RANDOM_STATE)
explainer = shap.TreeExplainer(shap_model)
shap_values = explainer.shap_values(sample)
shap.summary_plot(shap_values, sample, show=False, max_display=12)
plt.title('SHAP summary - XGBoost (test sample)')
save('15_shap_summary')
""")
md("""
**Insight:** the hour of day (and the related peak-hour flag) is by far the strongest driver: evening hours push the
forecast up by 50-80 kWh and night hours push it down by up to 80 kWh. Next come month/season (summer is higher,
reflecting the growth trend) and recent history (`lag_168h`, the same hour last week; `sessions_lag_1h`;
`rolling_mean_24h`). Note: impurity-based importance gives `is_peak_hour` a very large share because it duplicates
information in `hour`. SHAP gives a fairer view.
""")
code("""
# Demand patterns per location type and charger type (for station planning)
loc_hour = df.pivot_table(index='Location', columns='StartHour', values='Demand', aggfunc='sum').fillna(0)
loc_hour = loc_hour.div(loc_hour.sum(axis=1), axis=0) * 100       # % of each location's energy per hour
plt.figure(figsize=(14, 5))
sns.heatmap(loc_hour, cmap='viridis', cbar_kws={'label': '% of location energy'})
plt.title('When does each location type charge? (share of energy by start hour)')
plt.xlabel('Hour of day'); plt.ylabel('')
save('16_location_hour_profile')
print('Peak start hour by location:'); print(loc_hour.idxmax(axis=1))
""")
md("""
**Insight:** each location type has its own profile. Public institutions, markets and golf courses peak in the
morning (07:00-08:00). Companies and public areas peak around 17:00. Homes, hotels, resorts and restaurants peak in the
evening (18:00-21:00). Placing chargers to match these profiles would spread the load more evenly across the day.
""")

md("""
## 9. Conclusion
* EV charging demand follows a strong daily cycle, with a morning peak (08:00) and a larger evening peak (17:00-21:00).
  The 16:00-21:00 window carries 48% of all energy.
* Weekdays are about 12% busier than weekends. Network demand more than doubled over the year.
* Demand is concentrated: the top 10% of chargers deliver about two-thirds of the energy.
* XGBoost gives the best one-hour-ahead forecast (R² 0.665, RMSE 80 kWh), about 23% lower RMSE than the naive baseline.
* **Limitations:** no weather, holiday, price or charger-capacity data. One operator only. One year of data, so
  seasonality is mixed up with network growth.
* **Future work:** add weather and Korean public-holiday data, use time-series cross-validation with tuning, try
  station-level or location-level forecasts, LSTM/Prophet models, and longer forecast horizons (day-ahead).
""")
md("## 10. Save processed data for the dashboard")
code("""
os.makedirs('outputs', exist_ok=True)
hourly_ts.to_csv('outputs/hourly_demand.csv')
pd.DataFrame({'actual': y_test, **{k: v for k, v in preds.items()}}, index=y_test.index).to_csv('outputs/test_predictions.csv')
test_res.to_csv('outputs/model_results.csv')
imp.to_csv('outputs/feature_importance.csv')
station.to_csv('outputs/station_summary.csv')
df[['StartDatetime', 'Location', 'ChargerTypeName', 'Demand', 'Duration', 'ChargerID']].to_csv('outputs/sessions_clean.csv', index=False)
print('Saved outputs/ files')
""")

nb = nbf.v4.new_notebook()
nb['cells'] = cells
nb['metadata']['kernelspec'] = {'name': 'python3', 'display_name': 'Python 3', 'language': 'python'}
nbf.write(nb, 'EV_Charging_Demand_Prediction.ipynb')
print('notebook written with', len(cells), 'cells')
