"""Command-line action limits."""


def parse_join_limit(value: str) -> int | None:
    if value.strip().lower() in {"unlimited", "piiramatu", "none"}:
        return None
    limit = int(value)
    if limit <= 0:
        raise ValueError("Kasuta positiivset täisarvu või unlimited.")
    return limit


def parse_attack_limit(value: str) -> int | None:
    if value.strip().lower() in {"unlimited", "piiramatu", "none"}:
        return None
    limit = int(value)
    if not 0 <= limit <= 100:
        raise ValueError("Kasuta arvu 0–100 või unlimited.")
    return limit


def parse_refill_limit(value: str) -> int | None:
    if value.strip().lower() in {"unlimited", "piiramatu", "none"}:
        return None
    limit = int(value)
    if limit < 0:
        raise ValueError("Kasuta mittenegatiivset täisarvu või unlimited.")
    return limit
