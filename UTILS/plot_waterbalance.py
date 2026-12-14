import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation, PillowWriter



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
