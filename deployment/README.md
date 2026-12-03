# GridBand: public Bittensor testnet preflight

**Read-only result:** at finalized testnet block **8,579,416** (2026-12-03 10:54:48 UTC), creating a subnet cost **1 test TAO**, excluding fees. The registration start gate was open. The runtime reported 664 total networks, a subnet limit of 1,024, a registration rate-limit parameter of 720 blocks and an activation delay of 0 blocks. A zero delay still requires a separate owner activation. These values describe this block; they do not establish that any particular signer is funded, eligible, registered or active.

[`preflight.json`](preflight.json) is the actual stdout, including observation time, block hash, genesis, chain ID and runtime version. No GridBand netuid or transaction receipt was obtained.

## Repeat

From `hackathons/gridband/deployment/`, with `uv`:

```sh
uv run --no-project --python 3.12.14 --with bittensor==11.3.8 python preflight.py
```

The script checks the installed distribution version and the SDK’s `test` endpoint, then requests the genesis, EVM chain ID (945) and finalized header over HTTPS from the same host. The genesis pin is the observed testnet genesis; the name `Bittensor` alone does not distinguish the networks. The SDK uses the explicit test WebSocket endpoint with empty fallback and archive lists. It confirms the hash at that height before reading the registration cost and storage. Later runs intentionally select a new finalized height. On failure the script emits available observations and the exception and exits nonzero.

## Official path after preflight (reference only)

1. **Funding:** the [Foundation's pinned testnet guide](https://github.com/RaoFoundation/bittensor-subnet-template/blob/539b77c30d60dea236ab1c48a3bde7f495caf516/docs/running_on_testnet.md) directs operators to the [Bittensor Discord community](https://discord.com/channels/799672011265015819/830068283314929684) for test TAO; the public testnet PoW faucet is disabled. Request funds to a dedicated test coldkey **public address**. Recheck the live price and allow for fees. Funding was neither requested nor verified.
2. **Registration:** in the [11.3.8 unified CLI](https://pypi.org/project/bittensor/11.3.8/), query `btcli query subnet-registration-cost -n test --json`. The owner operation is `btcli tx register-subnet -n test -w TEST_WALLET -H TEST_HOTKEY` (preview with `--dry-run`). It creates a subnet; neuron registration is a different operation. Record the actual assigned netuid from `NetworkAdded`. At capacity, assignment can be queued. The [transaction reference](https://www.bittensor.com/docs/tx/register-subnet) describes the cost as the new pool's initial TAO reserve, not a refundable deposit.
3. **Activation:** use `btcli query subnet-start-schedule -n test --netuid ASSIGNED_NETUID --json`. Once the finalized height reaches `earliest_start_block`, the owner operation is `btcli tx start-call -n test -w TEST_WALLET --netuid ASSIGNED_NETUID`. Verify finalized status after inclusion; the owner activation flag and root-controlled emission flag are distinct. See [schedule](https://www.bittensor.com/docs/query/subnet-start-schedule), [start-call](https://www.bittensor.com/docs/tx/start-call) and the [subnet owner guide](https://www.bittensor.com/docs/guides/subnets).

Only the wallet-free preflight was run. No account was inspected, key created, transaction simulated or submitted, or mainnet RPC contacted.

## Independently verify a deployed subnet

The above record describes the initial preflight only. Use the following
commands on the real receipt coordinates, not a sample NetUID:

```sh
python registration_gate.py OWNER_SS58
python verify_registration.py REGISTRATION_HEIGHT REGISTRATION_INDEX OWNER_SS58
python verify_registration.py ACTIVATION_HEIGHT ACTIVATION_INDEX OWNER_SS58 --activation
python subnet_readiness.py NETUID OWNER_SS58
```

Registration and activation require different finalized events. The readiness
snapshot confirms the activation marker, hotkeys and validator permissions;
it cannot establish that a miner delivered a forecast or that the validator
posted weights from its settlement. Those require separate signed round and
chain evidence.
