# Does rolling skill weighting improve a simple quantile pool?

On **10,439 paired hourly targets** across 10 scorable German sites in May–June 2016, the weighted pool had lower average pinball loss than the uniform pool at seven sites, tied at one and was worse at two. Only **four** paired 95% block intervals for that difference lay strictly below zero. One of those four sites has a particularly questionable repeating meter pattern. This is mixed evidence for adding weights to an already competitive uniform pool.

## Run and provenance

From this directory, Python 3.8+ standard library:

```sh
python3 -B benchmark.py | diff - results.json
```

To rebuild the offline fixture from the original release:

```sh
tmp=$(mktemp -d)
curl -fLsS https://data.open-power-system-data.org/household_data/2020-04-15/household_data_60min_singleindex.csv -o "$tmp/source.csv"
python3 extract.py "$tmp/source.csv" | cmp - hourly.csv
```

Data: **Open Power System Data (2020), Household Data, 2020-04-15**, from CoSSMic, contributor Adrian Minde, ISC Konstanz. [Release](https://data.open-power-system-data.org/household_data/2020-04-15/) · [metadata and license declaration](https://data.open-power-system-data.org/household_data/2020-04-15/datapackage.json). The data and redistributed fixture are licensed [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Changes: extracted all grid-import channels over January–June 2016, differenced consecutive hourly cumulative kWh readings, omitted missing, flagged, nonfinite or negative increments. Blank cells are unavailable, never zero-filled. The target is imported energy, not behind-the-meter consumption or regional demand.

[`PROTOCOL.md`](PROTOCOL.md) was frozen and its SHA-256 (`87a6cc0372c3ef3f01b928abedd4693eb02620947a3a9080fcc9a6c1b95f6d06`) reported before computing holdout scores. Extraction verifies the raw file digest; the reduced CSV SHA-256 is `d74712d641d74976b7214709f122566d6c30abbd23c7c0b1ffea0c379bc11ec6`. Forecast origins are midnight UTC, assuming availability of the preceding hour with zero reporting delay. Pools combine quantiles, not probability densities. Pinball loss averages the 10th, 50th and 90th quantiles equally.

## Paired results

Each site has 1,464 candidate hours. “Used” requires actuals and all four methods; “truth” needs only a usable meter difference. Loss is in kWh, lower is better. Coverage is the fraction of paired observations inside the weighted pool's nominal 80% interval. [`results.json`](results.json) gives the six-decimal scores, coverage, widths, availability by method and intervals for **all three** paired contrasts.

| Site | Used / truth | Weekly | Central | Uniform | Weighted | Weighted − uniform, 95% interval (kWh) | Coverage |
|---|---:|---:|---:|---:|---:|---|---:|
| industrial1 | 269 / 627 | 0.000000 | 0.000002 | 0.513407 | 0.316846 | [−0.460139, −0.006259] | 96.3% |
| industrial2 | 1464 / 1464 | 0.209440 | 0.202115 | 0.163479 | 0.162533 | [−0.002154, 0.000131] | 77.7% |
| industrial3 | 1464 / 1464 | 6.189994 | 6.372826 | 5.006123 | 5.006139 | [−0.022701, 0.024798] | 79.5% |
| public1 | 39 / 767 | 0.158726 | 0.173535 | 0.140587 | 0.140587 | [0, 0] | 84.6% |
| public2 | 0 / 0 | — | — | — | — | — | — |
| residential1 | 1464 / 1464 | 0.098045 | 0.072387 | 0.073279 | 0.071078 | [−0.002641, −0.001772] | 84.8% |
| residential2 | 1400 / 1432 | 0.068476 | 0.056910 | 0.052619 | 0.051860 | [−0.000960, −0.000552] | 82.1% |
| residential3 | 1206 / 1335 | 0.084400 | 0.070734 | 0.070533 | 0.070352 | [−0.000791, 0.000418] | 77.2% |
| residential4 | 629 / 968 | 0.040446 | 0.032988 | 0.031802 | 0.031548 | [−0.000593, 0.000027] | 86.5% |
| residential5 | 1190 / 1395 | 0.058296 | 0.049939 | 0.044965 | 0.044726 | [−0.000473, −0.000015] | 85.2% |
| residential6 | 1314 / 1418 | 0.058863 | 0.066505 | 0.046994 | 0.047559 | [−0.002934, 0.004521] | 67.8% |

**Interpretation limits.** All 11 channels remain in the report. OPSD's published series underwent upstream interpolation and gap filling. Excluding flagged endpoints cannot establish that every retained value is independently observed: industrial1 has 331 holdout increments exactly equal to their week-ago values, and near-zero weekly loss on its paired subset. Public1 contributes only six days with paired scores; 228/2,000 bootstrap replicates contained no paired hours and are omitted from its intervals. Public2 has no usable holdout truth. Availability can select easier hours, and no result estimates accuracy during gaps. Coverage varies materially by site. Site-wise intervals are descriptive, retain short-range dependence, and are not multiplicity-adjusted; one season, one locality and a seasonal central comparator do not establish general superiority over centralized forecasting.
