"""Interactive Plotly dashboard -> dashboard.html (open in any browser).
Run after the notebook (it reads the files in outputs/)."""
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from plotly.subplots import make_subplots

hourly = pd.read_csv('outputs/hourly_demand.csv', parse_dates=['StartDatetime'], index_col=0)
preds = pd.read_csv('outputs/test_predictions.csv', parse_dates=[0], index_col=0)
results = pd.read_csv('outputs/model_results.csv', index_col=0)
imp = pd.read_csv('outputs/feature_importance.csv', index_col=0)
station = pd.read_csv('outputs/station_summary.csv')
sessions = pd.read_csv('outputs/sessions_clean.csv', parse_dates=['StartDatetime'])

n_days = sessions['StartDatetime'].dt.date.nunique()
days = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']

# 1. Daily trend
daily = hourly['demand_kwh'].resample('D').sum()
f1 = go.Figure([go.Scatter(x=daily.index, y=daily, name='Daily kWh', opacity=0.5),
                go.Scatter(x=daily.index, y=daily.rolling(7).mean(), name='7-day mean', line=dict(color='red'))])
f1.update_layout(title='Daily charging energy demand (kWh)')

# 2. Hour x weekday heatmap
s = sessions.assign(h=sessions.StartDatetime.dt.hour, d=sessions.StartDatetime.dt.dayofweek)
pv = s.pivot_table(index='d', columns='h', values='Demand', aggfunc='sum') / (n_days / 7)
f2 = px.imshow(pv.values, x=list(range(24)), y=days, color_continuous_scale='YlOrRd',
               labels=dict(x='Hour of day', y='', color='avg kWh'), aspect='auto',
               title='Average demand heatmap: weekday x hour')

# 3. Station / location comparison
top = station.sort_values('total_kWh', ascending=False).head(20)
f3 = make_subplots(rows=1, cols=2, subplot_titles=('Top 20 chargers (MWh)', 'Energy by location type (MWh)'))
f3.add_bar(y=top.ChargerID.astype(str) + ' - ' + top.location, x=top.total_kWh / 1000, orientation='h', row=1, col=1)
loc = sessions.groupby('Location')['Demand'].sum().sort_values() / 1000
f3.add_bar(y=loc.index, x=loc.values, orientation='h', row=1, col=2)
f3.update_yaxes(autorange='reversed', row=1, col=1)
f3.update_layout(title='Station-wise demand comparison', showlegend=False, height=550)

# 4. Actual vs predicted
best = results.index[0]
f4 = go.Figure([go.Scatter(x=preds.index, y=preds['actual'], name='Actual', line=dict(color='black', width=1)),
                go.Scatter(x=preds.index, y=preds[best], name=f'Predicted ({best})', line=dict(color='red', width=1))])
f4.update_layout(title='Actual vs predicted hourly demand - test period (zoom with the range slider)',
                 xaxis=dict(rangeslider=dict(visible=True)), yaxis_title='kWh')

# 5. Model comparison
r = results.reset_index().rename(columns={'index': 'Model'})
f5 = make_subplots(rows=1, cols=2, subplot_titles=('Test RMSE (lower is better)', 'Test R² (higher is better)'))
f5.add_bar(x=r.Model, y=r.RMSE, text=r.RMSE.round(1), row=1, col=1)
f5.add_bar(x=r.Model, y=r.R2, text=r.R2.round(3), row=1, col=2)
f5.update_layout(title='Model performance comparison', showlegend=False)

# 6. Feature importance
fi = imp.sort_values('XGBoost')
f6 = go.Figure([go.Bar(y=fi.index, x=fi[c], name=c, orientation='h') for c in fi.columns])
f6.update_layout(title='Feature importance (tree ensembles)', barmode='group', height=600)

figs = [f1, f2, f3, f4, f5, f6]
for f in figs:
    f.update_layout(template='plotly_white', margin=dict(l=40, r=20, t=60, b=40))

html = ['<html><head><meta charset="utf-8"><title>EV Charging Demand Dashboard</title>',
        '<style>body{font-family:Segoe UI,Arial;max-width:1300px;margin:auto;padding:20px;background:#fafafa}'
        '.kpi{display:inline-block;background:white;border:1px solid #ddd;border-radius:8px;padding:12px 22px;margin:6px}'
        '.kpi b{font-size:22px;display:block}.card{background:white;border:1px solid #ddd;border-radius:8px;margin:14px 0;padding:8px}</style></head><body>',
        '<h1>EV Charging Demand Prediction - Dashboard</h1>',
        '<p>South Korea EV charging sessions, Oct 2021 - Sep 2022 (Baek, Lee &amp; Kim, Scientific Data 2024)</p>',
        f'<div class="kpi">Sessions (clean)<b>{len(sessions):,}</b></div>',
        f'<div class="kpi">Total energy<b>{sessions.Demand.sum()/1000:,.0f} MWh</b></div>',
        f'<div class="kpi">Chargers<b>{sessions.ChargerID.nunique():,}</b></div>',
        f'<div class="kpi">Best model<b>{best}</b></div>',
        f'<div class="kpi">Best test R²<b>{results.R2.iloc[0]:.3f}</b></div>']
for i, f in enumerate(figs):
    html.append('<div class="card">' + f.to_html(full_html=False, include_plotlyjs=True if i == 0 else False) + '</div>')
html.append('</body></html>')
open('dashboard.html', 'w', encoding='utf-8').write('\n'.join(html))
print('dashboard.html written')
