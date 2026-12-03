"""Offline, single-slot audit; claimed timestamps and synthetic truth are not independent evidence."""
import argparse
import json
from fractions import Fraction
from pathlib import Path

from bittensor import http_auth
from fixed_slot import FixedSlotPayment
from gridband import Forecast, commitment

from .fixed_slot_http import COMMIT, HEADER, RECEIPT, REVEAL, SETTLEMENT, digest, encode


def require(condition, message):
    if not condition:
        raise ValueError(message)


def audit(events, expected_manifest=None):
    signed = [e for e in events if e["event"] != "rejected"]
    require([e["event"] for e in signed] ==
            ["manifest", "accepted", "accepted", "fixture_settlement"], "wrong transcript sequence")
    header, committed, revealed, settlement = signed
    doc = json.loads(header["body"])["manifest"]
    marker = digest(encode(doc))
    require(not expected_manifest or marker == expected_manifest, "manifest differs from trusted digest")
    require((doc["version"], doc["source"], doc["unit"]) ==
            ("gridband/fixed-slot/v1", "synthetic-two-point-v1", "kW"),
            "not a supported synthetic fixture")
    verifier = doc["verifier"]
    (miner, num, den), = doc["slots"]
    require(verifier != miner, "participant and verifier have the same identity")
    policy = FixedSlotPayment(*doc["integer_domain"], ((miner, Fraction(num, den)),))
    start, end = doc["interval_utc_epoch_s"]
    require(doc["opens"] < doc["commit_end"] < doc["reveal_end"] <= start < end,
            "invalid declared round windows")
    nonce_store = http_auth.InMemoryNonceStore()

    def read(body, headers, route, receiver, signer):
        # Historical signatures use claimed nonce time; this is not a timestamp authority.
        checked = http_auth.verify(
            headers, body.encode(), method="POST", path=route, self_hotkey_ss58=receiver,
            expected_crypto_type=1, now_ns=int(headers[http_auth.HEADER_NONCE]),
            nonce_store=nonce_store,
        )
        require(checked.hotkey_ss58 == signer, "wrong signer")
        return json.loads(body)

    manifest = read(header["body"], header["auth"], HEADER, miner, verifier)
    require(manifest["digest"] == marker, "incorrect signed manifest digest")
    reports = []
    for event, route, low, high in (
            (committed, COMMIT, doc["opens"], doc["commit_end"]),
            (revealed, REVEAL, doc["commit_end"], doc["reveal_end"])):
        require(event["path"] == route, "wrong route")
        body = read(event["body"], event["auth"], route, verifier, miner)
        ack = read(event["receipt"], event["receipt_auth"], RECEIPT, miner, verifier)
        require(body["manifest"] == marker and ack["manifest"] == marker and
                ack["path"] == route and ack["request_hash"] == digest(event["body"].encode()) and
                low <= ack["received_at"] < high, "invalid receipt or acceptance window")
        reports.append(body)
    commit_doc, reveal = reports
    forecast = Forecast(*reveal["kw"])
    require(commit_doc["commitment"] == commitment(marker, miner, forecast, reveal["secret"]),
            "reveal does not open signed commitment")
    result = read(settlement["body"], settlement["auth"], SETTLEMENT, miner, verifier)
    require(result["manifest"] == marker and result["at"] >= end, "wrong or premature settlement")
    payments = {m: str(amount) for m, amount in policy.settle(
        result["synthetic_actual_kw"], ((miner, forecast),))}
    require(result["payments"] == payments, "signed settlement does not match recomputed payment")
    return dict(result="verified local fixture", manifest=marker, signed_messages=6,
                source=doc["source"], computed_payment=payments)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("transcript", type=Path)
    p.add_argument("--expect-manifest")
    x = p.parse_args()
    print(json.dumps(audit([json.loads(row) for row in x.transcript.read_text().splitlines()],
                           x.expect_manifest), indent=2))
