def summarize_gap(target: dict, peers: list[dict]) -> dict:
    peer_avg = sum(peer["hit_rate"] for peer in peers) / max(len(peers), 1)
    return {"hit_rate_gap": peer_avg - target["hit_rate"]}
