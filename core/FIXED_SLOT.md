# FixedSlotPayment (opt-in offline payment rule)

Before accepting forecasts, publish one `FixedSlotPayment(min_kw, max_kw, slots)`
for the target. Slots are a tuple of `(identity, Fraction(budget))` pairs.
Publish positive budgets totaling at most one; these are units of a simulated
pool, not chain emissions. No part of this module authenticates miners or
enforces when the caller publishes terms. The caller must carry the same frozen
terms through settlement, use a trusted observation, and supply only verified,
timely reveals from the commit/reveal protocol. `settle(actual, reveals)` is a
pure calculation, not a ledger or transfer. The historical `Round` and replay
continue to use their original reward.

For integer loads and ordered P10/P50/P90 reports in `[a,b]`, let `L` be the
mean pinball loss. Its exact maximum `M=(b-a)/2` is frozen with the domain.
For a fixed report the loss is convex in the observation, so its maximum
occurs at an endpoint. At `b` the three error coefficients average to
`(0.1+0.5+0.9)/3=0.5`; at `a` the complementary coefficients also average to
0.5. Opposite-endpoint constant reports attain the bound.

A revealed slot with budget `B` receives `B*(1-L/M)`: a positive affine
transform of the **score** `-L`, decreasing in loss. Since `B/M` is fixed and
positive, maximizing expected payment minimizes expected mean pinball loss.
Each true quantile minimizes its component; a true ordered triple is therefore
optimal for a risk-neutral slot. Discrete quantile ties permit multiple optimal
reports. This claim concerns expected payment, not realized rankings.

Each payment lies in `[0,B]`. Missing reveals receive zero; unused budget stays
unallocated. Duplicate forecasts in separate admitted slots each get their own
payment. Other miners cannot change a slot's payment. This is **not anti-Sybil**:
multiple admitted identities can collect multiple budgets. Admission, budget
selection, and the trade-off between meaningful bounds and an overly wide
domain belong outside this rule. An out-of-domain observation is rejected, not
clipped. A larger domain makes payment less sensitive to forecast quality.
Persistence can still be reported as a benchmark; it does not set the payment.

From the project directory (`hackathons/gridband/`):

```sh
python3 core/check_fixed_slot.py
python3 -m unittest discover -s core -p 'test_*.py' -v
```

The exact finite audit covers every distribution on `{0,1,2}` whose probabilities
are multiples of `1/10`, and every admissible ordered triple on that domain.
It compares the entire set of expected-payment maximizers with the quantile
condition `P(Y<q) <= tau <= P(Y<=q)`. A separate two-point case runs actual
legacy settlement with persistence zero: observations 0 and 100 have respective
probabilities 19/20 and 1/20. The old payment favors reporting all 100; the new
one favors the truthful all-zero triple.
