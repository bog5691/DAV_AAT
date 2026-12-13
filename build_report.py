"""Fills the AAT sample template with this project's content -> DAV_AAT_EV_Charging_Report.docx"""
import copy
import pandas as pd
import docx
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

TEMPLATE = r'C:/Users/Samith M S/Downloads/DAV AAT sample copy (1).docx'
OUT = 'DAV_AAT_EV_Charging_Report.docx'
TITLE = 'Electric Vehicle (EV) Charging Demand Prediction Using Machine Learning'

d = docx.Document(TEMPLATE)
body = d.element.body

# ---------------- Cover page ----------------
for p in d.paragraphs[:12]:
    if 'Title' in p.text:
        runs = p.runs
        runs[0].text = TITLE
        for r in runs[1:]:
            r.text = ''


def set_cell_lines(cell, lines):
    """Write one line per paragraph, re-using the first paragraph's formatting."""
    paras = cell.paragraphs
    base = paras[0]
    for extra in paras[1:]:
        extra._p.getparent().remove(extra._p)
    for r in base.runs[1:]:
        r._r.getparent().remove(r._r)
    first = base.runs[0] if base.runs else base.add_run()
    first.text = lines[0]
    for line in lines[1:]:
        newp = copy.deepcopy(base._p)
        base._p.getparent().append(newp)
        np_ = docx.text.paragraph.Paragraph(newp, cell)
        np_.runs[0].text = line


cover = d.tables[0]
set_cell_lines(cover.cell(0, 1), ['', 'Samith M S', 'Sathwik Niranjan'])
set_cell_lines(cover.cell(1, 1), ['', '1BM24AI143', '1BM24AI147'])
set_cell_lines(cover.cell(2, 1), ['V Semester, Section: ____'])

# ---------------- Remove the sample body (from "Introduction" onwards) ----------------
start = next(p for p in d.paragraphs if p.text.strip() == 'Introduction' and p.style.name.startswith('Heading'))
children = list(body)
i0 = children.index(start._p)
for el in children[i0:]:
    if el.tag == qn('w:sectPr'):
        continue
    body.remove(el)

FIG_W = Inches(6.2)
fig_no = [0]
tab_no = [0]


def para(text='', style='Body Text', bold_prefix=None, align=None):
    p = d.add_paragraph(style=style)
    if bold_prefix:
        p.add_run(bold_prefix).bold = True
    if text:
        p.add_run(text)
    if align:
        p.alignment = align
    p.paragraph_format.space_after = Pt(6)
    return p


def bullet(text, bold_prefix=None):
    p = para(text, style='List Paragraph', bold_prefix=bold_prefix)
    pPr = p._p.get_or_add_pPr()
    numPr = OxmlElement('w:numPr')
    ilvl = OxmlElement('w:ilvl'); ilvl.set(qn('w:val'), '0')
    numId = OxmlElement('w:numId'); numId.set(qn('w:val'), '1')
    numPr.append(ilvl); numPr.append(numId)
    pPr.append(numPr)
    p.paragraph_format.space_after = Pt(3)
    return p


def h1(text, new_page=True):
    p = d.add_paragraph(style='Heading 1')
    if new_page:
        p.paragraph_format.page_break_before = True
    p.add_run(text)
    return p


def h2(text):
    return d.add_paragraph(text, style='Heading 2')


def h3(text):
    return d.add_paragraph(text, style='Heading 3')


def figure(name, caption, width=FIG_W):
    fig_no[0] += 1
    p = d.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.keep_with_next = True
    p.add_run().add_picture(f'figures/{name}.png', width=width)
    c = d.add_paragraph()
    c.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = c.add_run(f'Figure {fig_no[0]}: {caption}')
    r.italic = True
    r.font.size = Pt(10)


def insight(text):
    para(text, bold_prefix='Insight: ')


def shade(cell, hex_fill):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement('w:shd')
    shd.set(qn('w:val'), 'clear'); shd.set(qn('w:color'), 'auto'); shd.set(qn('w:fill'), hex_fill)
    tcPr.append(shd)


def grid(t):
    """Add single-line borders to a table (the template has no 'Table Grid' style)."""
    tblPr = t._tbl.tblPr
    b = OxmlElement('w:tblBorders')
    for edge in ('top', 'left', 'bottom', 'right', 'insideH', 'insideV'):
        e = OxmlElement(f'w:{edge}')
        e.set(qn('w:val'), 'single'); e.set(qn('w:sz'), '4'); e.set(qn('w:space'), '0'); e.set(qn('w:color'), '808080')
        b.append(e)
    tblPr.append(b)


def table(header, rows, caption, col_widths=None):
    tab_no[0] += 1
    c = d.add_paragraph()
    c.alignment = WD_ALIGN_PARAGRAPH.CENTER
    c.paragraph_format.keep_with_next = True
    r = c.add_run(f'Table {tab_no[0]}: {caption}')
    r.italic = True
    r.font.size = Pt(10)
    t = d.add_table(rows=1, cols=len(header))
    grid(t)
    t.alignment = 1
    for j, h in enumerate(header):
        cell = t.rows[0].cells[j]
        cell.text = ''
        run = cell.paragraphs[0].add_run(str(h)); run.bold = True; run.font.size = Pt(10)
        shade(cell, 'D9E2F3')
    for row in rows:
        cells = t.add_row().cells
        for j, v in enumerate(row):
            cells[j].text = ''
            run = cells[j].paragraphs[0].add_run(str(v)); run.font.size = Pt(10)
    if col_widths:
        for row in t.rows:
            for j, w in enumerate(col_widths):
                row.cells[j].width = Inches(w)
    d.add_paragraph()
    return t


def code_block(code):
    t = d.add_table(rows=1, cols=1)
    grid(t)
    cell = t.rows[0].cells[0]
    shade(cell, 'F2F2F2')
    cell.text = ''
    lines = code.strip('\n').split('\n')
    p = cell.paragraphs[0]
    for k, line in enumerate(lines):
        run = p.add_run(line)
        run.font.name = 'Consolas'
        run._element.rPr.rFonts.set(qn('w:eastAsia'), 'Consolas')
        run.font.size = Pt(8.5)
        if k < len(lines) - 1:
            run.add_break()
    d.add_paragraph()


# ---------------- Numbers from the notebook outputs ----------------
res = pd.read_csv('outputs/model_results.csv', index_col=0)
ov = pd.read_csv('figures/model_train_vs_test.csv', header=[0, 1], index_col=0)

# =========================== 1. INTRODUCTION ===========================
h1('Introduction')
para('Electric vehicles (EVs) are growing quickly as countries try to cut transport emissions and fuel imports. '
     'As more EVs are sold, charging stations must deliver more energy, and this demand is not spread evenly. '
     'Many drivers plug in at the same time (for example after work), which can overload local grids, cause queues '
     'at stations and leave other chargers unused.')
para('Charge-point operators and power utilities therefore need to know when and where charging demand will '
     'occur. Good demand forecasts help them plan new chargers, schedule maintenance outside busy hours, design '
     'time-of-use prices and avoid grid congestion.')
para('This project uses real charging-transaction data from a South Korean charge-point operator (72,856 sessions, '
     'Oct 2021 to Sep 2022). We first carry out a detailed Exploratory Data Analysis (EDA) to understand charging '
     'behaviour, peak periods and station-level differences. We then build Machine Learning (ML) regression models '
     'that forecast the total charging energy demand (kWh) of the network for the next hour, using time features '
     'and past demand. The models are compared using MAE, MSE, RMSE and R², and the best model is interpreted with '
     'feature importance and SHAP values. Finally, an interactive Plotly dashboard presents the results.')

# =========================== 2. OBJECTIVES ===========================
h1('Objectives')
for t in [
    'To collect a real-world EV charging dataset and clean it (duplicates, invalid timestamps, impossible values).',
    'To perform Exploratory Data Analysis on charging sessions: distributions, categories, correlations and outliers.',
    'To identify charging demand patterns by hour, weekday, week and month, and to separate peak from off-peak periods.',
    'To compare charging demand across individual chargers (stations) and location types.',
    'To engineer time-based and history-based (lag) features without data leakage.',
    'To train and compare Linear Regression, Decision Tree, Random Forest, Gradient Boosting and XGBoost models '
    'using a chronological train-test split.',
    'To evaluate the models using MAE, MSE, RMSE and R² and to check for overfitting and underfitting.',
    'To interpret the best model using feature importance and SHAP, and explain what drives charging demand.',
    'To build an interactive dashboard (Plotly) for demand trends, heatmaps, station comparisons and model results.',
    'To give practical recommendations for EV charging infrastructure planning.',
]:
    bullet(t)

# =========================== 3. DATASET OVERVIEW ===========================
h1('Dataset Overview')
para('The dataset is "A dataset for multi-faceted analysis of electric vehicle charging transactions" by '
     'Baek, Lee and Kim, published in the journal Scientific Data (Nature) in 2024. It contains every charging '
     'session recorded by a South Korean charge-point operator during one year of commercial operation. The data '
     'was collected automatically from the chargers using the OCPP protocol, and the authors released it as raw '
     'data without preprocessing.')
para('Scientific Data 11, 262 (2024), DOI 10.1038/s41597-024-02942-9', bold_prefix='Source paper: ')
para('Figshare, https://doi.org/10.6084/m9.figshare.22495141 (file ChargingRecords.csv, 7.6 MB)',
     bold_prefix='Download: ')
para('CC BY 4.0 (free to use with attribution)', bold_prefix='Licence: ')
para('72,856 rows (charging sessions) x 13 columns; 2,337 users; 2,119 chargers', bold_prefix='Data size: ')
para('30 September 2021 to 30 September 2022 (one year)', bold_prefix='Period: ')
table(['Column', 'Type', 'Description'], [
    ['UserID', 'Integer', 'EV user ID (0 = non-member / other company\'s member)'],
    ['ChargerID', 'Integer', 'Charger (station) identifier'],
    ['ChargerCompany', 'Binary', '1 = operator\'s own charger, 0 = other company\'s charger'],
    ['Location', 'Categorical', 'Type of installation site (14 types, e.g. apartment, hotel, company)'],
    ['ChargerType', 'Binary', '1 = fast charger, 0 = slow charger'],
    ['StartDay / StartTime / EndDay / EndTime', 'Text', 'Plug-in and plug-out date and time'],
    ['StartDatetime / EndDatetime', 'Datetime', 'Combined start and end timestamps'],
    ['Duration', 'Integer', 'Connection duration in minutes'],
    ['Demand', 'Float', 'Energy delivered to the EV in kWh'],
], 'Columns of ChargingRecords.csv (meanings from the dataset paper)', [2.0, 1.0, 3.4])
para('the session-level Demand (kWh) is aggregated to the total energy demand of the whole network per hour. '
     'The model forecasts this hourly demand one hour ahead.', bold_prefix='Target variable: ')
h3('Limitations of the dataset')
bullet('No weather data (temperature, rain), so the effect of weather on demand cannot be studied. We did not invent it.')
bullet('No charger power rating (kW), price, battery size or exact location (city/GPS). Only the location type is given.')
bullet('Data from one operator for one year only. The network grew during the year, so seasonal effects are mixed with growth.')
bullet('The released CSV does not include the ChargerCapacity and ChargerACDC columns described in the paper.')

# =========================== 4. METHODOLOGY ===========================
h1('Methodology (Data Preprocessing)')
para('The project follows a standard, leakage-free ML workflow: inspect the data, then clean it, explore it (EDA), '
     'engineer features, split the data in time order, train the models, evaluate them and interpret them.')
h2('Data Inspection:')
bullet('Examined dataset structure, size and data types using df.shape, df.info() and df.describe().')
bullet('Checked missing values (none), exact duplicates (13) and invalid values (735 sessions with Duration ≤ 0).')
h2('Feature Engineering:')
bullet('Aggregated sessions into an hourly time series of total kWh (8,760 hours). Hours with no sessions = 0 kWh.')
bullet('Extracted calendar features: hour, weekday, month, day of month, weekend flag and season (winter, spring, summer, autumn).')
bullet('Created a peak-hour indicator (is_peak_hour). Peak hours are the top 25% of hours by average demand, '
     'computed on the training period only; the result was 16:00 to 21:00.')
bullet('Created history (lag) features: demand 1 h, 2 h, 24 h and 168 h (one week) earlier, the mean of the '
     'previous 24 hours, and the number of sessions in the previous hour.')
h2('Encoding Categorical Variables:')
bullet('Season was one-hot encoded (pd.get_dummies) so that Linear Regression does not treat it as an ordered number.')
bullet('Location and charger type were mapped to readable labels for EDA. Hour, weekday and month are kept as integers, which tree models handle well.')
h2('Feature Scaling:')
bullet('StandardScaler was applied only for Linear Regression, inside a scikit-learn Pipeline fitted on the training data. '
     'Tree-based models do not need scaling.')
h2('Preventing Data Leakage:')
bullet('Duration was NOT used as a feature. It is strongly correlated with energy, but it is only known after the car leaves.')
bullet('All lag and rolling features use shift(), so each row only sees past values.')
bullet('Chronological split: first 80% of hours for training (8 Oct 2021 to 21 Jul 2022, 6,873 hours) and last 20% '
     'for testing (21 Jul to 30 Sep 2022, 1,719 hours). No shuffling.')
bullet('The peak-hour definition and the scaler were fitted on the training data only.')
h2('Models:')
bullet('Baseline: seasonal-naive forecast (demand of the same hour on the previous day).')
bullet('Linear Regression, Decision Tree (max depth 8), Random Forest (300 trees, max depth 12), Gradient Boosting '
     '(300 trees, depth 4) and XGBoost (400 trees, depth 4). Tree depths were limited to reduce overfitting.')

# =========================== 5. DATA CLEANING ===========================
h1('Data Cleaning and Preparation')
h3('Handling Missing Values')
bullet('Checked all 13 columns with df.isna().sum(): there are no missing values.')
bullet('In the hourly series, hours with no charging session are real zeros (0 kWh), not missing values, so they are filled with 0.')
bullet('Lag features are empty for the first week; those 168 rows were dropped instead of being imputed.')
h3('Removing Duplicate Records')
bullet('Found 13 exact duplicate rows (the same user, charger, start and end time logged twice).')
bullet('Removed them using df.drop_duplicates() so that energy is not counted twice.')
h3('Removing Invalid Records')
bullet('735 sessions had Duration ≤ 0 (17 of them negative), meaning the end time is before or equal to the start time.')
bullet('These are timestamp errors and were removed.')
h3('Outlier Detection and Treatment')
bullet('Used the IQR method: 4.9% of sessions are outliers for Demand (> 46.5 kWh) and 5.4% for Duration (> 446 min).')
bullet('These values are physically possible (a full battery holds about 60-100 kWh, and cars stay plugged in overnight), so they were kept.')
bullet('Computed the average power (kWh ÷ hours). 12 sessions exceeded 200 kW (up to 1,658 kW), which is impossible for '
       'these chargers, so they were removed.')
h3('Fixing Data Formats')
bullet('Converted StartDatetime and EndDatetime from text to datetime using pd.to_datetime().')
bullet('Mapped coded columns to labels (ChargerType 0/1 to Slow/Fast; ChargerCompany 0/1 to Other/Own company).')
table(['Step', 'Rows removed', 'Rows remaining'], [
    ['Original data', '-', '72,856'],
    ['Drop exact duplicates', '13', '72,843'],
    ['Remove Duration ≤ 0', '735', '72,108'],
    ['Remove average power > 200 kW', '12', '72,096'],
], 'Effect of each cleaning step', [3.0, 1.5, 1.5])

# =========================== 6. IMPACT OF CLEANING ===========================
h1('Impact of Data Cleaning')
h3('Improved Exploratory Data Analysis (EDA):')
para('Removing duplicates and invalid sessions means each charging event is counted once. The hourly, weekly and '
     'station-level totals in the EDA therefore show real demand and are not inflated by logging errors.')
h3('Better Model Training:')
para('Sessions with negative durations or impossible power values would add noise to the hourly target. '
     'Lag features built from clean data give the models a reliable picture of recent demand.')
h3('Accurate Visualisations:')
para('Converting timestamps correctly allowed accurate grouping by hour, weekday and month. Keeping the genuine '
     'long sessions (instead of deleting all IQR outliers) keeps the real shape of the distributions.')
h3('Reliable Interpretation:')
para('Because only clearly invalid records were removed (760 rows, about 1% of the data), the conclusions about '
     'peak hours, location types and station concentration represent the real network behaviour.')

# =========================== 7. CODE ===========================
h1('Code')
para('The full implementation is in the Jupyter Notebook EV_Charging_Demand_Prediction.ipynb. Key parts are shown below.')
h3('Loading and cleaning')
code_block('''
df = pd.read_csv('data/ChargingRecords.csv')
df['StartDatetime'] = pd.to_datetime(df['StartDatetime'])
df['EndDatetime']   = pd.to_datetime(df['EndDatetime'])
df = df.drop_duplicates()                       # 13 duplicate sessions
df = df[df['Duration'] > 0]                     # invalid timestamps
df['AvgPower_kW'] = df['Demand'] / (df['Duration'] / 60)
df = df[df['AvgPower_kW'] <= 200]               # physically impossible sessions
''')
h3('Hourly aggregation and feature engineering')
code_block('''
hourly_ts = (df.set_index('StartDatetime').resample('h')
               .agg({'Demand': 'sum', 'UserID': 'size'})
               .rename(columns={'Demand': 'demand_kwh', 'UserID': 'sessions'}))

def add_features(ts):
    out = ts.copy(); idx = out.index
    out['hour'] = idx.hour;  out['weekday'] = idx.dayofweek
    out['month'] = idx.month; out['day'] = idx.day
    out['is_weekend'] = (idx.dayofweek >= 5).astype(int)
    out['season'] = idx.month.map(season_map)
    # history features use only PAST values -> no leakage
    out['lag_1h']   = out['demand_kwh'].shift(1)
    out['lag_24h']  = out['demand_kwh'].shift(24)
    out['lag_168h'] = out['demand_kwh'].shift(168)
    out['rolling_mean_24h'] = out['demand_kwh'].shift(1).rolling(24).mean()
    return out
''')
h3('Chronological split, peak flag and model training')
code_block('''
data = pd.get_dummies(add_features(hourly_ts).dropna(), columns=['season'], dtype=int)
split_idx = int(len(data) * 0.8)                        # time-ordered, no shuffling
train, test = data.iloc[:split_idx], data.iloc[split_idx:]

hour_mean  = train.groupby('hour')['demand_kwh'].mean()   # training data only
peak_hours = hour_mean[hour_mean >= hour_mean.quantile(0.75)].index
for part in (train, test):
    part['is_peak_hour'] = part['hour'].isin(peak_hours).astype(int)

models = {
  'Linear Regression': make_pipeline(StandardScaler(), LinearRegression()),
  'Decision Tree': DecisionTreeRegressor(max_depth=8, min_samples_leaf=20),
  'Random Forest': RandomForestRegressor(n_estimators=300, max_depth=12, min_samples_leaf=5),
  'Gradient Boosting': GradientBoostingRegressor(n_estimators=300, max_depth=4, learning_rate=0.05),
  'XGBoost': XGBRegressor(n_estimators=400, max_depth=4, learning_rate=0.05, subsample=0.8)}
for name, model in models.items():
    model.fit(X_train, y_train)
    pred = np.clip(model.predict(X_test), 0, None)
    print(name, mean_absolute_error(y_test, pred), np.sqrt(mean_squared_error(y_test, pred)),
          r2_score(y_test, pred))
''')

# =========================== 8. OUTPUT ===========================
h1('Output')
h2('8.1 Exploratory Data Analysis')
figure('01_outlier_boxplots', 'Boxplots of energy per session and connection duration')
insight('About 5% of sessions are IQR outliers. They are long overnight or full-battery sessions, which are real '
        'behaviour, so they were kept. Only 12 sessions with impossible power were removed.')
figure('02_distributions', 'Distribution of energy per session (kWh) and duration (hours)')
insight('Both distributions are right-skewed (skewness 1.2 and 1.9). Most sessions deliver 7-23 kWh, a partial '
        'top-up rather than a full charge, and last under 3.5 hours.')
figure('03_categorical', 'Sessions by location type, charger type and charger owner')
insight('Public areas and apartments each account for about 19% of sessions. Slow chargers handle about 80% of '
        'sessions, and 63% of sessions are on the operator\'s own chargers.')
figure('04_demand_by_type_location', 'Energy per session by charger type and by location type')
insight('Fast-charger sessions deliver more energy (median 17.3 vs 13.2 kWh) in a quarter of the time (37 vs 151 min). '
        'Bus garages, accommodation and camping sites have the largest sessions (median 24-30 kWh), because '
        'vehicles stay parked for long periods.')
figure('05_correlation', 'Correlation matrix of session-level features', Inches(4.6))
insight('Demand and Duration are strongly correlated. Because Duration is only known after the session ends, it was '
        'excluded from the model to avoid data leakage. Hour of day has a weak linear correlation, because its '
        'effect is non-linear (two daily peaks).')
figure('06_hour_weekday', 'Average energy demand by start hour and by weekday')
insight('There are two daily peaks: a morning peak at 08:00 (about 198 kWh/day), when people arrive at work, and a '
        'larger evening peak at 17:00-21:00 that tops out at 18:00 (about 325 kWh/day). 02:00-04:00 is almost empty. '
        'Weekdays average about 3,574 kWh/day and weekends about 3,178 kWh/day (about 12% less).')
figure('07_daily_monthly_trend', 'Daily energy demand trend and monthly totals')
insight('Monthly energy more than doubled, from 64.6 MWh (Oct 2021) to 143.0 MWh (Aug 2022), as the network gained '
        'users. A sharp one-day drop on 5 September 2022 (720 kWh vs about 3,500 kWh on a normal day) is an anomaly. '
        'It may be linked to Typhoon Hinnamnor reaching Korea around that date, but the dataset has no weather or '
        'region data to confirm this.')
figure('08_heatmap_hour_weekday', 'Heatmap of average demand by weekday and hour')
insight('The highest demand is on weekday evenings at 17:00-19:00 (Wednesday and Thursday at 18:00 are the highest). '
        'The weekday morning peak (08:00) almost disappears on weekends.')
figure('09_peak_offpeak', 'Share of energy delivered in peak (16:00-21:00) vs off-peak hours', Inches(2.6))
insight('The 6 peak hours (25% of the day) carry 48.1% of all energy, and peak sessions are larger (19.1 vs 16.4 kWh).')
figure('10_station_demand', 'Top 15 chargers and total energy by location type')
insight('Demand is highly concentrated: the top 10% of chargers deliver 65.9% of all energy. The busiest chargers '
        'are slow chargers at apartments, resorts and camping sites (over 10 MWh each in the year).')
figure('16_location_hour_profile', 'Share of each location type\'s energy by start hour')
insight('Public institutions, markets and golf courses peak in the morning (07:00-08:00). Companies and public areas '
        'peak around 17:00. Apartments, hotels, resorts and restaurants peak in the evening (18:00-21:00).')

h2('8.2 Model Evaluation')
rows = []
for m in res.index:
    rows.append([m, f'{res.loc[m, "MAE"]:.2f}', f'{res.loc[m, "MSE"]:.1f}', f'{res.loc[m, "RMSE"]:.2f}', f'{res.loc[m, "R2"]:.3f}'])
table(['Model', 'MAE (kWh)', 'MSE', 'RMSE (kWh)', 'R²'], rows,
      'Test-set performance (forecasting hourly demand, 21 Jul - 30 Sep 2022)', [2.0, 1.0, 1.1, 1.1, 0.8])
rows = []
for m in ov.index:
    tr, te = ov.loc[m, ('R2', 'Train')], ov.loc[m, ('R2', 'Test')]
    rows.append([m, f'{ov.loc[m, ("RMSE", "Train")]:.1f}', f'{ov.loc[m, ("RMSE", "Test")]:.1f}', f'{tr:.3f}', f'{te:.3f}', f'{tr - te:.3f}'])
table(['Model', 'Train RMSE', 'Test RMSE', 'Train R²', 'Test R²', 'R² gap'], rows,
      'Train vs test performance (overfitting check)', [1.9, 0.9, 0.9, 0.9, 0.9, 0.8])
figure('11_model_comparison', 'Comparison of models on the test set')
para('XGBoost is the best model, with the lowest test errors (MAE 58.0 kWh, RMSE 80.0 kWh) and the highest R² '
     '(0.665). It reduces RMSE by about 23% compared with the naive baseline (104.1 kWh). Boosting builds many small '
     'trees that each correct earlier errors, so it captures the non-linear daily pattern and its interaction with '
     'recent demand.', bold_prefix='Best model: ')
para('Linear Regression has almost no train-test gap (R² 0.642 vs 0.639), but it cannot represent the two-peak '
     'daily shape, so it slightly underfits. Random Forest shows the largest gap (0.827 vs 0.637), which is moderate '
     'overfitting. Part of the gap comes from network growth: tree models cannot predict values higher than those '
     'seen in training, and the test period (Jul-Sep 2022) had the highest demand of the year. An R² of about 0.67 '
     'is reasonable for one-hour-ahead demand, because individual arrivals are random.',
     bold_prefix='Overfitting / underfitting: ')
figure('12_actual_vs_predicted', 'Actual vs predicted hourly demand (XGBoost)')
insight('The model follows the daily cycle closely, including the night-time lows and evening peaks. Sudden spikes '
        'above about 400 kWh are under-predicted, because such spikes are rare and hard to anticipate.')
figure('13_residuals', 'Residual distribution and mean absolute error by hour of day')
insight('Errors are centred near zero but are largest in the busy evening hours, where demand is most variable.')

h2('8.3 Model Interpretation')
figure('14_feature_importance', 'Feature importance from the tree ensembles', Inches(5.2))
figure('15_shap_summary', 'SHAP summary plot for the XGBoost model', Inches(5.0))
insight('Hour of day and the peak-hour flag are the strongest drivers. Evening hours raise the forecast by 50-80 kWh, '
        'and night hours lower it by up to 80 kWh. Month and season come next (summer is higher, which reflects the '
        'network growth), followed by recent history: the same hour last week (lag_168h), sessions in the last hour '
        'and the 24-hour rolling mean. Impurity-based importance over-states is_peak_hour because it duplicates the '
        'hour feature; SHAP gives a fairer view.')

h2('8.4 Interactive Dashboard')
para('An interactive Plotly dashboard (dashboard.html, generated by dashboard.py) shows: key KPIs, the daily demand '
     'trend with a 7-day moving average, a weekday x hour heatmap, station-wise and location-wise comparisons, '
     'actual vs predicted demand with a zoomable range slider, the model performance comparison and feature '
     'importance. It opens in any web browser.')

# =========================== 9. SUMMARY & CONCLUSION ===========================
h1('Summary and Conclusion')
h2('Summary')
for t in [
    'The project analysed and forecast EV charging energy demand using 72,856 real charging sessions from a '
    'South Korean operator (Oct 2021 - Sep 2022, Scientific Data 2024).',
    'Data cleaning removed 13 duplicates, 735 sessions with invalid timestamps and 12 sessions with impossible power '
    '(about 1% of the data). Genuine long sessions were kept.',
    'EDA showed two daily peaks (08:00 and 17:00-21:00). The 16:00-21:00 window carries 48% of all energy, and '
    'weekdays are about 12% busier than weekends.',
    'Network demand more than doubled during the year, and the top 10% of chargers delivered about 66% of the energy.',
    'Hourly demand was forecast one hour ahead using calendar, peak-hour and lag features with a chronological split.',
    'XGBoost performed best (R² 0.665, RMSE 80.0 kWh, MAE 58.0 kWh) and clearly beat the naive baseline (R² 0.432).',
    'SHAP analysis showed that time of day is the main driver of demand, followed by season and recent demand history.',
]:
    bullet(t)
h2('Conclusion')
para('This project shows that Machine Learning can forecast short-term EV charging demand from historical charging '
     'patterns and simple time features. The forecasts and EDA findings have practical uses: operators can prepare '
     'for the evening peak, add capacity at the small group of heavily used sites (apartments, resorts, camping '
     'sites), plan maintenance in the 02:00-05:00 low period, and use time-of-use pricing to move part of the '
     'evening load to off-peak hours. The workflow avoids data leakage and uses a time-ordered evaluation, so the '
     'reported performance is a realistic estimate of how the model would work in practice.')
h2('Future Improvements')
for t in [
    'Add weather data (temperature, rain) and Korean public-holiday calendars, which are not in the current dataset.',
    'Use time-series cross-validation (TimeSeriesSplit) with hyperparameter tuning instead of a single split.',
    'Forecast demand at station or location-type level, and for longer horizons (for example, day-ahead).',
    'Try dedicated time-series models such as SARIMA, Prophet or LSTM networks, and compare them with XGBoost.',
    'Model the growth trend explicitly (for example, by predicting demand per active user) so that the models extrapolate better.',
    'Deploy the model with a live dashboard (for example, Streamlit) connected to real-time charger data.',
]:
    bullet(t)
h2('References')
for t in [
    'Baek, K., Lee, E. & Kim, J. (2024). A dataset for multi-faceted analysis of electric vehicle charging '
    'transactions. Scientific Data, 11, 262. https://doi.org/10.1038/s41597-024-02942-9',
    'Dataset: https://doi.org/10.6084/m9.figshare.22495141 (CC BY 4.0).',
    'Pedregosa et al. (2011). Scikit-learn: Machine Learning in Python. JMLR 12, 2825-2830.',
    'Chen, T. & Guestrin, C. (2016). XGBoost: A Scalable Tree Boosting System. KDD 2016.',
    'Lundberg, S. & Lee, S.-I. (2017). A Unified Approach to Interpreting Model Predictions (SHAP). NeurIPS 2017.',
]:
    bullet(t)

# ---------------- Table of contents page numbers (read from Word's pagination via word_pages.ps1) ----------------
TOC_PAGES = ['3', '4', '5', '6', '7', '8', '9', '10-16', '17']
toc = d.tables[2]
for k, pg in enumerate(TOC_PAGES, start=1):
    cell = toc.cell(k, 2)
    runs = [r for par in cell.paragraphs for r in par.runs]
    runs[0].text = pg
    for r in runs[1:]:
        r.text = ''

d.save(OUT)
print('saved', OUT)
