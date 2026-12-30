from django.utils.timezone import now


def websocket_timestamp() -> str:
    """Return an ISO-8601 timestamp suitable for WebSocket messages."""
    return now().isoformat(timespec="milliseconds").replace("+00:00", "Z")
