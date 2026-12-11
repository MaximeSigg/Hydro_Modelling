import sys
from pathlib import Path

import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.append(str(ROOT))

import pandas as pd

# Import model modules
from Modules.snow_module_elevation_gr5 import snow_module_elevation
from Modules.interception_module import interception_module
from Modules.storage_module1 import storage_module
from Modules.discharge_module import discharge_module

# Load CAMELS data
catchment_obs = pd.read_csv(ROOT / 'Datasets' / 'CAMELS_CH_obs_based_2469.csv')
catchment_sim = pd.read_csv(ROOT / 'Datasets' / 'CAMELS_CH_sim_based_2469.csv')

# Previously calibrated parameters
best_snow = {
    'mp': 3,
    'Tpbase': 2,
    'mf': 6,
    'T_T': 2
}

best_k = 0.075
best_Smax = 1000

# Run the model (no calibration)
df = snow_module_elevation(catchment_obs, **best_snow)
df = interception_module(df, catchment_sim)
df = storage_module(df, k=best_k, Smax=best_Smax, initial_storage=0)
df = discharge_module(df)

df['date'] = pd.to_datetime(df['date'])

#%% Water balance

df['total_storage'] = (
    df['SWE_modelled(mm)'] + df['Soil_Storage(mm)']
)

df['delta_storage'] = df['total_storage'].diff()

df['Water_balance_residual'] = (
    df['precipitation(mm/d)']
    - df['Q_tot_discharge_(mm/d)']
    - df['Evap_icept(mm/d)']
    - df['ET_actual(mm/d)']
    - df['delta_storage']
)

print(
    "Annualised mean water balance residual:",
    df['Water_balance_residual'].mean() * 365,
    "mm/year"
)

# Monthly average daily residual
monthly_WB = df.groupby(
    df['date'].dt.month
)['Water_balance_residual'].mean()

print(monthly_WB)
