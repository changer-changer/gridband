"""Signed local fixed-slot example. Run with PYTHONPATH=core (see README)."""

import argparse
import hashlib
import json
import multiprocessing
import time
from dataclasses import dataclass
from fractions import Fraction
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, HTTPServer
from secrets import token_hex

from bittensor import http_auth
from fixed_slot import FixedSlotPayment
from gridband import Forecast, Round, commitment
from .local_demo import HOST, LIMIT, new_key, record, wait_message


ROOT = "/gridband/fixed-slot/v1"
HEADER, COMMIT, REVEAL, RECEIPT = (ROOT + "/" + p for p in ("manifest", "commit", "reveal", "receipt"))
SETTLEMENT = ROOT + "/settlement"


def encode(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")


def digest(body):
    return hashlib.sha256(body).hexdigest()


@dataclass(frozen=True)
class Manifest:
    opens: int
    commit_end: int
    reveal_end: int
    interval_start: int
    interval_end: int
    verifier: str
    rule: FixedSlotPayment
    market: str = "local-fixture-market"
    source: str = "synthetic-two-point-v1"
    commodity: str = "interval-average electricity demand"
    unit: str = "kW"
    version: str = "gridband/fixed-slot/v1"

    def document(self):
        return dict(version=self.version, verifier=self.verifier, opens=self.opens,
                    commit_end=self.commit_end, reveal_end=self.reveal_end,
                    interval_utc_epoch_s=[self.interval_start, self.interval_end],
                    market=self.market, source=self.source, commodity=self.commodity, unit=self.unit,
                    integer_domain=[self.rule.min_kw, self.rule.max_kw],
                    slots=[[identity, budget.numerator, budget.denominator]
                           for identity, budget in self.rule.slots])


def envelope(key, receiver, route, obj):
    body = encode(obj)
    auth = http_auth.sign(key, method="POST", path=route, body=body, receiver_ss58=receiver)
    return body, auth


def verify(auth, body, route, receiver, expected):
    caller = http_auth.verify(auth, body, method="POST", path=route,
                              self_hotkey_ss58=receiver, expected_crypto_type=1)
    if caller.hotkey_ss58 != expected:
        raise ValueError("unexpected signer")
    return json.loads(body)


def serve(pipe, participant, output):
    key = new_key()
    opens = int(time.time())
    rule = FixedSlotPayment(0, 100, ((participant, Fraction(1)),))
    manifest = Manifest(opens, opens + 3, opens + 6, opens + 6, opens + 7, key.ss58_address, rule)
    doc = manifest.document()
    fingerprint = digest(encode(doc))
    state = Round(fingerprint, opens, manifest.commit_end, manifest.reveal_end, manifest.interval_start, 0)
    header, header_auth = envelope(key, participant, HEADER, {"manifest": doc, "digest": fingerprint})

    class Handler(BaseHTTPRequestHandler):
        timeout = 2

        def log_message(self, *args):
            pass

        def respond(self, body, auth):
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            for k, v in auth.items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path == HEADER:
                self.respond(header, header_auth)
            else:
                self.send_error(404)

        def do_POST(self):
            lengths = self.headers.get_all("Content-Length", [])
            if (len(lengths) != 1 or not lengths[0].isascii() or not lengths[0].isdigit()
                    or len(lengths[0]) > 4 or not 0 < int(lengths[0]) <= LIMIT
                    or "Transfer-Encoding" in self.headers):
                self.send_error(413)
                return
            body = self.rfile.read(int(lengths[0]))
            if len(body) != int(lengths[0]):
                self.send_error(400)
                return
            now = int(time.time())
            try:
                msg = verify(self.headers, body, self.path, key.ss58_address, participant)
                if not isinstance(msg, dict) or msg.get("manifest") != fingerprint:
                    record(stream, event="rejected", path=self.path, reason="wrong manifest", at=now)
                    raise ValueError("wrong manifest")
                if self.path == COMMIT and msg.keys() == {"manifest", "commitment"}:
                    state.commit(now, participant, msg["commitment"])
                elif self.path == REVEAL and msg.keys() == {"manifest", "kw", "secret"}:
                    forecast = Forecast(*msg["kw"])
                    if not rule.min_kw <= forecast.p10 <= forecast.p90 <= rule.max_kw:
                        raise ValueError("outside domain")
                    state.reveal(now, participant, forecast, msg["secret"])
                else:
                    raise ValueError("invalid submission")
            except http_auth.AuthError:
                self.send_error(403)
                return
            except (ValueError, TypeError, RecursionError):
                self.send_error(400)
                return
            receipt, auth = envelope(key, participant, RECEIPT, dict(manifest=fingerprint,
                                     path=self.path, received_at=now, request_hash=digest(body)))
            request_auth = {k: v for k, v in self.headers.items() if k.lower().startswith("x-bittensor-")}
            record(stream, event="accepted", path=self.path, body=body.decode(), auth=request_auth,
                   receipt=receipt.decode(), receipt_auth=auth)
            self.respond(receipt, auth)

    with open(output, "x", encoding="utf-8") as stream, HTTPServer((HOST, 0), Handler) as server:
        record(stream, event="manifest", body=header.decode(), auth=header_auth)
        pipe.send((server.server_port, key.ss58_address))
        server.timeout = 0.1
        while time.time() < manifest.interval_end:
            server.handle_request()
        verified = tuple((m, f) for m, (_, f) in state.reveals.items())
        payments = rule.settle(0, verified)
        result, auth = envelope(key, participant, SETTLEMENT, dict(at=int(time.time()), manifest=fingerprint,
                                synthetic_actual_kw=0, payments={m: str(v) for m, v in payments}))
        record(stream, event="fixture_settlement", body=result.decode(), auth=auth)
        if participant not in state.reveals:
            raise RuntimeError("missing reveal")


def exchange(port, method, path, body=None, headers=None):
    client = HTTPConnection(HOST, port, timeout=2)
    try:
        client.request(method, path, body, headers or {})
        response = client.getresponse()
        data = response.read(LIMIT + 1)
        if len(data) > LIMIT:
            raise ValueError("oversized response")
        return response.status, data, response.headers
    finally:
        client.close()


def run(output):
    key = new_key()
    miner = key.ss58_address
    ctx = multiprocessing.get_context("spawn")
    parent, child = ctx.Pipe(duplex=False)
    worker = ctx.Process(target=serve, args=(child, miner, output))
    worker.start()
    child.close()
    try:
        port, verifier = wait_message(parent)
        status, body, auth = exchange(port, "GET", HEADER)
        if status != 200:
            raise ValueError("manifest unavailable")
        header = verify(auth, body, HEADER, miner, verifier)
        doc, bound = header["manifest"], header["digest"]
        # Check the fixture terms before committing, independently of the server.
        t = doc["opens"]
        expected = Manifest(t, t + 3, t + 6, t + 6, t + 7, verifier,
                            FixedSlotPayment(0, 100, ((miner, Fraction(1)),)))
        if encode(doc) != encode(expected.document()) or bound != digest(encode(doc)):
            raise ValueError("unexpected manifest terms")
        forecast, secret = Forecast(0, 0, 0), token_hex(32)
        commit = {"manifest": bound, "commitment": commitment(bound, miner, forecast, secret)}
        reveal = {"manifest": bound, "kw": [0, 0, 0], "secret": secret}

        def submit(path, payload, *, reject=False):
            body, auth = envelope(key, verifier, path, payload)
            status, receipt, signature = exchange(port, "POST", path, body, auth)
            if reject:
                if status != 400:
                    raise ValueError(f"expected rejection: HTTP {status}")
                return
            if status != 200:
                raise ValueError(f"submission failed: HTTP {status}")
            ack = verify(signature, receipt, RECEIPT, miner, verifier)
            start, end = ((t, expected.commit_end) if path == COMMIT
                          else (expected.commit_end, expected.reveal_end))
            if (ack["manifest"] != bound or ack["path"] != path or ack["request_hash"] != digest(body)
                    or not start <= ack["received_at"] < end):
                raise ValueError("receipt does not match request and window")

        submit(COMMIT, {**commit, "manifest": "0" * 64}, reject=True)
        submit(COMMIT, commit)
        submit(REVEAL, {**reveal, "kw": [100, 100, 100], "secret": "early-probe"}, reject=True)
        time.sleep(max(0, expected.commit_end - time.time()))
        submit(REVEAL, {**reveal, "manifest": "0" * 64}, reject=True)
        submit(REVEAL, reveal)
        worker.join(10)
        if worker.exitcode != 0:
            raise RuntimeError(f"validator failed (exit={worker.exitcode})")
        return bound
    finally:
        parent.close()
        if worker.is_alive():
            worker.kill()
        worker.join()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", help="new JSONL transcript")
    output = parser.parse_args().output
    print(f"settled fixture manifest {run(output)}; transcript={output}")
