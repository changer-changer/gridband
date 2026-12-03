"""Read a finalized testnet identity, activation, and weight-policy snapshot."""
import argparse
import json

from preflight import ENDPOINT, GENESIS, bt, rpc


def inspect(netuid, owner):
    if rpc("chain_getBlockHash", 0) != GENESIS or int(rpc("eth_chainId"), 16) != 945:
        raise ValueError("unexpected chain")
    head = rpc("chain_getFinalizedHead")
    height = int(rpc("chain_getHeader", head)["number"], 16)
    st = bt.storage.SubtensorModule
    with bt.Subtensor(ENDPOINT, fallback_endpoints=[], archive_endpoints=[]) as chain:
        view = chain.at(height)
        if view.block_info().hash != head:
            raise ValueError("finalized block hash disagreement")
        if not view.query(st.NetworksAdded, [netuid]):
            raise ValueError("subnet does not exist at finalized head")
        if view.query(st.SubnetOwner, [netuid]) != owner:
            raise ValueError("unexpected subnet owner")
        meta = view.read("metagraph", netuid=netuid)
        if meta["netuid"] != netuid or meta["block"] != height or meta["owner_coldkey"] != owner:
            raise ValueError("metagraph does not match the pinned chain snapshot")
        first = view.query(st.FirstEmissionBlockNumber, [netuid])
        hotkeys = meta["hotkeys"]
        permitted = meta["validator_permit"]
        active = meta["active"]
        if not (len(hotkeys) == len(permitted) == len(active) == meta["num_uids"]):
            raise ValueError("inconsistent UID vectors")
        return dict(
            network="test", block_hash=head, finalized_height=height, netuid=netuid,
            owner=owner, first_emission_block=first, activation_recorded=first is not None,
            emission_gate_open=view.query(st.SubnetEmissionEnabled, [netuid]),
            global_stake_threshold_rao=view.query(st.StakeThreshold),
            neuron_registration_burn_rao=int(meta["burn"]),
            weights={k: meta[k] for k in ("min_allowed_weights", "max_weights_limit",
                                          "weights_version", "weights_rate_limit",
                                          "commit_reveal_weights_enabled")},
            neurons=[dict(uid=uid, hotkey=hotkey, validator_permit=permit, active=is_active)
                     for uid, (hotkey, permit, is_active) in enumerate(zip(hotkeys, permitted, active))],
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("netuid", type=int)
    p.add_argument("owner")
    print(json.dumps(inspect(**vars(p.parse_args())), indent=2))
