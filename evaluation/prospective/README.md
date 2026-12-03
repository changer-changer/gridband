# SMARD forward capture — first pilot day

**Frozen before delivery: 2026-12-04 (Europe/Berlin).** Compare the operator forecast publicly available at the time of our snapshot (series 411) with the previous week's same-hour measured load (series 410). This is three national series (Germany, Austria, Luxembourg), not three ENTSO-E bidding zones, and not the DE-LU bidding zone. It is a data and benchmark pilot, not a GridBand miner round.

- By construction the forecast capture completes before any target hour. A snapshot proves what we retrieved at that time, not the operator's original publication version or the time any subsequent revisions were made.
- Compare per-country point mean absolute error in MWh per hour, and report available paired hours out of 24. Do not impute missing actuals. Use the first snapshot made after 2026-12-06 12:00 UTC as the fixed test observation; never update the scoring truth silently. Do not claim statistical superiority from one day.
- The previous-week snapshot contains actuals from 2026-11-27 as they appeared before the target; its values are a forecast input, not delivery-day truth. Match the local elapsed-hour positions; these particular days each have 24 hours and the same UTC offset.
- Source and reuse: [Bundesnetzagentur | SMARD.de](https://www.smard.de/en/downloadcenter/download-market-data), CC BY 4.0. Modified: selected three national series and one local delivery day, transformed published UTC milliseconds to offset-qualified bounds, preserved missing entries as `null`. [SMARD notes historical load forecasts can be revised](https://www.smard.de/page/en/wiki-article/5884/6036/electricity-consumption). The chart endpoint is public but not a contractually stable API.

The capture files record the endpoint and SHA-256 of each raw response, the retrieval time, and the extracted target rows. Re-fetching after delivery cannot regenerate the original evidence because the data source can revise its values.
