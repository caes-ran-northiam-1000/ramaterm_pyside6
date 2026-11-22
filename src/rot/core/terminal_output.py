"""Bounds for per-view terminal output and scrollback search helpers."""

PENDING_LIMIT = 2 * 1024 * 1024


def append_bounded(buffer: bytearray, data: bytes, limit: int = PENDING_LIMIT) -> int:
    """Append to a capped buffer and return how many oldest bytes were dropped."""
    if len(data) >= limit:
        buffer.clear()
        buffer.extend(data[-limit:])
        return len(data) - limit
    buffer.extend(data)
    overflow = len(buffer) - limit
    if overflow > 0:
        del buffer[:overflow]
        return overflow
    return 0
