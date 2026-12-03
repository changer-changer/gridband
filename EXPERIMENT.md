# GridBand: what would justify using a subnet?

Design draft, 2026-12-03. No prospective results yet.

**Question.** At the same data cutoff and compute budget, does rewarding independent probabilistic demand forecasts produce a more useful day-ahead feed than running a strong central model or averaging exactly the same miners for free?

**Decision.** A buyer must reserve energy before delivery. Predict hourly demand quantiles, not a label such as “high risk”. For a reserve quantity `a` and realized demand `y`, evaluate `under_cost * max(y-a,0) + over_cost * max(a-y,0)`. Start with unitless 9:1 and 1:1 scenarios (optimal quantiles 0.9 and 0.5); never describe these hypothetical costs as cash saved.

**Comparators.** Train on identical available inputs: weekly seasonal with residual calibration; centrally trained quantile model; equal-weight quantile average of every eligible submitted forecast; subnet weighting estimated from previously settled rounds only. Use the same predeclared fallback for missing forecasts and count misses. Report compute and service costs; do not assume decentralization is cheaper.

**Freeze before observing outcomes.** Publish source and license, region IDs, issue/target times, revision policy, models, aggregation and fallback rules, metrics and evaluation code hash. Commit all predictions before delivery. March 2017 warehouse results are development data, not a fresh test. Evaluate at least three regions on an untouched historical window and keep forward-issued testnet results separate. Do not pool site imports and regional system demand as the same target.

**Report.** Mean quantile loss, 80% interval coverage and width, reserve decision loss, feed availability, and operational cost. Show paired differences by region and day. Use contiguous time blocks to estimate uncertainty, with a sensitivity check on block length. Include peak hours and failures, not just a favorable week.

**Claim gate.** A working testnet feed demonstrates delivery, not superiority. Claim incremental forecast value only if the subnet beats both the central model and unweighted miner pool out of sample, with paired uncertainty reported. Better scores under fixed miner outputs establish the value of weighting only, not a causal effect of paying miners. Establishing the latter requires a separate intervention. If a simpler method wins, publish it and narrow the claim.
