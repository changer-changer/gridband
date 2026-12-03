"""Local btauth/1 smoke: serialized messages, no HTTP server or chain."""

from fractions import Fraction
from importlib.metadata import version
from secrets import token_hex
from unittest import TestCase

from bittensor import http_auth
from bittensor.keyfiles import Keypair
from core.gridband import Forecast, Round
from .protocol import COMMIT, REVEAL, receive, signed_submission


def ephemeral_key():
    return Keypair.create_from_mnemonic(Keypair.generate_mnemonic())


def run():
    checks = TestCase()
    miner = ephemeral_key()
    validator = ephemeral_key().ss58_address
    round_state = Round("fixture:hour-1", opens=10, commit_end=20, reveal_end=30, target=40, last_kw=80)
    forecast, secret = Forecast(90, 100, 110), token_hex(32)
    http_auth.configure_verifier(validator, trusted_sender_schemes={miner.ss58_address: miner.crypto_type})
    try:
        def submit(path, signer=miner):
            return signed_submission(path, signer, validator, round_state.round_id, forecast, secret)

        headers, body = submit(COMMIT)
        with checks.assertRaises(http_auth.BadSignature):
            receive(round_state, validator, "POST", COMMIT, headers, body + b" ", 11)
        with checks.assertRaises(http_auth.BadSignature):
            receive(round_state, validator, "POST", COMMIT, *submit(COMMIT, ephemeral_key()), 11)
        checks.assertEqual(round_state.commits, {})
        receive(round_state, validator, "POST", COMMIT, headers, body, 11)
        with checks.assertRaises(http_auth.ReplayedRequest):
            receive(round_state, validator, "POST", COMMIT, headers, body, 12)
        with checks.assertRaisesRegex(ValueError, "reveal window"):
            receive(round_state, validator, "POST", REVEAL, *submit(REVEAL), 19)
        receive(round_state, validator, "POST", REVEAL, *submit(REVEAL), 21)
        baseline, losses, rewards = round_state.settle(40, actual=100)
        checks.assertEqual((baseline, losses[forecast], rewards[miner.ss58_address]),
                           (10, Fraction(2, 3), Fraction(14, 15)))
        print(f"bittensor={version('bittensor')} protocol={http_auth.PROTOCOL}")
        print("rejected: modified body, unlisted miner, replay, early reveal")
        print(f"accepted: signed commit + reveal; baseline={baseline} loss={losses[forecast]} "
              f"offline_reward={rewards[miner.ss58_address]}")
    finally:
        http_auth.clear_verifier(validator)


if __name__ == "__main__":
    run()
