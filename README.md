# FAVAR-BBE-FRED-MD

A replication of the factor-augmented VAR of **Bernanke, Boivin & Eliasz (2005)** in Python, using the
**FRED-MD** monthly database (McCracken & Ng 2016). The data come from
[fredmd-realtime](https://github.com/mandarpriya/fredmd-realtime), a package with every FRED-MD vintage since
1999-08; the replication uses vintage 2025-12.

## Contents

| File | What it is |
|---|---|
| `01_explore.ipynb` | Setup check: loads one vintage as a transformed panel |
| `02_factors.ipynb` | Step 1: principal-component factors, number of factors (scree, Bai–Ng), interpretation |
| `03_favar.ipynb` | Step 2: BBE identification (slow/fast series), VAR(13) on [F, FFR], impulse responses to a 25 bp funds-rate shock with bootstrap bands |
| `factors_pc_bbe_sample.csv`, `panel_std_bbe_sample.parquet` | Outputs of notebook 02 |
| `favar_factors_K3.csv`, `favar_irf_K3.csv` | Outputs of notebook 03 (identified factors; responses with 90 % bands) |

## Setup

```bash
python3.14 -m venv .venv          # Python 3.12+ works too
source .venv/bin/activate
pip install -r requirements.txt   # includes fredmd-realtime from GitHub
```

Then open the notebooks in VS Code or Jupyter with the `.venv` kernel and run them in order.

## Data

All data come from the [fredmd-realtime](https://github.com/mandarpriya/fredmd-realtime) package (installed by
`requirements.txt`): every monthly FRED-MD vintage since 1999-08, harmonised across vintages, with the loader the
notebooks use (`load_vintage`, `transform`, `remove_outliers`, `vintage_panel`, `tcodes`). See its README for what
was harmonised and how to rebuild or update the database.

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

## Data source

FRED-MD is published by the Federal Reserve Bank of St. Louis. Some series come from third-party sources (for
example Moody's, S&P and the ISM) with their own terms of use; see the FRED-MD page.
