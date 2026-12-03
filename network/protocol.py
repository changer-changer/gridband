"""GridBand miner submissions over Bittensor v11 signed POST messages."""

import json

from bittensor import http_auth
from core.gridband import Forecast, commitment


COMMIT = "/gridband/v1/commit"
REVEAL = "/gridband/v1/reveal"


def signed_submission(path, signer, receiver, round_id, forecast, secret):
    if path == COMMIT:
        payload = {"digest": commitment(round_id, signer.ss58_address, forecast, secret)}
    elif path == REVEAL:
        payload = {"p10": forecast.p10, "p50": forecast.p50, "p90": forecast.p90, "nonce": secret}
    else:
        raise ValueError("unknown submission path")
    payload["round"] = round_id
    body = json.dumps(payload, separators=(",", ":")).encode()
    headers = http_auth.sign(signer, method="POST", path=path, receiver_ss58=receiver, body=body)
    return headers, body


def receive(round_state, receiver, method, path, headers, body, received_at):
    """One serial validator. Configure trusted senders before dispatch."""
    caller = http_auth.verify(headers, body, method=method, path=path, self_hotkey_ss58=receiver)
    if method != "POST" or path not in (COMMIT, REVEAL):
        raise ValueError("unknown method or path")
    payload = json.loads(body)
    fields = {"round", "digest"} if path == COMMIT else {"round", "p10", "p50", "p90", "nonce"}
    if not isinstance(payload, dict) or payload.keys() != fields or payload["round"] != round_state.round_id:
        raise ValueError("invalid submission fields or wrong round")
    miner = caller.hotkey_ss58
    if path == COMMIT:
        if not isinstance(payload["digest"], str):
            raise ValueError("invalid commitment digest")
        round_state.commit(received_at, miner, payload["digest"])
    else:
        forecast = Forecast(payload["p10"], payload["p50"], payload["p90"])
        round_state.reveal(received_at, miner, forecast, payload["nonce"])
