def exponential_backoff_seconds(
    attempt_count: int,
    base_seconds: int = 2,
    max_seconds: int = 300,
) -> int:
    delay = base_seconds * (2 ** max(attempt_count - 1, 0))
    return min(delay, max_seconds)
