'''
--------------------------------------------------------------------
                        GROUP EXERCISE 4
             MAIN SCRIPT: Parameter estimation for Kander - Hondrich Catchment
 Authors: Antonia Schibbe, Jordi Fornés Mengual, Maxime Siggen
-------------------------------------------------------------------
 Description: For this exercise we estimate the parameters of the lumped daily model
 for the Kander - Hondrich catchment (CAMELS-CH ID 2469), which consists of a snow,
 an interception, storage and discharge module. We do the evaluation of the parameters
 based on different statistical parameters such as NSE. nash-log, bias and KGE.

 The statistical assessment is done for a calibration and a validation period. All parameters
 are calibrated at once (first the snow module parameters, and then the discharge parameters
 from the flowerpot model k and Smax). For this reason, there is a dedicated script for studying
 the individual influence of each parameter - sensitivity.py
-------------------------------------------------------------------
'''

import sys
from pathlib import Path
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import numpy as np

ROOT = Path(__file__).resolve().parent.parent      # .../Hydro_Modelling
sys.path.append(str(ROOT))

# Our model modules
from Modules.cal_val_g4 import calibration_module_g4
from Modules.snow_module import snow_module
from Modules.interception_module import interception_module
from Modules.storage_module1 import storage_module                   #called storage_module1 (WITH THE 1)
from Modules.discharge_module import discharge_module
from Modules.calibration_module import calibration_module
from Modules.water_balance import water_balance      # better: put this import at the top of the script



#Load CAMELS observed and simulated data
catchment_obs = pd.read_csv(ROOT / 'Datasets' / 'CAMELS_CH_obs_based_2469.csv')
catchment_sim = pd.read_csv(ROOT / 'Datasets' / 'CAMELS_CH_sim_based_2469.csv')


#### TUNNABLE PARAMS

# ---- Periods (change here) ----
CAL_START = '1983-01-01'      # 1981+1982 = spin-up
CAL_END = '2009-12-31'
VAL_START = '2010-01-01'


# ---- Step 1: snow parameters (mean of NSE and KGE of SWE, calibration period) ----
mp_list = [1, 1.5, 2, 3]  # mp < 1: unrealistically wide transition
Tpbase_list = [-0.5, 0, 0.5, 1, 1.5, 2, 2.5]
mf_list = [1, 2, 3, 4, 5, 6, 7]  # literature range
T_T_list = [-2, -1, 0, 1, 2]

k_list = [0.01, 0.02, 0.03, 0.05, 0.075, 0.1, 0.15, 0.2, 0.3]
Smax_list = [50, 100, 200, 300, 500, 750, 1000]


best_snow, best_k, best_Smax = calibration_module_g4(CAL_START, CAL_END, VAL_START,
                                                  mp_list, Tpbase_list,mf_list, T_T_list,
                                                  k_list, Smax_list,
                                                  catchment_obs, catchment_sim)


#Apply the different modules: CHOOSE BEST AND WORST CASE OF OUR MODEL

#1 Snow/rain separation module
df_snow_rain = snow_module(catchment_obs, Tpbase=best_snow['Tpbase'], mp=best_snow['mp'], mf=best_snow['mf'], T_T=best_snow['T_T'])
#2 Interception of rain
df_snow_rain_intercept = interception_module(df_snow_rain, catchment_sim, Icept_threshold=1)
#3 Storage module: evolution of storage, includes the linear flowerpot for the discharge.
df_storage = storage_module(df_snow_rain_intercept, k=best_k, Smax=best_Smax, initial_storage=0)
#4 Discharge module: adds discharge + overflow
df_discharge = discharge_module(df_storage)

closed_balance = water_balance(df_discharge)

### Plots
#Creating the plots discharge observed vs modelled and precipitation inverted

df_discharge['date'] = pd.to_datetime(df_discharge['date'])
df = df_discharge.set_index('date').sort_index()

# Find best and worst periods

window = pd.Timedelta(days=30)       # <-- length of the period
step = pd.Timedelta(days=1)          # <-- step of the search

results = []

start = df.index.min()               # to skip the spin-up, use: start = pd.Timestamp(CAL_START)

while start + window <= df.index.max():

    end = start + window
    d = df.loc[start:end]

    obs = d['discharge_spec(mm/d)']
    mod = d['Q_tot_discharge_(mm/d)']

    valid = obs.notna() & mod.notna()
    obs = obs[valid]
    mod = mod[valid]

    if len(obs) > 0.75 * window.days:          # at least 75% of the days with data

        denominator = sum((obs - obs.mean())**2)

        if denominator > 0:
            nse = 1 - sum((obs - mod)**2) / denominator
            results.append((nse, start, end))

    start = start + step

# Find best and worst periods
best = max(results, key=lambda x: x[0])
worst = min(results, key=lambda x: x[0])

print("Best period:", best)
print("Worst period:", worst)

# Use these periods for plotting
periods = [
    (best[1], best[2]),
    (worst[1], worst[2])
]
pmax = max(df.loc[a:b, 'precipitation(mm/d)'].max() for a, b in periods)


for a, b in periods:
    d = df.loc[a:b]
    fig, ax = plt.subplots(figsize=(9, 4))

    # --- Bottom Plot: Observed vs Modelled Discharge ---
    ax.plot(d.index, d['discharge_spec(mm/d)'], color='k')
    ax.plot(d.index, d['Q_tot_discharge_(mm/d)'], color='tab:red')
    ax.set_ylabel('Discharge [mm/d]')
    ax.grid(True, linestyle=':', alpha=0.6)
    # Format date axis to show Year-Month
    ax.xaxis.set_major_locator(mdates.AutoDateLocator(maxticks=7))
    ax.xaxis.set_major_formatter(mdates.DateFormatter('%d %b'))
    # --- Top Plot: Inverted Precipitation ---
    axp = ax.twinx()
    axp.bar(d.index, d['precipitation(mm/d)'], color='tab:blue', width=1.0)
    ax.set_title(f'{a:%Y-%m-%d} to {b:%Y-%m-%d}', fontsize=10)
    axp.set_ylim(pmax * 3, 0)
    axp.set_ylabel('Precip [mm/d]')

    handles = [plt.Line2D([], [], color='k'),
               plt.Line2D([], [], color='tab:red'),
               plt.Rectangle((0, 0), 1, 1, color='tab:blue')]
    fig.legend(handles, ['Observed discharge', 'Modelled discharge', 'Precipitation'],
               loc='lower center', ncol=3, frameon=False)
    fig.tight_layout(rect=(0, 0.07, 1, 1))

plt.show()


## Here you can choose any period from our model simulation

PERIODS = [
    ('Good Fit',   '2014-04-05', '2014-05-03'),     # <-- placeholder dates, change them
    ('Bad fit',     '2005-05-01', '2005-05-31'),     # <-- placeholder dates, change them
]



def nse_fn(o, m):
    return 1 - ((o - m) ** 2).sum() / ((o - o.mean()) ** 2).sum()

def kge_fn(o, m):
    r = np.corrcoef(o, m)[0, 1]
    alpha = m.std() / o.std()
    beta = m.mean() / o.mean()
    return 1 - np.sqrt((r - 1) ** 2 + (alpha - 1) ** 2 + (beta - 1) ** 2)


my_periods = [(label, pd.Timestamp(a), pd.Timestamp(b)) for label, a, b in PERIODS]
pmax_my = max(df.loc[a:b, 'precipitation(mm/d)'].max() for _, a, b in my_periods)

for label, a, b in my_periods:
    d = df.loc[a:b]

    o, m = d['discharge_spec(mm/d)'], d['Q_tot_discharge_(mm/d)']
    ok = o.notna() & m.notna()
    nse_p, kge_p = nse_fn(o[ok], m[ok]), kge_fn(o[ok], m[ok])
    print(f'{label}: {a:%Y-%m-%d} to {b:%Y-%m-%d} | NSE = {nse_p:.2f} | KGE = {kge_p:.2f}')

    fig, ax = plt.subplots(figsize=(9, 4))

    # --- Bottom Plot: Observed vs Modelled Discharge ---
    ax.plot(d.index, d['discharge_spec(mm/d)'], color='k')
    ax.plot(d.index, d['Q_tot_discharge_(mm/d)'], color='tab:red')
    ax.set_ylabel('Discharge [mm/d]')
    ax.grid(True, linestyle=':', alpha=0.6)
    ax.xaxis.set_major_locator(mdates.AutoDateLocator(maxticks=7))
    ax.xaxis.set_major_formatter(mdates.DateFormatter('%d %b'))

    # --- Top Plot: Inverted Precipitation ---
    axp = ax.twinx()
    axp.bar(d.index, d['precipitation(mm/d)'], color='tab:blue', width=1.0)
    axp.set_ylim(pmax_my * 3, 0)
    axp.set_ylabel('Precip [mm/d]')

    ax.set_title(f'{label}: {a:%Y-%m-%d} to {b:%Y-%m-%d}\nNSE = {nse_p:.2f}   |   KGE = {kge_p:.2f}',
                 fontsize=10)

    handles = [plt.Line2D([], [], color='k'),
               plt.Line2D([], [], color='tab:red'),
               plt.Rectangle((0, 0), 1, 1, color='tab:blue')]
    fig.legend(handles, ['Observed discharge', 'Modelled discharge', 'Precipitation'],
               loc='lower center', ncol=3, frameon=False)
    fig.tight_layout(rect=(0, 0.07, 1, 1))

plt.show()


##################################### NEW PLOTS TO SHOW WATER BALANCE
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates

def plot_balance_closure(df, start, end, freq='MS'):
    """Inputs above zero, outputs below zero, storage changes included.
    freq: 'MS' = monthly bars, 'W' = weekly bars."""
    d = df.copy()
    if 'date' in d.columns:
        d['date'] = pd.to_datetime(d['date'])
        d = d.set_index('date')
    d = d.sort_index()

    d['dSWE'] = d['SWE_modelled(mm)'].diff().fillna(d['SWE_modelled(mm)'].iloc[0])   # SWE is end-of-day
    d['dS'] = d['Soil_Storage(mm)'].shift(-1) - d['Soil_Storage(mm)']                # storage is start-of-day
    d = d.iloc[:-1].loc[start:end]                                                   # last day has no next-day storage
    d['out'] = d['Q_tot_discharge_(mm/d)'] + d['ET_actual(mm/d)'] + d['Evap_icept(mm/d)']

    m = d[['precipitation(mm/d)', 'Q_tot_discharge_(mm/d)', 'ET_actual(mm/d)',
           'Evap_icept(mm/d)', 'dSWE', 'dS']].resample(freq).sum()
    width = 25 if freq.startswith('M') else 6

    # positive side: inputs and storage release; negative side: outputs and storage gain
    pos = {'Precipitation': (m['precipitation(mm/d)'], 'steelblue'),
           'Snowpack release': ((-m['dSWE']).clip(lower=0), 'plum'),
           'Soil storage release': ((-m['dS']).clip(lower=0), 'sandybrown')}
    neg = {'Discharge': (-m['Q_tot_discharge_(mm/d)'], 'lightblue'),
           'Soil evapotranspiration': (-m['ET_actual(mm/d)'], 'forestgreen'),
           'Interception evaporation': (-m['Evap_icept(mm/d)'], 'yellowgreen'),
           'Snowpack gain': (-(m['dSWE'].clip(lower=0)), 'mediumpurple'),
           'Soil storage gain': (-(m['dS'].clip(lower=0)), 'saddlebrown')}
    net = sum(v for v, _ in pos.values()) + sum(v for v, _ in neg.values())

    fig, (ax, axc) = plt.subplots(2, 1, figsize=(14, 9), gridspec_kw={'height_ratios': [3, 1.6]})

    bottom = np.zeros(len(m))
    for name, (v, c) in pos.items():
        ax.bar(m.index, v, width=width, bottom=bottom, color=c, label=name)
        bottom = bottom + v.values
    bottom = np.zeros(len(m))
    for name, (v, c) in neg.items():
        ax.bar(m.index, v, width=width, bottom=bottom, color=c, label=name)
        bottom = bottom + v.values
    ax.plot(m.index, net, 'ko', ms=6, label='Net (inputs − outputs)')
    ax.axhline(0, color='k', lw=1)
    ax.set_ylabel('Water [mm per ' + ('month' if freq.startswith('M') else 'week') + ']')
    ax.set_title(f'Water balance, {pd.Timestamp(start):%Y-%m-%d} to {pd.Timestamp(end):%Y-%m-%d}: '
                 f'max |net| = {net.abs().max():.1e} mm')
    ax.legend(loc='upper left', bbox_to_anchor=(1.01, 1.0), frameon=False)
    ax.grid(True, axis='y', linestyle=':', alpha=0.5)
    ax.xaxis.set_major_locator(mdates.AutoDateLocator(maxticks=12))
    ax.xaxis.set_major_formatter(mdates.DateFormatter('%b %Y'))

    # cumulative: what the balance says is stored vs. what the model stores
    left = (d['precipitation(mm/d)'] - d['out']).cumsum()
    stored = (d['dSWE'] + d['dS']).cumsum()
    axc.plot(d.index, left, color='tab:blue', lw=4, alpha=0.5, label='Precipitation − outputs')
    axc.plot(d.index, stored, color='k', lw=1.5, ls='--', label='Change in storage (snowpack + soil)')
    axc.axhline(0, color='gray', lw=0.8)
    axc.set_ylabel('Cumulative water [mm]')
    axc.set_title('Cumulative: water that should remain vs. water the model stores')
    axc.legend(loc='upper left')
    axc.grid(True, linestyle=':', alpha=0.5)
    axc.xaxis.set_major_locator(mdates.AutoDateLocator(maxticks=12))
    axc.xaxis.set_major_formatter(mdates.DateFormatter('%b %Y'))

    fig.tight_layout()
    return fig

fig = plot_balance_closure(df, '2000-10-01', '2001-09-30')            # one hydrological year, monthly bars
fig = plot_balance_closure(df, '2000-10-01', '2001-09-30', freq='W')  # weekly bars
plt.show()



import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation, PillowWriter

def animate_balance(df, start, end, mode='daily', step=1, fps=10, filename='water_balance.gif'):
    """Animated water balance: one bar per term, plus a 'Balance' bar that should stay at 0.
    mode: 'daily' (values of each day) or 'cumulative' (running totals from the start).
    step: use every n-th day as a frame (2 or 3 makes the file smaller)."""
    d = df.copy()
    if 'date' in d.columns:
        d['date'] = pd.to_datetime(d['date'])
        d = d.set_index('date')
    d = d.sort_index()
    d['dSWE'] = d['SWE_modelled(mm)'].diff().fillna(d['SWE_modelled(mm)'].iloc[0])   # SWE is end-of-day
    d['dS'] = d['Soil_Storage(mm)'].shift(-1) - d['Soil_Storage(mm)']                # storage is start-of-day
    d = d.iloc[:-1].loc[start:end]

    # inputs positive, outputs negative; storage gain counts as negative, release as positive
    terms = pd.DataFrame({
        'Precipitation': d['precipitation(mm/d)'],
        'Discharge': -d['Q_tot_discharge_(mm/d)'],
        'Soil ET': -d['ET_actual(mm/d)'],
        'Interception\nevaporation': -d['Evap_icept(mm/d)'],
        'Snowpack\nchange': -d['dSWE'],
        'Soil storage\nchange': -d['dS']})
    terms['BALANCE'] = terms.sum(axis=1)
    vals = terms.cumsum() if mode == 'cumulative' else terms

    colors = ['steelblue', 'lightblue', 'forestgreen', 'yellowgreen', 'mediumpurple', 'saddlebrown', 'black']
    unit = 'mm' if mode == 'cumulative' else 'mm/d'
    lim = vals.drop(columns='BALANCE')
    ylo, yhi = lim.min().min(), lim.max().max()
    pad = 0.12 * (yhi - ylo)

    fig, ax = plt.subplots(figsize=(10, 6))
    bars = ax.bar(range(len(terms.columns)), np.zeros(len(terms.columns)), color=colors, width=0.65)
    labels = [ax.text(i, 0, '', ha='center', fontsize=10) for i in range(len(terms.columns))]
    ax.axhline(0, color='k', lw=1)
    ax.set_xticks(range(len(terms.columns)))
    ax.set_xticklabels(terms.columns)
    ax.set_ylim(ylo - pad, yhi + pad)
    ax.set_ylabel(f'Water [{unit}]')
    ax.grid(True, axis='y', linestyle=':', alpha=0.5)
    ax.text(0.01, 0.97, 'INPUT', transform=ax.transAxes, va='top', color='steelblue', fontweight='bold')
    ax.text(0.01, 0.03, 'OUTPUT / STORAGE GAIN', transform=ax.transAxes, va='bottom', fontweight='bold')
    title = ax.set_title('')

    frames = list(range(0, len(vals), step))

    def update(i):
        row = vals.iloc[i]
        for b, lab, v in zip(bars, labels, row.values):
            b.set_height(v)
            lab.set_y(v + (0.02 if v >= 0 else -0.05) * (yhi - ylo))
            lab.set_text(f'{v:.1f}' if abs(v) > 1e-6 else '0.0')
        labels[-1].set_text(f'{row.values[-1]:.1e}')
        title.set_text(f'{"Cumulative" if mode == "cumulative" else "Daily"} water balance: {vals.index[i]:%Y-%m-%d}')
        return list(bars) + labels + [title]

    anim = FuncAnimation(fig, update, frames=frames, interval=1000 / fps, blit=False)
    if filename:
        anim.save(filename, writer=PillowWriter(fps=fps))
    return anim, update, fig

anim, update, fig = animate_balance(df, '2000-10-01', '2001-09-30', mode='cumulative', step=2, fps=12)
plt.show()      # optional: shows the animation in a window; the GIF is already saved