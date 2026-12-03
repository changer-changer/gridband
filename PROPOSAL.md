# GridBand — hourly electricity demand, with calibrated uncertainty

**2026 Bittensor Global Hackathon · Build a Subnet · checkpoint proposal**

A grid planner needs more than the most likely demand. Buying too little reserve leaves a shortfall; buying too much incurs a cost. GridBand proposes a public feed of three hourly load forecasts per region: a low estimate (10th percentile), median, and high estimate (90th percentile), each issued before the delivery hour. This is a research prototype, not an operational dispatch system.

## What a miner sells

For a common region, target hour and issuance deadline, independent miners submit three ordered estimates in MW. The validator can compare them once the grid operator publishes actual demand. The proposed buyer-facing output is a timestamped forecast with region, units, target time, issue time, and a downloadable score history. The service should publish failed rounds rather than silently filling them with hindsight.

## Why competition might help — and when it does not

Miners may specialize in weather, holidays, or recent load changes. Competition only helps if forward-issued predictions beat cheap alternatives. Compare against the latest available demand and a same-hour seasonal forecast, not a constant. Report pinball loss by quantile, coverage and width of the nominal 80% interval, and performance during peak demand. Record issuance and first publication times separately. Historical observations can contain revisions; archived replay is not proof of live forecast skill.

## Incentive and deployment gates

1. Bind submissions to an identity, round, predictions and a private nonce before the deadline; reveal before the outcome can be known. Commitments prevent copying from an already revealed answer, not private sharing.
2. Score the three quantiles against the same realized demand. Penalize missed or invalid reveals; do not reward a miner solely for making a wider interval. Track improvement over baseline across many rounds. Do not claim duplicate detection solves common ownership.
3. Publish the exact truth source, correction policy, replay data and scoring version. Defer settlement on missing or disputed observations. Limit the influence of any single round.
4. Verify on Bittensor **testnet**: obtain a real NetUID, register miner and validator, exchange a forecast, settle one round, and verify the resulting weights. Offline scores alone do not meet Track 1's deployment requirement.

## Route to customers

The first prospective users are regional energy analysts and aggregators comparing forecast vendors. Offer an open delayed benchmark and test demand for paid forward feeds and reliability reporting. Before a mainnet launch, seek an opt-in pilot and measure forecast error, delivery reliability, and cost per useful forecast against the customer's existing baseline. No customers, revenue or partnerships are claimed.

## Milestones and evidence

Proposal → replay on measured load → operational testnet round → reproducible repository, demo, pitch and submission receipt. Publish the scope of synthetic, historical, and live evidence separately. The prize target is Track 1 first place; it is not a project result.

Rules: https://www.hackquest.io/hackathons/2026-Bittensor-Global-Hackathon
