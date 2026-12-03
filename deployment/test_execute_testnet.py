"""Offline unit tests for the GridBand one-shot testnet runner."""

import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from bittensor.sp_core import ss58_encode

import execute_testnet as runner


OWNER_KEY = bytes(range(32))
OTHER_KEY = bytes(reversed(range(32)))
OWNER = ss58_encode(OWNER_KEY, 42)
HOTKEY = ss58_encode(OTHER_KEY, 42)
FINALIZED = "0x" + "11" * 32
BEST = "0x" + "22" * 32
INCLUDED = "0x" + "33" * 32
SIGNED_BYTES = b"test fixture, not a signed transaction"
TX_HASH = "0x" + hashlib.blake2b(SIGNED_BYTES, digest_size=32).hexdigest()


class RunnerTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.receipt = Path(temporary.name) / "attempt.json"
        self.args = SimpleNamespace(operation="register", execute=True, receipt=self.receipt,
                                    owner=OWNER, hotkey=HOTKEY, netuid=None, crypto_type=1)
        self.initial = dict(finalized_block=100, opens_at=99, owned_netuids=[],
                            registration_cost_rao=runner.MAX_SPEND, balance_rao=2_000_000_000,
                            network_and_budget_gate=True)
        self.patcher(runner.registration_gate, "inspect", return_value=self.initial)
        self.loader = Mock(return_value=runner.PublicSigner(OWNER, OWNER_KEY, 1))
        self.plan = SimpleNamespace(signer_address=OWNER, shielded=False, ok=True,
                                    call=SimpleNamespace(spec_version=498),
                                    fee=SimpleNamespace(rao=5_000))
        client = SimpleNamespace(plan=AsyncMock(return_value=self.plan))
        context = Mock(__aenter__=AsyncMock(return_value=client),
                       __aexit__=AsyncMock(return_value=None))
        self.client = self.patcher(runner.bt, "Client", return_value=context)
        self.report = SimpleNamespace(block_number=102, extrinsic_idx=0, block_hash=INCLUDED,
                                      finalized=True, is_success=True, total_fee_amount=4_000,
                                      extrinsic_hash=TX_HASH)
        self.raw = SimpleNamespace(
            rpc_request=AsyncMock(side_effect=self.rpc),
            get_chain_finalised_head=AsyncMock(return_value=FINALIZED),
            get_chain_head=AsyncMock(return_value=BEST),
            get_constant=AsyncMock(return_value=500),
            create_signed_extrinsic=AsyncMock(
                return_value=SimpleNamespace(data=SIGNED_BYTES, extrinsic_hash=TX_HASH)),
            get_payment_info=AsyncMock(return_value={"partial_fee": 5_500}),
            submit_extrinsic=AsyncMock(side_effect=self.submit),
        )
        self.storage = dict(
            LastRateLimitedBlock=95, NetworkRateLimit=4, NetworkRegistrationStartBlock=10,
            TotalNetworks=500, SubnetLimit=1024, DissolveCleanupQueue=[],
            NetworkRegistrationQueue=[], NetworksAdded=True, FirstEmissionBlockNumber=None,
            NetworkRegisteredAt=95, StartCallDelay=4,
        )
        self.owners = []
        backend = SimpleNamespace(
            raw=self.raw,
            query_map=AsyncMock(side_effect=lambda *args, **kwargs: self.owners),
            query=AsyncMock(side_effect=self.query),
            runtime_call=AsyncMock(return_value=runner.MAX_SPEND),
            account_next_index=AsyncMock(return_value=3),
            spec_version=AsyncMock(return_value=498),
        )
        self.backend = self.patcher(runner.bt, "RpcSubstrate", return_value=backend)

    def patcher(self, target, name, **kwargs):
        patcher = patch.object(target, name, **kwargs)
        self.addCleanup(patcher.stop)
        return patcher.start()

    def read_receipt(self):
        return json.loads(self.receipt.read_text())

    def rpc(self, method, params=None):
        if method == "chain_getHeader":
            return {"number": "0x64" if params == [FINALIZED] else "0x65"}
        return {"chain_getBlockHash": runner.GENESIS, "eth_chainId": "0x3b1"}[method]

    def query(self, module, item, *args, **kwargs):
        if module == "System":
            return {"data": {"free": self.initial["balance_rao"], "frozen": 0}}
        return self.storage[item]

    def submit(self, *args, **kwargs):
        self.assertEqual(self.read_receipt()["status"], "submission_pending")
        self.assertEqual(self.read_receipt()["extrinsic_hash"], TX_HASH)
        return self.report

    def onchain_verification(self, *, event="NetworkAdded", event_args=(321, 1),
                             owner=OWNER, raw_tx=SIGNED_BYTES):
        """Run the real independent verifier against separate fake chain reads."""
        def rpc(method, *params):
            saved = self.read_receipt()
            self.assertEqual(saved["status"], "recorded")
            self.assertEqual((saved["height"], saved["index"], saved["block_hash"]),
                             (102, 0, INCLUDED))
            if method == "chain_getBlockHash":
                return {0: runner.GENESIS, 102: INCLUDED}[params[0]]
            if method == "chain_getFinalizedHead":
                return INCLUDED
            if method == "chain_getHeader":
                return {"number": hex(102)}
            if method == "chain_getBlock":
                return {"block": {"extrinsics": ["0x" + raw_tx.hex()]}}
            self.fail(f"unexpected verifier call {method}")

        def query(item, params=None):
            if item == ("System", "Events"):
                return [
                    {"phase": "ApplyExtrinsic", "extrinsic_idx": 0,
                     "event": {"module_id": module, "event_id": name, "attributes": attrs}}
                    for module, name, attrs in [("SubtensorModule", event, event_args),
                                                ("System", "ExtrinsicSuccess", [])]
                ]
            if item == runner.ST.SubnetOwner:
                return owner
            if item == runner.ST.FirstEmissionBlockNumber:
                return event_args[1]
            self.fail(f"unexpected verifier storage {item}")

        view = SimpleNamespace(block_info=lambda: SimpleNamespace(hash=INCLUDED), query=query)
        client = SimpleNamespace(at=lambda height: view)
        self.patcher(runner.verify_registration, "rpc", side_effect=rpc)
        return self.patcher(runner.bt, "Subtensor",
                            return_value=Mock(__enter__=Mock(return_value=client),
                                              __exit__=Mock(return_value=None)))

    async def test_blocked_registration_leaves_wallet_and_chain_untouched(self):
        self.initial.update(opens_at=101, network_and_budget_gate=False)
        with self.assertRaisesRegex(runner.Blocked, "opens at block 101"):
            await runner.run(self.args, self.loader)
        self.loader.assert_not_called()
        self.client.assert_not_called()
        self.raw.submit_extrinsic.assert_not_awaited()
        self.assertFalse(self.receipt.exists())

    async def test_already_owned_prevents_registration(self):
        self.initial.update(owned_netuids=[321], network_and_budget_gate=False)
        with self.assertRaisesRegex(runner.Blocked, "already has a subnet"):
            await runner.run(self.args, self.loader)
        self.loader.assert_not_called()
        self.raw.submit_extrinsic.assert_not_awaited()

    async def test_plan_over_registration_spend_cap(self):
        self.initial.update(registration_cost_rao=runner.MAX_SPEND + 1,
                            network_and_budget_gate=False)
        with self.assertRaisesRegex(runner.Blocked, "registration cost quote"):
            await runner.run(self.args, self.loader)
        self.loader.assert_not_called()

    async def test_plan_fee_at_exclusive_limit_or_unknown_never_loads_signer(self):
        for fee in (None, SimpleNamespace(rao=runner.FEE_LIMIT)):
            with self.subTest(fee=fee):
                self.plan.fee = fee
                with self.assertRaisesRegex(runner.Blocked, "invalid integer|0.01 test TAO"):
                    await runner.run(self.args, self.loader)
        self.loader.assert_not_called()
        self.raw.submit_extrinsic.assert_not_awaited()

    async def test_dry_run_uses_only_public_inputs(self):
        self.args.execute = False
        result = await runner.run(self.args, self.loader)
        self.assertEqual(result["status"], "dry_run")
        self.assertEqual(result["state"]["spend_quote_rao"], runner.MAX_SPEND)
        self.loader.assert_not_called()
        self.raw.create_signed_extrinsic.assert_not_awaited()
        self.raw.submit_extrinsic.assert_not_awaited()
        self.assertFalse(self.receipt.exists())

    async def test_fresh_fee_is_checked_after_signing(self):
        self.raw.get_payment_info.return_value = {"partial_fee": runner.FEE_LIMIT}
        with self.assertRaisesRegex(runner.Blocked, "0.01 test TAO"):
            await runner.run(self.args, self.loader)
        self.raw.create_signed_extrinsic.assert_awaited_once()
        self.raw.submit_extrinsic.assert_not_awaited()
        self.assertFalse(self.receipt.exists())

    async def test_activation_checks_unique_owner_first_emission_and_actual_delay(self):
        self.args.operation, self.args.hotkey, self.args.netuid = "activate", None, 321
        self.owners = [(321, OWNER), (322, OWNER)]
        with self.assertRaisesRegex(runner.Blocked, "unique subnet"):
            await runner.run(self.args, self.loader)
        self.owners.pop()
        self.storage["FirstEmissionBlockNumber"] = 97
        with self.assertRaisesRegex(runner.Blocked, "already activated"):
            await runner.run(self.args, self.loader)
        self.storage.update(FirstEmissionBlockNumber=None, StartCallDelay=6)
        with self.assertRaisesRegex(runner.Blocked, "opens at block 101"):
            await runner.run(self.args, self.loader)
        self.loader.assert_not_called()
        self.raw.submit_extrinsic.assert_not_awaited()

    async def test_wrong_websocket_chain_id_blocks(self):
        self.raw.rpc_request.side_effect = lambda method, params=None: (
            "0x3c4" if method == "eth_chainId" else self.rpc(method, params))
        with self.assertRaisesRegex(runner.Blocked, "not the pinned"):
            await runner.run(self.args, self.loader)
        self.loader.assert_not_called()
        self.raw.submit_extrinsic.assert_not_awaited()

    async def test_finalized_registration_is_independently_verified_and_only_attempted_once(self):
        verifier = self.onchain_verification()
        result = await runner.run(self.args, self.loader)
        self.assertEqual(result, self.read_receipt())
        self.assertEqual(result["status"], "verified")
        self.assertEqual(result["netuid"], 321)
        self.assertEqual(result["actual_fee_rao"], 4_000)
        verifier.assert_called_once_with(runner.ENDPOINT, fallback_endpoints=[], archive_endpoints=[])
        self.backend.assert_called_once_with(runner.ENDPOINT, fallback_endpoints=[],
                                             archive_endpoints=[])
        with self.assertRaisesRegex(runner.Blocked, "already exists"):
            await runner.run(self.args, self.loader)
        self.loader.assert_called_once()
        self.raw.submit_extrinsic.assert_awaited_once()
        self.assertEqual(self.raw.submit_extrinsic.call_args.kwargs,
                         {"wait_for_inclusion": True, "wait_for_finalization": True})

    async def test_finalized_activation_verifies_emission_event_and_storage(self):
        self.args.operation, self.args.hotkey, self.args.netuid = "activate", None, 321
        self.owners = [(321, OWNER)]
        self.onchain_verification(event="FirstEmissionBlockNumberSet", event_args=(321, 103))
        result = await runner.run(self.args, self.loader)
        self.assertEqual(result["verification"]["first_emission_block"], 103)
        self.assertEqual(result["state"]["start_call_delay"], 4)
        self.assertEqual(result["state"]["spend_quote_rao"], 0)

    async def test_independent_hash_mismatch_preserves_finalized_coordinates(self):
        self.onchain_verification(raw_tx=b"different transaction")
        with self.assertRaisesRegex(runner.Blocked, "verification incomplete"):
            await runner.run(self.args, self.loader)
        recorded = self.read_receipt()
        self.assertEqual(recorded["status"], "verification_failed")
        self.assertEqual(recorded["extrinsic_hash"], TX_HASH)
        self.assertEqual(recorded["block_hash"], INCLUDED)
        self.assertEqual((recorded["height"], recorded["index"]), (102, 0))
        self.raw.submit_extrinsic.assert_awaited_once()

    async def test_transport_failure_preserves_hash_and_stops(self):
        self.raw.submit_extrinsic.side_effect = TimeoutError
        with self.assertRaisesRegex(runner.Blocked, "outcome unknown"):
            await runner.run(self.args, self.loader)
        recorded = self.read_receipt()
        self.assertEqual(recorded["status"], "submission_unknown")
        self.assertEqual(recorded["extrinsic_hash"], TX_HASH)
        self.raw.submit_extrinsic.assert_awaited_once()


if __name__ == "__main__":
    unittest.main()
