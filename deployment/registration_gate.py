"""Public testnet registration gate. No wallet access or writes."""
import json

from preflight import ENDPOINT, GENESIS, bt, rpc


def inspect(owner):
    if rpc("chain_getBlockHash", 0) != GENESIS or int(rpc("eth_chainId"), 16) != 945:
        raise ValueError("RPC is not the pinned testnet")
    head = rpc("chain_getFinalizedHead")
    height = int(rpc("chain_getHeader", head)["number"], 16)
    st = bt.storage.SubtensorModule
    with bt.Subtensor(ENDPOINT, fallback_endpoints=[], archive_endpoints=[]) as client:
        view = client.at(height)
        if view.block_info().hash != head:
            raise ValueError("SDK and RPC disagree on finalized head")
        last = view.query(st.LastRateLimitedBlock, ["NetworkLastRegistered"]) or 0
        delay = view.query(st.NetworkRateLimit)
        opens = max(last + delay if last else 0, view.query(st.NetworkRegistrationStartBlock))
        existing = sorted(uid for uid, who in view.query_map(st.SubnetOwner) if who == owner)
        balance = view.balances.get(owner).rao
        price = view.subnets.subnet_registration_cost().rao
        existential = int(view.constant(bt.constants.Balances.ExistentialDeposit))
        return dict(finalized_block=height, block_hash=head, utc=view.timestamp().isoformat(),
                    owned_netuids=existing, last_registration=last, registration_interval=delay,
                    opens_at=opens, remaining_blocks=max(0, opens-height), balance_rao=balance,
                    registration_cost_rao=price, fee_cap_rao=10_000_000,
                    network_and_budget_gate=(not existing and height >= opens and
                                             0 < price <= 1_000_000_000 and
                                             balance >= price + 10_000_000 + existential))


if __name__ == "__main__":
    import sys
    print(json.dumps(inspect(sys.argv[1]), indent=2))
