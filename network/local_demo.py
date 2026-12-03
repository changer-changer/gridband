"""Run one local, signed GridBand HTTP round in two spawned processes."""

import argparse
import hashlib
import json
import multiprocessing
import os
import time
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from secrets import token_hex

from bittensor import http_auth
from bittensor.keyfiles import Keypair
from core.gridband import Forecast, Round
from .protocol import COMMIT, REVEAL, receive, signed_submission


HOST = "127.0.0.1"
LIMIT = 4096
RECEIPT = "/gridband/v1/receipt"


def new_key():
    return Keypair.create_from_mnemonic(Keypair.generate_mnemonic())


def record(stream, **event):
    stream.write(json.dumps(event, separators=(",", ":")) + "\n")
    stream.flush()


def validator(pipe, miner, output):
    key = new_key()
    http_auth.configure_verifier(key.ss58_address, trusted_sender_schemes={miner: 1})

    class Handler(BaseHTTPRequestHandler):
        timeout = 2

        def log_message(self, *args):
            pass

        def do_POST(self):
            sizes = self.headers.get_all("Content-Length", [])
            if (len(sizes) != 1 or not sizes[0].isascii() or not sizes[0].isdigit()
                    or len(sizes[0]) > 4 or not 0 < int(sizes[0]) <= LIMIT
                    or "Transfer-Encoding" in self.headers):
                self.send_error(413)
                return
            body = self.rfile.read(int(sizes[0]))
            if len(body) != int(sizes[0]):
                self.send_error(400)
                return
            now = int(time.time())
            try:
                receive(state, key.ss58_address, "POST", self.path, self.headers, body, now)
            except http_auth.AuthError:
                self.send_error(403)
                return
            except (ValueError, RecursionError):
                self.send_error(400)
                return

            receipt = json.dumps({"round": state.round_id, "path": self.path, "received_at": now,
                                  "request_sha256": hashlib.sha256(body).hexdigest()}).encode()
            # btauth authenticates a logical receipt message carried in the HTTP response.
            signed = http_auth.sign(key, method="POST", path=RECEIPT, receiver_ss58=miner, body=receipt)
            request_auth = {k: v for k, v in self.headers.items() if k.lower().startswith("x-bittensor-")}
            record(stream, event="accepted", path=self.path, body=body.decode(), auth=request_auth,
                   receipt=receipt.decode(), receipt_auth=signed)
            self.send_response(200)
            for name, value in signed.items():
                self.send_header(name, value)
            self.send_header("Content-Length", str(len(receipt)))
            self.end_headers()
            self.wfile.write(receipt)

    with HTTPServer((HOST, 0), Handler) as server, open(output, "x", encoding="utf-8") as stream:
        opens = int(time.time())
        state = Round(token_hex(12), opens, opens + 4, opens + 8, opens + 8, last_kw=80)
        config = dict(round=state.round_id, port=server.server_port, validator=key.ss58_address,
                      miner=miner, opens=opens, commit_end=state.commit_end, reveal_end=state.reveal_end,
                      target=state.target)
        record(stream, event="open", validator_pid=os.getpid(), **config)
        pipe.send(config)
        server.timeout = 0.2
        while time.time() < state.target:
            server.handle_request()
        now = int(time.time())
        baseline, losses, rewards = state.settle(now, actual=100)
        record(stream, event="settled", at=now, actual_fixture_kw=100, baseline=str(baseline),
               losses={m: str(losses[f]) for m, (_, f) in state.reveals.items()},
               rewards={m: str(v) for m, v in rewards.items()})
        if miner not in state.reveals:
            raise RuntimeError("round closed without a reveal")


def miner(pipe):
    key = new_key()
    pipe.send(key.ss58_address)
    config = pipe.recv()
    receiver = config["validator"]
    http_auth.configure_verifier(key.ss58_address, trusted_sender_schemes={receiver: 1})
    forecast, secret = Forecast(90, 100, 110), token_hex(32)
    for path in (COMMIT, REVEAL):
        if path == REVEAL:
            time.sleep(max(0, config["commit_end"] - time.time()))
        headers, body = signed_submission(path, key, receiver, config["round"], forecast, secret)
        client = HTTPConnection(HOST, config["port"], timeout=3)
        try:
            client.request("POST", path, body, headers)
            response = client.getresponse()
            receipt = response.read(LIMIT + 1)
            if response.status != 200 or len(receipt) > LIMIT:
                raise RuntimeError(f"submission failed: HTTP {response.status}")
            http_auth.verify(response.headers, receipt, method="POST", path=RECEIPT,
                             self_hotkey_ss58=key.ss58_address)
            data = json.loads(receipt)
            if (data["request_sha256"] != hashlib.sha256(body).hexdigest()
                    or data["path"] != path or data["round"] != config["round"]):
                raise ValueError("receipt does not acknowledge this submission")
        finally:
            client.close()


def wait_message(pipe):
    if not pipe.poll(15):
        raise TimeoutError("child did not finish startup")
    return pipe.recv()


def run(output):
    if Path(output).exists():
        raise FileExistsError(output)
    ctx = multiprocessing.get_context("spawn")
    miner_pipe, miner_end = ctx.Pipe()
    validator_pipe, validator_end = ctx.Pipe()
    workers = []
    try:
        client = ctx.Process(target=miner, args=(miner_end,))
        client.start()
        workers.append(client)
        miner_end.close()
        address = wait_message(miner_pipe)
        server = ctx.Process(target=validator, args=(validator_end, address, output))
        server.start()
        workers.append(server)
        validator_end.close()
        config = wait_message(validator_pipe)
        miner_pipe.send(config)
        for worker in workers:
            worker.join(16)
            if worker.exitcode != 0:
                raise RuntimeError(f"child {worker.pid} failed (exit={worker.exitcode})")
        return client.pid, server.pid
    finally:
        for worker in workers:
            if worker.is_alive():
                worker.kill()
            worker.join()
        for pipe in (miner_pipe, miner_end, validator_pipe, validator_end):
            pipe.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", help="new JSONL transcript file")
    output = parser.parse_args().output
    miner_pid, validator_pid = run(output)
    print(f"round settled: miner pid={miner_pid}, validator pid={validator_pid}, transcript={output}")
