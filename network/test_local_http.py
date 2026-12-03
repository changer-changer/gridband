import hashlib
import json
import multiprocessing
import tempfile
import unittest
from pathlib import Path

from bittensor import http_auth
from .local_demo import COMMIT, RECEIPT, REVEAL, run


class LocalHTTPTest(unittest.TestCase):
    def test_signed_round(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "round.jsonl"
            miner_pid, validator_pid = run(output)
            self.assertNotEqual(miner_pid, validator_pid)
            self.assertFalse({miner_pid, validator_pid} & {p.pid for p in multiprocessing.active_children()})
            config, commit, reveal, settlement = map(json.loads, output.read_text().splitlines())
            self.assertEqual(config["validator_pid"], validator_pid)
            for event, path, start, end in ((commit, COMMIT, config["opens"], config["commit_end"]),
                                           (reveal, REVEAL, config["commit_end"], config["reveal_end"])):
                self.assertEqual(event["path"], path)
                body = event["body"].encode()
                receipt = json.loads(event["receipt"])
                self.assertEqual(hashlib.sha256(body).hexdigest(), receipt["request_sha256"])
                self.assertTrue(start <= receipt["received_at"] < end)
                for msg, headers, route, sender, receiver in (
                    (body, event["auth"], path, config["miner"], config["validator"]),
                    (event["receipt"].encode(), event["receipt_auth"], RECEIPT,
                     config["validator"], config["miner"]),
                ):
                    # Offline inspection at recorded nonce time tests signatures, not freshness.
                    caller = http_auth.verify(headers, msg, method="POST", path=route,
                                              self_hotkey_ss58=receiver, expected_crypto_type=1,
                                              now_ns=int(headers[http_auth.HEADER_NONCE]))
                    self.assertEqual(caller.hotkey_ss58, sender)
            self.assertGreaterEqual(settlement["at"], config["target"])
            self.assertEqual(settlement["rewards"], {config["miner"]: "14/15"})
