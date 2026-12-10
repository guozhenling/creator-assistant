def select_accelerating_creators(rows: list[dict], threshold: float) -> list[dict]:
    return [row for row in rows if row["growth_score"] >= threshold]
