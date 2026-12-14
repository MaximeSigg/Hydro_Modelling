def water_balance(df, tol=1e-9):
    """Water balance checks. Returns the daily error of the full balance (mm/d)."""

    dSWE = df['SWE_modelled(mm)'].diff().fillna(df['SWE_modelled(mm)'].iloc[0])   # SWE is end-of-day
    dS = df['Soil_Storage(mm)'].shift(-1) - df['Soil_Storage(mm)']                # storage is start-of-day
    # the last day has no "next day", so it is left out of the full balance (NaN)

    e1 = df['precipitation(mm/d)'] - df['Snowfall_modelled(mm/d)'] - df['Rainfall_modelled(mm/d)']
    e2 = df['Snowfall_modelled(mm/d)'] - df['Actual_melt(mm/d)'] - dSWE
    e3 = df['Rainfall_modelled(mm/d)'] - df['Evap_icept(mm/d)'] - df['Rain_net(mm/d)']

    # full model
    err = (df['precipitation(mm/d)'] - df['Q_tot_discharge_(mm/d)'] - df['ET_actual(mm/d)']
           - df['Evap_icept(mm/d)'] - dSWE - dS)

    p_total = df['precipitation(mm/d)'].sum()
    print('WATER BALANCE CHECK')
    print(f"  snow partition : max |error| = {e1.abs().max():.2e} mm/d")
    print(f"  snowpack       : max |error| = {e2.abs().max():.2e} mm/d")
    print(f"  interception   : max |error| = {e3.abs().max():.2e} mm/d")
    print(f"  full model     : max |error| = {err.abs().max():.2e} mm/d")
    print(f"                   total error = {err.sum():.2e} mm of {p_total:.0f} mm precipitation")
    print(f"  days over tolerance ({tol:g}): {(err.abs() > tol).sum()} | days with NaN: {err.isna().sum()} (last day)")
    return err