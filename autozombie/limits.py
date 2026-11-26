"""Command-line action limits."""


def parse_join_limit(value: str) -> int | None:
    if value.strip().lower() in {"unlimited", "piiramatu", "none"}:
        return None
    limit = int(value)
    if limit <= 0:
        raise ValueError("Enter a positive integer or unlimited.")
    return limit


def parse_attack_limit(value: str) -> int | None:
    if value.strip().lower() in {"unlimited", "piiramatu", "none"}:
        return None
    limit = int(value)
    if not 0 <= limit <= 100:
        raise ValueError("Enter a number from 0 to 100 or unlimited.")
    return limit


def parse_refill_limit(value: str) -> int | None:
    if value.strip().lower() in {"unlimited", "piiramatu", "none"}:
        return None
    limit = int(value)
    if limit < 0:
        raise ValueError("Enter a nonnegative integer or unlimited.")
    return limit
