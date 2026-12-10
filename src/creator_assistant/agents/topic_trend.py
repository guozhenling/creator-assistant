def select_rising_topics(topic_rows: list[dict], threshold: float) -> list[dict]:
    return [row for row in topic_rows if row["trend_score"] >= threshold]
