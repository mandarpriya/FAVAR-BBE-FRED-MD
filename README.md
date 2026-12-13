# FAVAR-BBE-FRED-MD

A replication of the factor-augmented VAR of **Bernanke, Boivin & Eliasz (2005)** in Python, using the
**FRED-MD** monthly database (McCracken & Ng 2016) and a combined real-time database of every FRED-MD vintage
from 1999-08 to 2025-12.

## Contents

| File | What it is |
|---|---|
| `01_explore.ipynb` | Setup check: loads one vintage as a transformed panel |
| `02_factors.ipynb` | Step 1: principal-component factors, number of factors (scree, Bai–Ng), interpretation |
| `03_favar.ipynb` | Step 2: BBE identification (slow/fast series), VAR(13) on [F, FFR], impulse responses to a 25 bp funds-rate shock with bootstrap bands |
| `fredmd_rt.py` | Loader: `load_vintage`, `transform` (FRED-MD tcodes), `remove_outliers`, `vintage_panel` |
| `build_fredmd_vintages.py` | Rebuilds the vintage database from the raw FRED-MD vintage CSVs |
| `fredmd_vintages/` | The vintage database: long Parquet table (vintage, date, series, series_orig, value), 317 vintages, 25.4 M rows |
| `fredmd_series_table.csv` | Every harmonised series: tcode, vintages present, renamed predecessors, notes on breaks |
| `fredmd_vintage_summary.csv` | One row per vintage: number of series, first and last observation |
| `factors_pc_bbe_sample.csv`, `panel_std_bbe_sample.parquet` | Outputs of notebook 02 |
| `favar_factors_K3.csv`, `favar_irf_K3.csv` | Outputs of notebook 03 (identified factors; responses with 90 % bands) |

## Setup

```bash
python3.14 -m venv .venv          # Python 3.12+ works too
source .venv/bin/activate
pip install -r requirements.txt
```

Then open the notebooks in VS Code or Jupyter with the `.venv` kernel and run them in order.

## The vintage database

Each FRED-MD vintage keeps its full history from 1959, so the database lets you rebuild exactly what was known at
any month since 1999-08:

```python
import fredmd_rt
raw = fredmd_rt.load_vintage("2008-09")     # levels as published in September 2008
X   = fredmd_rt.vintage_panel("2008-09")    # transformed by tcode, outliers removed
```

Harmonisation across vintages: series that FRED-MD renamed carry their current name (`series_orig` keeps the
published one; e.g. PPIFGS → WPSFD49207, AMBSL → BOGMBASE, VXOCLSx → VIXCLSx), and CLAIMSx in the historical
vintages (published in thousands) is multiplied by 1000. All other values are as published. Level breaks across
vintages (base-year changes, AMBSL in billions vs BOGMBASE in millions, VXO vs VIX) are listed in
`fredmd_series_table.csv`; they cancel once series are transformed within a vintage.

To rebuild the database from the downloads on the
[FRED-MD page](https://research.stlouisfed.org/econ/mccracken/fred-databases/):

```bash
python build_fredmd_vintages.py --historical "path/to/Historical FRED-MD Vintages Final" \
                                --realtime  "path/to/Historical vintages of FRED-MD 2015-01 to 2025-12"
```

## Replication choices

* Sample 1959:03–2001:08 (BBE: 1959:01–2001:08; two months lost to differencing), vintage 2025-12.
* FRED-MD transformations, except: prices, wages and money in first differences of logs (as in BBE), interest
  rates in levels.
* Outliers (more than 10 interquartile ranges from the median) set to missing; series with more than 10 % missing in
  the sample dropped; remaining gaps filled by EM.
* Slow-moving series: FRED-MD's output & income, labour market and price groups plus real consumption and sales.
  This mapping follows BBE's principle and is a choice to test.
* K = 3 factors, 13 lags, funds rate ordered last; bands from a residual bootstrap of the VAR that treats the
  factors as data.

## References

* Bernanke, B. S., Boivin, J. & Eliasz, P. (2005). Measuring the effects of monetary policy: a factor-augmented
  vector autoregressive (FAVAR) approach. *Quarterly Journal of Economics* 120(1), 387–422.
* McCracken, M. W. & Ng, S. (2016). FRED-MD: A monthly database for macroeconomic research. *Journal of Business &
  Economic Statistics* 34(4), 574–589.
* Bai, J. & Ng, S. (2002). Determining the number of factors in approximate factor models. *Econometrica* 70(1),
  191–221.

## Data

The vintage files are from FRED-MD, published by the Federal Reserve Bank of St. Louis. Some series come from
third-party sources (for example Moody's, S&P and the ISM) with their own terms of use; see the FRED-MD page.
