# GridBand signed miner submissions

For the separate **fixed-slot** signed HTTP round, see [the fixture and
reproduction commands](FIXED_SLOT_HTTP.md). The instructions below exercise
the original reward rule.

**Verified locally:** separate miner and validator processes exchanged signed
commit/reveal HTTP messages and signed receipts on `127.0.0.1`. The validator
settled the existing [`Round`](../core/gridband.py). The sr25519 identities
were generated in memory. No chain client, wallet file or transaction participated.

## Reproduce

From `hackathons/gridband/`, with Python 3.12 and `uv` installed:

```sh
envdir=$(mktemp -d)
UV_CACHE_DIR="$envdir/cache" uv venv --python python3.12 "$envdir/venv"
UV_CACHE_DIR="$envdir/cache" uv pip install --index-url https://pypi.org/simple \
  --python "$envdir/venv/bin/python" -r network/requirements.txt
HOME="$envdir" "$envdir/venv/bin/python" -B -m network.smoke
HOME="$envdir" "$envdir/venv/bin/python" -B -m network.local_demo "$envdir/round.jsonl"
HOME="$envdir" "$envdir/venv/bin/python" -B -m unittest -v network.test_local_http
```

Observed for the in-process negative-control smoke on macOS, CPython 3.12.14,
2026-12-03 (exit 0):

```text
bittensor=11.3.8 protocol=btauth/1
rejected: modified body, unlisted miner, replay, early reveal
accepted: signed commit + reveal; baseline=10 loss=2/3 offline_reward=14/15
```

Version evidence: the [11.3.8 release metadata](https://pypi.org/pypi/bittensor/11.3.8/json)
declares Python `>=3.10,<3.15`. Its wheel SHA-256 is
`e4fec88ba812bb44e007e4383bdfa585f782f131f16c7655a9872d1e8e96866a`.
The [official signed-requests guide](https://www.bittensor.com/docs/guides/signed-requests)
specifies `btauth/1`; this adapter uses the installed v11 `http_auth.sign` and
`verify` APIs rather than the older Axon/Dendrite APIs.

The socket demo completed with miner PID `12270` and validator PID `12282`;
[`local-round.jsonl`](local-round.jsonl) retains the actual exchange. The
separate integration test started a new pair, checked both signers for each
exchange, round windows, reward and child cleanup, and passed in 9.119 s.
The demo requires a new output path per run and retains partial logs on failure.

## What crossed the boundary

`protocol.signed_submission` returns HTTP headers and JSON bytes for a named
POST path. The commitment contains only the round ID and digest. The reveal
contains the same round ID, three integer **kW** quantiles, and the miner's
private commitment nonce. The SDK separately generates a fresh timestamp nonce
for each request. `protocol.receive` verifies the raw bytes, method, path,
receiver and sender against an explicitly configured trusted sender list; the
verified hotkey becomes the core's miner identity. The validator supplies the
receipt time. In the HTTP demo the validator timestamps completion of each
request body with its wall clock (UTC epoch seconds), then signs the accepted
round ID, path, body hash and receipt time as a `btauth/1` message under
`POST /gridband/v1/receipt`. This is a logical signing target carried in the
response, not another HTTP request. The miner verifies it before proceeding.
The parent provisions the expected public identities over private child-process
pipes. This trusts the launcher and validator clock, not an external identity
registry or timestamp authority. The open/settled log rows are unsigned.

The loopback listener handles requests serially, requires a single bounded
Content-Length (1–4096 bytes), refuses transfer encoding and uses a two-second
socket timeout. The two four-second submission windows are real. Forecast,
baseline and actual load are fixtures. The reward is an exact offline
fraction, not an on-chain weight.

## Remaining public-testnet gates

1. Obtain a testnet NetUID and confirm registered miner and validator identities,
   validator eligibility and trusted sender schemes from testnet state.
2. Operate a remotely reachable endpoint, verify delivery across hosts, and
   recover durable round state after restarts. The demo's JSONL is evidence,
   not a crash-recovery implementation. Configure shared replay protection if
   serving across workers.
3. Record a forward-issued commit/reveal within real windows and settle from
   the published truth source. Preserve public message/receipt evidence.
4. With separate operator authorization, submit testnet weights and verify their
   finalized chain state against the settlement. No public-testnet deployment
   or forecast-performance result is established by this smoke.
