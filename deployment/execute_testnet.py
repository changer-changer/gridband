"""Plan one GridBand testnet registration or activation (no signer needed).

An operator supplies a zero-argument wallet_loader to main(..., wallet_loader=...).
It returns an in-memory Bittensor Signer or wallet-shaped adapter; the runner
does not load wallets. Execution requires --execute and a new --receipt path.
Keep the receipt after any attempt. Reconcile an unresolved hash on-chain.

The spend and fee limits apply to fresh quotes. The runtime call and the SDK
cannot encode a maximum registration price or transaction fee at inclusion.
"""

import argparse
import asyncio
import hashlib
import json
import os
import re
import sys
import tempfile
from dataclasses import dataclass
from importlib.metadata import version
from pathlib import Path

from bittensor.settings import NETWORKS, SS58_FORMAT
from bittensor.sp_core import ss58_decode, ss58_encode

import registration_gate
import verify_registration
from preflight import ENDPOINT, GENESIS, bt


MAX_SPEND = 1_000_000_000
FEE_LIMIT = 10_000_000  # Exclusive, in rao.
CHAIN_ID = 945
ERA_PERIOD = 16
FINALIZATION_TIMEOUT = 240
HASH = re.compile(r"0x[0-9a-f]{64}")
ST = bt.storage.SubtensorModule


class Blocked(RuntimeError):
    """A public execution guard rejected the operation."""


@dataclass(frozen=True)
class PublicSigner:
    ss58_address: str
    public_key: bytes
    crypto_type: int

    def sign(self, payload):
        raise Blocked("planning may not request a signature")


def address(value):
    try:
        key = bytes(ss58_decode(value))
        if len(key) != 32:
            raise ValueError("expected a 32-byte account")
        return ss58_encode(key, SS58_FORMAT)
    except (TypeError, ValueError) as exc:
        raise argparse.ArgumentTypeError("expected a Bittensor SS58 account address") from exc


def integer(value):
    if type(value) is not int or value < 0:
        raise Blocked("missing or invalid integer in chain data")
    return value


def fee_check(fee):
    if not 0 < integer(fee) < FEE_LIMIT:
        raise Blocked("fee quote missing, zero, or at least 0.01 test TAO")
    return fee


def registration_check(height, opens, owners, cost, balance, reserve):
    if owners:
        raise Blocked(f"owner already has a subnet: {owners}")
    if height < opens:
        raise Blocked(f"registration gate opens at block {opens}")
    if not 0 < integer(cost) <= MAX_SPEND:
        raise Blocked("registration cost quote is outside (0, 1] test TAO")
    if balance < cost + FEE_LIMIT + reserve:
        raise Blocked("balance does not cover cost, fee allowance and account reserve")


async def chain_identity(raw):
    genesis, evm = await asyncio.gather(
        raw.rpc_request("chain_getBlockHash", [0]),
        raw.rpc_request("eth_chainId"),
    )
    if genesis != GENESIS or int(evm, 16) != CHAIN_ID:
        raise Blocked("WebSocket is not the pinned Bittensor testnet")


async def gate(backend, owner, netuid, *, finalized):
    """Use a single block hash for every read relevant to the decision."""
    raw = backend.raw
    head = await (raw.get_chain_finalised_head() if finalized else raw.get_chain_head())
    header, rows, account, deposit = await asyncio.gather(
        raw.rpc_request("chain_getHeader", [head]),
        backend.query_map(*ST.SubnetOwner, block_hash=head),
        backend.query("System", "Account", [owner], block_hash=head),
        raw.get_constant("Balances", "ExistentialDeposit", block_hash=head),
    )
    height = int(header["number"], 16)
    owned = sorted(uid for uid, who in rows if who == owner)
    funds = account["data"]
    balance = integer(funds["free"])
    reserve = max(integer(deposit), integer(funds["frozen"]))
    need = 0
    if netuid is None:
        last, interval, starts, count, limit, cleanup, pending, need = await asyncio.gather(
            backend.query(*ST.LastRateLimitedBlock, ["NetworkLastRegistered"], block_hash=head),
            backend.query(*ST.NetworkRateLimit, block_hash=head),
            backend.query(*ST.NetworkRegistrationStartBlock, block_hash=head),
            backend.query(*ST.TotalNetworks, block_hash=head),
            backend.query(*ST.SubnetLimit, block_hash=head),
            backend.query(*ST.DissolveCleanupQueue, block_hash=head),
            backend.query(*ST.NetworkRegistrationQueue, block_hash=head),
            backend.runtime_call(
                *bt.runtime_api.SubnetRegistrationRuntimeApi.get_network_registration_cost,
                [], block_hash=head,
            ),
        )
        opens = max(integer(last) + integer(interval) if last is not None and last else 0,
                    integer(starts))
        registration_check(height, opens, owned, need, balance, reserve)
        if integer(count) + len(cleanup) >= integer(limit):
            raise Blocked("subnet capacity cannot guarantee immediate registration")
        if any(entry["coldkey"] == owner for entry in pending):
            raise Blocked("owner already has a queued registration")
        delay = None
    else:
        if owned != [netuid]:
            raise Blocked(f"requested netuid is not the owner's unique subnet: {owned}")
        exists, first, registered, delay = await asyncio.gather(
            backend.query(*ST.NetworksAdded, [netuid], block_hash=head),
            backend.query(*ST.FirstEmissionBlockNumber, [netuid], block_hash=head),
            backend.query(*ST.NetworkRegisteredAt, [netuid], block_hash=head),
            backend.query(*ST.StartCallDelay, block_hash=head),
        )
        if exists is not True:
            raise Blocked("requested subnet does not exist at the selected block")
        if first is not None:
            raise Blocked(f"subnet already activated; first emission block {first}")
        if not 0 < integer(registered) <= height:
            raise Blocked("missing or invalid subnet registration block")
        opens = registered + integer(delay)
        if height < opens:
            raise Blocked(f"activation gate opens at block {opens}")
    return dict(block_hash=head, height=height, opens_at=opens, start_call_delay=delay,
                spend_quote_rao=need, balance_rao=balance, reserve_rao=reserve)


def save_receipt(path, receipt, *, first=False):
    """Atomically publish complete JSON and prevent concurrent first writes."""
    fd, temp = tempfile.mkstemp(prefix=".gridband-receipt-", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as file:
            json.dump(receipt, file, indent=2, sort_keys=True)
            file.write("\n")
            file.flush()
            os.fsync(file.fileno())
        if first:
            os.link(temp, path)
        else:
            os.replace(temp, path)
        dir_fd = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(dir_fd)
        finally:
            os.close(dir_fd)
    finally:
        Path(temp).unlink(missing_ok=True)


def load_signer(wallet_loader, public):
    try:
        wallet = wallet_loader()
        # SDK shorthand and native Wallet/WalletSigner can open local keyfiles.
        if isinstance(wallet, (str, bt.Wallet, bt.WalletSigner)):
            raise TypeError
        signer = bt.resolve_signer(wallet, "coldkey")
        if isinstance(signer, bt.WalletSigner) or not isinstance(signer, bt.Signer):
            raise TypeError
        if (signer.ss58_address != public.ss58_address
                or bytes(signer.public_key) != public.public_key
                or signer.crypto_type != public.crypto_type):
            raise ValueError
        return signer
    except Exception:
        raise Blocked("wallet adapter did not provide the expected coldkey signer and scheme") from None


async def verify_result(receipt, netuid):
    evidence = await asyncio.to_thread(
        verify_registration.verify, receipt["height"], receipt["index"],
        receipt["owner"], activation=netuid is not None,
    )
    expected = dict(network="test", height=receipt["height"], index=receipt["index"],
                    block_hash=receipt["block_hash"], extrinsic_hash=receipt["extrinsic_hash"],
                    owner=receipt["owner"],
                    event="NetworkAdded" if netuid is None else "FirstEmissionBlockNumberSet")
    if any(evidence.get(key) != value for key, value in expected.items()):
        raise Blocked("independent verifier disagreed with the submitted hash, event or owner")
    actual_netuid = integer(evidence["netuid"])
    if actual_netuid == 0 or (netuid is not None and actual_netuid != netuid):
        raise Blocked("independent verifier returned an unexpected netuid")
    return evidence


async def run(args, wallet_loader=None):
    if version("bittensor") != "11.3.8" or NETWORKS["test"] != ENDPOINT:
        raise Blocked("expected Bittensor 11.3.8 and the pinned testnet endpoint")
    if args.execute:
        if wallet_loader is None:
            raise Blocked("execution requires an operator-supplied wallet_loader")
        if os.path.lexists(args.receipt):
            raise Blocked("receipt path already exists; reconcile the recorded attempt")
    netuid = args.netuid
    if netuid is None:
        initial = await asyncio.to_thread(registration_gate.inspect, args.owner)
        registration_check(initial["finalized_block"], initial["opens_at"],
                           initial["owned_netuids"], initial["registration_cost_rao"],
                           initial["balance_rao"], 0)
        if initial["network_and_budget_gate"] is not True:
            raise Blocked("public registration gate is closed")

    public = PublicSigner(args.owner, bytes(ss58_decode(args.owner)), args.crypto_type)
    backend = bt.RpcSubstrate(ENDPOINT, fallback_endpoints=[], archive_endpoints=[])
    async with bt.Client(ENDPOINT, substrate=backend) as client:
        raw = backend.raw
        await chain_identity(raw)
        state = await gate(backend, args.owner, netuid, finalized=True)
        intent = (bt.RegisterSubnet(hotkey_ss58=args.hotkey) if netuid is None
                  else bt.StartCall(netuid=netuid))
        policy = bt.Policy(max_fee_tao=bt.rao(FEE_LIMIT - 1))
        plan = await client.plan(intent, public, policy=policy, shielded=False, period=ERA_PERIOD)
        if plan.signer_address != args.owner or plan.shielded or plan.call is None:
            raise Blocked("SDK plan does not match the direct coldkey operation")
        quote = fee_check(None if plan.fee is None else plan.fee.rao)
        if not plan.ok:
            raise Blocked("SDK rejected the public transaction plan")
        if state["balance_rao"] < state["spend_quote_rao"] + quote + state["reserve_rao"]:
            raise Blocked("balance does not cover plan and account reserve")
        receipt = dict(network="test", endpoint=ENDPOINT, genesis=GENESIS, evm_chain_id=CHAIN_ID,
                       operation=args.operation, owner=args.owner, hotkey=args.hotkey, netuid=netuid,
                       state=state, fee_quote_rao=quote, status="dry_run")
        if not args.execute:
            return receipt

        signer = load_signer(wallet_loader, public)
        nonce = await backend.account_next_index(args.owner)
        # A short mortal transaction; the watch itself never resubmits.
        signing_head = await raw.get_chain_finalised_head()
        signing_header = await raw.rpc_request("chain_getHeader", [signing_head])
        era = {"period": ERA_PERIOD, "current": int(signing_header["number"], 16)}
        try:
            signed = await raw.create_signed_extrinsic(
                plan.call, signer, nonce=nonce, era=era, tip=0,
                expected_spec_version=plan.call.spec_version,
            )
        except Exception:
            raise Blocked("operator signing failed; no submission was attempted") from None

        # Signing can wait on a person. Recheck best state and quote the same
        # call, nonce, era and signature size using the SDK's dummy signature.
        await chain_identity(raw)
        latest = await gate(backend, args.owner, netuid, finalized=False)
        payment, pending_nonce, spec = await asyncio.gather(
            raw.get_payment_info(plan.call, public, nonce=nonce, era=era),
            backend.account_next_index(args.owner),
            backend.spec_version(latest["block_hash"]),
        )
        quote = fee_check(payment.get("partial_fee", payment.get("partialFee")))
        if latest["balance_rao"] < latest["spend_quote_rao"] + quote + latest["reserve_rao"]:
            raise Blocked("balance no longer covers transaction quote and account reserve")
        if (pending_nonce != nonce or spec != plan.call.spec_version
                or latest["height"] >= era["current"] + ERA_PERIOD - 1
                or await raw.get_chain_head() != latest["block_hash"]):
            raise Blocked("chain state changed or the signed era is near expiry")
        tx_hash = "0x" + hashlib.blake2b(signed.data, digest_size=32).hexdigest()
        if signed.extrinsic_hash != tx_hash:
            raise Blocked("SDK signed extrinsic hash disagrees with locally computed hash")
        receipt.update(status="submission_pending", extrinsic_hash=tx_hash, state=latest,
                       fee_quote_rao=quote, nonce=nonce, era=era)
        save_receipt(args.receipt, receipt, first=True)
        try:
            report = await asyncio.wait_for(
                raw.submit_extrinsic(signed, wait_for_inclusion=True, wait_for_finalization=True),
                timeout=FINALIZATION_TIMEOUT,
            )
        except Exception as exc:
            receipt.update(status="submission_unknown", submission_error=type(exc).__name__)
            save_receipt(args.receipt, receipt)
            raise Blocked(f"outcome unknown; reconcile {tx_hash} using {args.receipt}") from None
        receipt.update(status="recorded", height=report.block_number, index=report.extrinsic_idx,
                       block_hash=report.block_hash, finalized=report.finalized,
                       dispatch_success=report.is_success, actual_fee_rao=report.total_fee_amount)
        save_receipt(args.receipt, receipt)

    try:
        if (report.extrinsic_hash != tx_hash or report.finalized is not True
                or not HASH.fullmatch(report.block_hash or "")):
            raise Blocked("SDK did not return the expected finalized extrinsic")
        integer(report.block_number)
        integer(report.extrinsic_idx)
        if report.is_success is not True:
            raise Blocked("finalized extrinsic did not dispatch successfully")
        receipt["verification"] = await verify_result(receipt, netuid)
    except Exception as exc:
        receipt.update(status="verification_failed",
                       verification_error=str(exc) if isinstance(exc, Blocked) else type(exc).__name__)
        save_receipt(args.receipt, receipt)
        raise Blocked(f"attempt recorded; verification incomplete; reconcile {tx_hash} "
                      f"using {args.receipt}") from None
    receipt.update(status="verified", netuid=receipt["verification"]["netuid"])
    save_receipt(args.receipt, receipt)
    return receipt


def main(argv=None, *, wallet_loader=None):
    parser = argparse.ArgumentParser(description=__doc__)
    operations = parser.add_subparsers(dest="operation", required=True)
    for operation in ("register", "activate"):
        command = operations.add_parser(operation)
        command.add_argument("--owner", type=address, required=True)
        command.add_argument("--crypto", choices=("ed25519", "sr25519"), default="sr25519")
        command.add_argument("--execute", action="store_true")
        command.add_argument("--receipt", type=Path)
        command.set_defaults(netuid=None, hotkey=None)
        if operation == "register":
            command.add_argument("--hotkey", type=address, required=True)
        else:
            command.add_argument("--netuid", type=int, required=True)
    args = parser.parse_args(argv)
    if args.execute and args.receipt is None:
        parser.error("--execute requires a new --receipt path")
    if args.netuid is not None and not 0 < args.netuid <= 65535:
        parser.error("--netuid must be in 1..65535")
    args.crypto_type = 0 if args.crypto == "ed25519" else 1
    try:
        print(json.dumps(asyncio.run(run(args, wallet_loader)), indent=2))
    except Blocked as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except Exception as exc:
        print(f"{type(exc).__name__}; inspect the receipt if one exists", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
