def detect_breakout_items(items: list[dict], threshold: float) -> list[dict]:
    return [item for item in items if item["breakout_score"] >= threshold]
