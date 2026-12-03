# Independent mock panel — GridBand

Five model reviewers examined the same checkout. They are neither actual event judges nor representatives of the organizer. This is a diagnosis, not a ranking prediction.

| Perspective | Verdict |
| --- | --- |
| Incentive mechanism (GPT-6 Astra) | 10/30. Pinball loss is proper; the legacy clipped persistence-relative reward is not. With actual 0 at 95% and 100 at 5%, persistence 0, a report of 100 at all three quantiles earns expected reward .05 while the honest all-zero report earns 0. Exact-copy deduplication does not establish independent ownership. |
| Bittensor architecture (GPT-6.1 Sol) | 8/25 technical, 4/10 Bittensor fit. Signed HTTP works locally. Current evidence does not establish the required live testnet subnet. A relative chain weight does not encode an absolute payment or withholding budget. |
| Forecasting science (GPT-6.1 Sol) | Probabilistic load forecasts, pinball scoring, and averaging quantiles all predate GridBand. The local evaluation supports mixed weighting results, not causal gains from paying miners. Use stronger same-cutoff comparators; keep failed and missing cases. |
| Power markets (GPT-6.1 Sol) | 10/35 across market (6/15), sustainability (2/10), and go-to-market (2/10). Regional load cannot determine an aggregator's portfolio need or reserve requirement. Start with a DE-LU research second-signal hypothesis and benchmark against the official day-ahead forecast. |
| Design and communication (GPT-6.1 Sol) | Strong visual consistency but tiny chart labels at 390 px; the pitch spends ~54 of 86 seconds on one forecast before showing a local signature. It demonstrates forecast uncertainty more clearly than the reason to use a subnet. |

## Decisions and acceptance

1. **Eligibility:** check the real public testnet NetUID, finalized registration and activation, and link a prospective run to identities from a finalized metagraph. Do not equate a testnet preflight, registration receipt, or local fixture with a live subnet.
2. **Incentives:** replace the legacy outcome-dependent transformation for any claimed proper cash-payment model. Regression-test the counterexample using expected payment, not just score. Keep fixed-slot payments and relative chain weights explicitly separate; test all-zero handling, UID changes, and chain constraints before broadcasting weights.
3. **Innovation:** benchmark against a calibrated operator forecast, a credible central model, and (from the same submissions) uniform and optimized pools. Use only observable inputs as of issuance. Keep scorable coverage, failed data-quality checks, and uncertainty visible. Forecasting and receipts alone do not establish novelty over existing probabilistic forecasting networks.
4. **Display:** before polishing visuals further, establish what independent sources submitted and what a buyer can verify or use. On mobile, use a dedicated plot layout rather than simply scaling down a desktop SVG. Keep historical versus prospective claims distinct.

Relevant prior work: [GEFCom2014](https://robjhyndman.com/papers/gefcom2014.pdf), [quantile averaging](https://doi.org/10.1287/mnsc.1120.1667), [Crunch/Synth](https://docs.crunchdao.com/real-time-competitions/competitions/synth), [Bittensor relative weights](https://www.bittensor.com/docs/tx/set-weights), [Track 1 rules](https://www.hackquest.io/hackathons/2026-Bittensor-Global-Hackathon).
