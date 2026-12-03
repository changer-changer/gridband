"""Verify a finalized testnet NetworkAdded event against an expected owner.

Run with the preflight SDK environment: verify_registration.py HEIGHT INDEX OWNER
No wallet access, transaction submission or fallback to other networks.
"""
import argparse
import hashlib
import json

from preflight import ENDPOINT, GENESIS, bt, rpc


def verify(height, index, expected_owner):
    if height < 0 or index < 0 or rpc("chain_getBlockHash", 0) != GENESIS:
        raise ValueError("invalid coordinates or wrong network")
    finalized = rpc("chain_getFinalizedHead")
    if height > int(rpc("chain_getHeader", finalized)["number"], 16):
        raise ValueError("block not finalized")
    block_hash = rpc("chain_getBlockHash", height)
    raw = rpc("chain_getBlock", block_hash)["block"]["extrinsics"][index]
    with bt.Subtensor(ENDPOINT, fallback_endpoints=[], archive_endpoints=[]) as client:
        view = client.at(height)
        if view.block_info().hash != block_hash:
            raise ValueError("RPC and SDK disagree on block hash")
        events = [e["event"] for e in view.query(("System", "Events"))
                  if e["phase"] == "ApplyExtrinsic" and e["extrinsic_idx"] == index]
        added = [e for e in events if (e["module_id"], e["event_id"]) ==
                 ("SubtensorModule", "NetworkAdded")]
        if len(added) != 1 or not any((e["module_id"], e["event_id"]) ==
                                      ("System", "ExtrinsicSuccess") for e in events):
            raise ValueError("no unique successful NetworkAdded for this extrinsic")
        netuid = added[0]["attributes"][0]
        owner = view.query(bt.storage.SubtensorModule.SubnetOwner, [netuid])
        if owner != expected_owner:
            raise ValueError("NetworkAdded belongs to a different owner")
    return dict(network="test", block_hash=block_hash, height=height, index=index,
                extrinsic_hash="0x" + hashlib.blake2b(bytes.fromhex(raw[2:]),
                                                       digest_size=32).hexdigest(),
                netuid=netuid, owner=owner)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("height", type=int)
    p.add_argument("index", type=int)
    p.add_argument("owner")
    print(json.dumps(verify(**vars(p.parse_args())), indent=2))
