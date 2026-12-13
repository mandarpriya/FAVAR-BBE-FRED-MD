"""Build the combined real-time FRED-MD database from the monthly vintage CSVs.

Inputs (download from the FRED-MD page of the St. Louis Fed):
  * historical vintages 1999-08 .. 2014-12  (folder of YYYY-MM.csv files)
  * real-time vintages  2015-01 .. latest   (folder of YYYY-MM.csv / FRED-MD_YYYYmMM.csv files)

Outputs (default: next to this script):
  fredmd_vintages/fredmd_vintages_<from>_<to>.parquet   long table: vintage, date, series, series_orig, value
  fredmd_series_table.csv                               harmonised series: tcode, vintages present, renames, notes
  fredmd_vintage_summary.csv                            one row per vintage: series count, first/last date

Harmonisation:
  * series renamed by FRED-MD over time get their current name (series_orig keeps the published one);
  * CLAIMSx in the historical vintages (thousands) is multiplied by 1000 to match the real-time vintages.
Values are otherwise exactly as published; each vintage keeps its full history from 1959.

Usage:
  python build_fredmd_vintages.py --historical "~/Downloads/Historical FRED-MD Vintages Final" \
                                  --realtime  "~/Downloads/Historical vintages of FRED-MD 2015-01 to 2025-12"
"""
import argparse
import re
from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

RENAME = {
    "PPIFGS": "WPSFD49207", "PPIFCG": "WPSFD49502", "PPIITM": "WPSID61", "PPICRM": "WPSID62",
    "AMBSL": "BOGMBASE", "TWEXMMTH": "TWEXAFEGSMTHx", "VXOCLSx": "VIXCLSx",
    "CUUR0000SAD": "CUSR0000SAD", "CUUR0000SA0L2": "CUSR0000SA0L2",
}

NOTES = {
    "CLAIMSx": "Vintages <=2014-12 were in thousands of claims: multiplied by 1000 here. Slightly different source series before 2015-01; NSA by mistake in vintages 2015-01..2015-07; simple weekly average from 2017-04.",
    "WPSFD49207": "Was PPIFGS up to vintage 2016-02 (BLS discontinued).",
    "WPSFD49502": "Was PPIFCG up to vintage 2016-02.",
    "WPSID61": "Was PPIITM up to vintage 2016-02.",
    "WPSID62": "Was PPICRM up to vintage 2016-02.",
    "BOGMBASE": "Was AMBSL (billions) up to vintage 2019-12; BOGMBASE is in millions, so levels jump ~1000x across vintages.",
    "TWEXAFEGSMTHx": "Was TWEXMMTH (different index and base) up to vintage 2020-03.",
    "VIXCLSx": "Was VXOCLSx (VXO spliced with Bloom's synthetic series) up to vintage 2021-11; VIX from 2021-12.",
    "CUSR0000SAD": "Vintages 2015-01..2017-03 hold the NSA series CUUR0000SAD by mistake.",
    "CUSR0000SA0L2": "Vintages 2015-01..2017-03 hold the NSA series CUUR0000SA0L2 by mistake.",
    "HWI": "Only from vintage 2015-01; redefined (JOLTS vacancies) from vintage 2017-09.",
    "HWIURATIO": "Only from vintage 2015-01; redefined from vintage 2017-09.",
    "S&P: indust": "Historical vintages only; removed from every real-time vintage.",
    "MZMSL": "Discontinued; last vintage 2021-07.",
    "UMCSENTx": "Latest value withheld from vintage 2016-01.",
    **{s: "ISM series: only vintages 2015-01..2016-05." for s in
       ["NAPM", "NAPMEI", "NAPMII", "NAPMNOI", "NAPMPI", "NAPMPRI", "NAPMSDI"]},
}

PARTS = [("1999-08", "2005-12"), ("2006-01", "2012-12"), ("2013-01", "2019-12"), ("2020-01", "2099-12")]
FILE_PATTERN = re.compile(r"(\d{4})[-m](\d{2})\.csv$")

SCHEMA = pa.schema([("vintage", pa.date32()), ("date", pa.date32()), ("series", pa.string()),
                    ("series_orig", pa.string()), ("value", pa.float64())])


def list_vintages(folder, historical):
    out = []
    for f in Path(folder).expanduser().iterdir():
        m = FILE_PATTERN.search(f.name)
        if m:
            out.append((f"{m.group(1)}-{m.group(2)}", f, historical))
    return out


def read_vintage(path):
    raw = pd.read_csv(path, skipinitialspace=True, dtype=str)
    raw.columns = [c.strip() for c in raw.columns]
    raw = raw.loc[:, ~raw.columns.str.startswith("Unnamed")]
    first = raw.columns[0]
    is_tc = raw[first].astype(str).str.contains("Transform", case=False, na=False)
    tcodes = pd.to_numeric(raw.loc[is_tc].iloc[0, 1:], errors="coerce")
    dat = raw.loc[~is_tc]
    dat = dat[dat[first].notna() & (dat[first].str.strip() != "")]
    vals = dat.iloc[:, 1:].apply(pd.to_numeric, errors="coerce")
    vals.index = pd.to_datetime(dat[first].str.strip(), format="mixed")
    return vals, tcodes


def part_name(lo, hi):
    return f"fredmd_vintages_{lo.replace('-', 'm')}_{hi.replace('-', 'm')}.parquet"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--historical", required=True, help="folder with the 1999-08..2014-12 vintage CSVs")
    ap.add_argument("--realtime", required=True, help="folder with the 2015-01.. vintage CSVs")
    ap.add_argument("--out", default=str(Path(__file__).resolve().parent), help="output folder (default: this script's folder)")
    args = ap.parse_args()

    files = sorted(list_vintages(args.historical, True) + list_vintages(args.realtime, False))
    vintages = [v for v, _, _ in files]
    if len(set(vintages)) != len(vintages):
        raise SystemExit("duplicate vintages found")
    missing = sorted(set(pd.period_range(vintages[0], vintages[-1], freq="M").astype(str)) - set(vintages))
    print(f"{len(files)} vintages, {vintages[0]} .. {vintages[-1]}; missing months: {missing or 'none'}")

    out = Path(args.out).expanduser()
    (out / "fredmd_vintages").mkdir(parents=True, exist_ok=True)
    writers, tc_rows, meta, nrows = {}, [], [], 0
    for v, path, historical in files:
        vals, tc = read_vintage(path)
        if historical and "CLAIMSx" in vals:
            vals["CLAIMSx"] = vals["CLAIMSx"] * 1000.0
        s = vals.stack().rename("value").reset_index()
        s.columns = ["date", "series_orig", "value"]
        s["series"] = s["series_orig"].map(lambda x: RENAME.get(x, x))
        if s.duplicated(["date", "series"]).any():
            raise SystemExit(f"vintage {v}: two published names map to one harmonised name")
        s["vintage"] = pd.Timestamp(v + "-01")
        s = s.sort_values(["series", "date"])[["vintage", "date", "series", "series_orig", "value"]]

        lo, hi = next((lo, hi) for lo, hi in PARTS if lo <= v <= hi)
        if lo not in writers:
            last = max(x for x in vintages if lo <= x <= hi)
            writers[lo] = pq.ParquetWriter(out / "fredmd_vintages" / part_name(lo, last), SCHEMA,
                                           compression="zstd", compression_level=9,
                                           use_dictionary=["series", "series_orig"])
        writers[lo].write_table(pa.Table.from_pandas(s, schema=SCHEMA, preserve_index=False))
        nrows += len(s)
        tc_rows += [(v, k, RENAME.get(k, k), t) for k, t in tc.items()]
        meta.append(dict(vintage=v, folder="historical" if historical else "realtime", n_series=vals.shape[1],
                         first_date=vals.index.min().strftime("%Y-%m"), last_date=vals.index.max().strftime("%Y-%m"),
                         n_dates=len(vals)))
    for w in writers.values():
        w.close()

    tcl = pd.DataFrame(tc_rows, columns=["vintage", "series_orig", "series", "tcode"])
    if tcl.groupby("series")["tcode"].nunique().max() > 1:
        print("warning: some series change tcode across vintages")
    table = tcl.groupby("series").agg(tcode=("tcode", "first"), n_vintages=("vintage", "count"),
                                      first_vintage=("vintage", "min"), last_vintage=("vintage", "max"),
                                      original_names=("series_orig", lambda x: ";".join(sorted(set(x)))))
    table["in_all_vintages"] = table["n_vintages"] == len(files)
    table["note"] = table.index.map(lambda s: NOTES.get(s, ""))
    table.reset_index().to_csv(out / "fredmd_series_table.csv", index=False)
    pd.DataFrame(meta).to_csv(out / "fredmd_vintage_summary.csv", index=False)
    print(f"rows: {nrows:,} | series: {len(table)} | written to {out}")


if __name__ == "__main__":
    main()
