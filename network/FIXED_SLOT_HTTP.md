# Fixed-slot signed HTTP fixture

One participant and one verifier in separate OS processes completed a round on
loopback using Bittensor 11.3.8 `btauth/1` and [`FixedSlotPayment`](../core/fixed_slot.py).
The recorded [transcript](fixed-slot-round.jsonl) binds to manifest SHA-256
`3e8a9e29dc191bf0e677a16a1c9b54094a5410cf4e85ca6d678d2464c9f84499`.
The single slot received `1` simulated pool unit for a correct all-zero forecast
on the fixture observation of `0 kW`. This is neither a live observation nor a
chain weight/payment.

## Reproduce

From `hackathons/gridband/`, with the [network virtual environment](README.md#reproduce):

```sh
HOME="$envdir" PYTHONPATH=core "$envdir/venv/bin/python" -B \
  -m network.fixed_slot_http "$envdir/fixed-slot.jsonl"
HOME="$envdir" PYTHONPATH=core "$envdir/venv/bin/python" -B \
  -m unittest -v network.test_fixed_slot_http
```

Use a fresh transcript filename each time. `PYTHONPATH=core` exposes the
existing core modules under the import names used by `fixed_slot.py`. Each
run creates fresh in-memory identities, uses real wall-clock seconds, and
binds its socket exclusively to `127.0.0.1`. Both tests passed in 6.680 s.

## What is authenticated

* The header is a signed manifest addressed to the participant, fetched over
  HTTP GET. Its digest hashes sorted-key, compact ASCII JSON. It freezes the
  version, verifier, commit/reveal deadlines, forecast interval `[start,end)`
  in UTC epoch seconds, commodity, unit, integer domain, fixture market/source,
  and an ordered roster of `[hotkey, budget numerator, budget denominator]`.
  The participant verifies the signature, recalculates the digest, and compares
  the terms with its own expected fixture policy before committing.
* Commit and reveal POST bodies are participant-signed and name that digest.
  The core commitment also uses the digest as the round ID. The verifier checks
  the sender and digest before applying the core window and commitment checks.
  Receipt time is read from the verifier clock after the bounded body arrives.
  A signed receipt names the digest, route, request-body hash and receipt time;
  the participant checks all four, including the applicable half-open window.
* After the forecast interval ends, the verifier passes only admitted, accepted
  reveals to the frozen payment rule and signs the fixture settlement for the
  participant. The signed header, submissions, receipts and settlement can be
  inspected in the JSONL. Header, receipt and settlement signatures use logical
  `POST` signing routes even when carried in a response or stored in the log.
  Rejection log rows are unsigned diagnostics.
* Expected peer identities come from the trusted local launcher; the verifier's
  clock and fixture observation are trusted. Nothing establishes external
  registration, independent truth, or a globally unique published manifest.

The socket exercise requires rejection of a validly signed wrong-manifest
commit, an early reveal probe, and a wrong-manifest reveal before the valid
reveal succeeds. The integration test also rechecks both parties' signatures
from saved bytes. A separate exact test runs the existing two-outcome core
regression: for truthful vs false reports the expected fixed-slot payments are
`19/20` vs `1/20` (legacy `0` vs `1/20`). Those expectations are calculated
over the fixture distribution; they are not estimates from the single HTTP run.
