"""GridBand public testnet preflight. No wallet or configurable RPC target."""

import json
import platform
import sys
from datetime import datetime, timezone
from decimal import Decimal
from importlib.metadata import version
from urllib.request import HTTPRedirectHandler, Request, build_opener

import bittensor as bt
from bittensor.settings import NETWORKS

ENDPOINT = "wss://test.finney.opentensor.ai:443"
GENESIS = "0x8f9cf856bf558a14440e75569c9e58594757048d7b3a84b5d25f6bd978263105"


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def rpc(method, *params):
    data = json.dumps(dict(jsonrpc="2.0", id=1, method=method, params=params)).encode()
    request = Request("https://test.finney.opentensor.ai:443", data,
                      {"Content-Type": "application/json"})
    with build_opener(NoRedirect).open(request, timeout=15) as response:
        body = json.load(response)
    if "error" in body:
        raise RuntimeError(body["error"])
    return body["result"]


def inspect(report):
    if report["sdk_version"] != "11.3.8" or NETWORKS["test"] != ENDPOINT:
        raise RuntimeError("SDK version or test endpoint mismatch")
    report["chain"] = rpc("system_chain")
    report["genesis"] = rpc("chain_getBlockHash", 0)
    report["evm_chain_id"] = int(rpc("eth_chainId"), 16)
    if report["genesis"] != GENESIS or report["evm_chain_id"] != 945:
        raise RuntimeError("Unexpected chain identity")
    head = rpc("chain_getFinalizedHead")
    block = int(rpc("chain_getHeader", head)["number"], 16)
    report.update(finalized_hash=head, finalized_height=block)
    with bt.Subtensor(ENDPOINT, fallback_endpoints=[], archive_endpoints=[]) as client:
        view = client.at(block)
        if view.block_info().hash != head:
            raise RuntimeError("SDK snapshot disagrees with finalized hash")
        report["block_time_utc"] = view.timestamp().isoformat()
        report["spec_version"] = view.spec_version
        cost = view.subnets.subnet_registration_cost().rao
        report["subnet_creation_cost_rao"] = cost
        report["subnet_creation_cost_test_tao"] = str(Decimal(cost) / 10**9)
        storage = report["storage"] = {}
        for item in ("NetworkRegistrationStartBlock", "NetworkRateLimit", "TotalNetworks",
                     "SubnetLimit", "StartCallDelay"):
            storage[item] = view.query(("SubtensorModule", item))
        report["registration_start_gate_open"] = block >= storage["NetworkRegistrationStartBlock"]


if __name__ == "__main__":
    result = dict(observed_utc=datetime.now(timezone.utc).isoformat(), endpoint=ENDPOINT,
                  python=platform.python_version(), sdk_version=version("bittensor"))
    try:
        inspect(result)
    except Exception as exc:
        result["blocker"] = f"{type(exc).__name__}: {exc}"
    print(json.dumps(result, indent=2))
    sys.exit(int("blocker" in result))
