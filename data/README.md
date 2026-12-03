# Historical benchmark: industrial electricity imports

Forecast the next 24 hourly grid-import increments for one warehouse in Konstanz, Germany. On the March 2017 holdout, the weekly baseline had lower mean pinball loss (1.424128 vs 2.127324 kWh), but its nominal 80% interval covered only 63.31% of outcomes; persistence covered 69.35%. Neither interval attained nominal coverage. These results apply to this site and month.

## Reproduce

From this directory, using Python 3.8+ with no third-party modules:

```sh
python3 benchmark.py
python3 benchmark.py | diff - results.json
```

The benchmark runs offline from `hourly.csv`. To independently rebuild the fixture:

```sh
tmp=$(mktemp -d)
curl -fLsS https://data.open-power-system-data.org/household_data/2020-04-15/household_data_60min_singleindex.csv -o "$tmp/source.csv"
python3 extract.py "$tmp/source.csv" > "$tmp/hourly.csv"
cmp "$tmp/hourly.csv" hourly.csv
```

## Data, changes and license

Source: **Open Power System Data (2020), Household Data, version 2020-04-15**, measurements from the **CoSSMic** project; contributor Adrian Minde (ISC Konstanz). [Dataset and citation](https://data.open-power-system-data.org/household_data/2020-04-15/) · [source metadata and license declaration](https://data.open-power-system-data.org/household_data/2020-04-15/datapackage.json). The data, including the redistributed extract, are licensed under [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/).

Changes: selected `DE_KN_industrial1_grid_import` (grid purchases, not total on-site demand). For source hour label `t`, `grid_import_kwh` is the difference between cumulative readings labeled `t` and `t−1h`. The extractor checks the original file SHA-256, adjacent readings, interpolation markers for this channel, and nonnegative increments. No additional imputation. The 2,160 derived values cover January–March; the first difference uses the preceding December reading.

## Evaluation protocol

- Every midnight UTC, issue all 24 forecasts for hour labels 00–23 UTC. All arithmetic uses offset-aware timestamps and elapsed UTC hours, including the March daylight-saving change. A given UTC hour can move by one local clock hour. Assume hour `t`'s value is available at `t+1h`.
- **Persistence:** use the last available hourly increment for all 24 targets. **Weekly seasonal:** use each target's increment exactly 168 hours earlier.
- January 1–7 supplies lag history. January 8–February 28 supplies 52 signed residuals (actual minus baseline) per lead and model. Add the nearest-rank empirical 10th, 50th and 90th residual percentiles to each baseline forecast; floor at zero.
- Freeze residual quantiles before March 1. Score all 31 March origins (744 targets per model). Prior observed holdout hours may supply lagged inputs to later origins; no holdout errors update the quantiles, and no target-day observations enter its forecasts.
- For quantile `q` and error `e = actual − forecast`, pinball loss is `max(q·e, (q−1)·e)`; lower is better. `results.json` reports each quantile's average, their equally weighted mean, and the fraction within the inclusive 10th–90th interval.
