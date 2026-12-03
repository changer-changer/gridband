import json
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path

from bittensor import http_auth
from check_fixed_slot import counterexample
from .fixed_slot_http import COMMIT, HEADER, RECEIPT, REVEAL, SETTLEMENT, digest, encode, run


class FixedSlotHTTPTest(unittest.TestCase):
    def test_signed_transcript(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "fixture.jsonl"
            bound = run(path)
            events = [json.loads(line) for line in path.read_text().splitlines()]
        header, rejected_commit, commit, rejected_reveal, reveal, result = events
        doc = json.loads(header["body"])["manifest"]
        verifier = doc["verifier"]
        (miner, numerator, denominator), = doc["slots"]
        self.assertEqual(Fraction(numerator, denominator), 1)
        self.assertEqual(digest(encode(doc)), bound)
        self.assertEqual([row["reason"] for row in (rejected_commit, rejected_reveal)], ["wrong manifest"] * 2)
        self.assertEqual([row["path"] for row in (rejected_commit, rejected_reveal)], [COMMIT, REVEAL])

        def check_signed(body, headers, route, receiver, signer):
            caller = http_auth.verify(headers, body.encode(), method="POST", path=route,
                                      self_hotkey_ss58=receiver, expected_crypto_type=1,
                                      now_ns=int(headers[http_auth.HEADER_NONCE]),
                                      nonce_store=http_auth.InMemoryNonceStore())
            self.assertEqual(caller.hotkey_ss58, signer)
            return json.loads(body)

        self.assertEqual(check_signed(header["body"], header["auth"], HEADER, miner, verifier)["digest"], bound)
        for row, route in ((commit, COMMIT), (reveal, REVEAL)):
            msg = check_signed(row["body"], row["auth"], route, verifier, miner)
            ack = check_signed(row["receipt"], row["receipt_auth"], RECEIPT, miner, verifier)
            self.assertEqual((msg["manifest"], ack["manifest"]), (bound, bound))
            self.assertEqual(ack["request_hash"], digest(row["body"].encode()))
        settlement = check_signed(result["body"], result["auth"], SETTLEMENT, miner, verifier)
        self.assertEqual(settlement["manifest"], bound)
        self.assertGreaterEqual(settlement["at"], doc["interval_utc_epoch_s"][1])
        self.assertEqual(settlement["payments"], {miner: "1"})

    def test_expected_payment_regression(self):
        honest, false = counterexample()
        self.assertEqual(honest, (0, Fraction(19, 20)))
        self.assertEqual(false, (Fraction(1, 20), Fraction(1, 20)))
