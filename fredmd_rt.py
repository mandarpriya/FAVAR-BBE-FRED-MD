"""Load the combined real-time FRED-MD database (vintages 1999-08 .. 2025-12).

Long Parquet table, one row per (vintage, date, series):
  vintage      first day of the vintage month (date)
  date         first day of the observation month (date)
  series       harmonised name (current FRED-MD mnemonic)
  series_orig  name as it appears in that vintage's CSV
  value        raw level as published (CLAIMSx in vintages <= 2014-12 multiplied by 1000)
Transform codes are in fredmd_series_table.csv (each code is the same in every vintage).
"""
import numpy as np
import pandas as pd
import pyarrow.parquet as pq

PARQUET = "fredmd_vintages"   # folder holding the four fredmd_vintages_*.parquet files (a single combined file works too)
SERIES_TABLE = "fredmd_series_table.csv"


def tcodes(series_table=SERIES_TABLE):
    return pd.read_csv(series_table, index_col="series")["tcode"].astype(int)


def load_vintage(vintage, path=PARQUET):
    """Raw levels of one vintage ('2008-09') as a wide DataFrame: monthly PeriodIndex x harmonised series."""
    day = pd.Timestamp(f"{vintage}-01").date()
    t = pq.read_table(path, columns=["date", "series", "value"], filters=[("vintage", "=", day)]).to_pandas()
    if t.empty:
        raise ValueError(f"no vintage {vintage} in {path}")
    w = t.pivot(index="date", columns="series", values="value")
    w.index = pd.PeriodIndex(pd.to_datetime(w.index), freq="M")
    w.columns.name = None
    return w.sort_index()


def transform(df, codes):
    """McCracken & Ng (2016) transformations: 1 x, 2 dx, 3 d2x, 4 log x, 5 dlog x, 6 d2log x, 7 d(x_t/x_{t-1}-1)."""
    out = {}
    for c in df.columns:
        x, k = df[c].astype(float), int(codes[c])
        if k in (4, 5, 6):
            x = np.log(x.where(x > 0))
        out[c] = {1: x, 2: x.diff(), 3: x.diff().diff(), 4: x, 5: x.diff(), 6: x.diff().diff(),
                  7: x.pct_change(fill_method=None).diff()}[k]
    return pd.DataFrame(out, index=df.index)


def remove_outliers(df, k=10.0):
    """Set to NaN observations with |x - median| > k * IQR, per series (McCracken & Ng's rule, k = 10)."""
    med, iqr = df.median(), df.quantile(0.75) - df.quantile(0.25)
    return df.mask((df - med).abs() > k * iqr)


def vintage_panel(vintage, path=PARQUET, series_table=SERIES_TABLE, drop_first=2):
    """Transformed, outlier-cleaned panel of one vintage; the first `drop_first` months (lost to differencing) dropped."""
    raw = load_vintage(vintage, path)
    return remove_outliers(transform(raw, tcodes(series_table))).iloc[drop_first:]
