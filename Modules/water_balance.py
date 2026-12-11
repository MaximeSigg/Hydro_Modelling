import pandas as pd


def water_balance(df, tol=1e-6):
    """Prints the water balance checks. Returns the implied actual ET (mm/d)."""

    dSWE = df['SWE_modelled(mm)'].diff().fillna(df['SWE_modelled(mm)'].iloc[0])
    dS = df['Soil_Storage(mm)'].diff().fillna(df['Soil_Storage(mm)'].iloc[0])

    # snow module: partition and snowpack
    e1 = df['precipitation(mm/d)'] - df['Snowfall_modelled(mm/d)'] - df['Rainfall_modelled(mm/d)']
    e2 = df['Snowfall_modelled(mm/d)'] - df['Actual_melt(mm/d)'] - dSWE

    # interception
    e3 = df['Rainfall_modelled(mm/d)'] - df['Evap_icept(mm/d)'] - df['Rain_net(mm/d)']

    # discharge components
    e4 = df['Q_tot_discharge_(mm/d)'] - df['Q_base(mm/d)'] - df['Q_overflow(mm/d)']

    # whole model: the ET that the balance implies must be plausible
    et = (df['precipitation(mm/d)'] - df['Q_tot_discharge_(mm/d)']
          - df['Evap_icept(mm/d)'] - dSWE - dS)
    too_low = (et < -tol).sum()                                          # water created
    too_high = ((et - df['PET_transpiration(mm/d)']) > tol).sum()        # more than the PET

    print('WATER BALANCE CHECK')
    print(f"  snow partition : max |error| = {e1.abs().max():.2e} mm/d")
    print(f"  snowpack       : max |error| = {e2.abs().max():.2e} mm/d, total = {e2.sum():.1f} mm")
    print(f"  interception   : max |error| = {e3.abs().max():.2e} mm/d")
    print(f"  Q_tot = Q_base + Q_overflow : max |error| = {e4.abs().max():.2e} mm/d")
    print(f"  implied ET     : mean = {et.mean():.2f} mm/d, min = {et.min():.3f}, max = {et.max():.2f}")
    print(f"  days with implied ET < 0           : {too_low}")
    print(f"  days with implied ET > PET_transp. : {too_high}")
    print(f"  days with NaN                      : {et.isna().sum()}")
    return et