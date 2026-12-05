"""Zero-dependency Python SDK & @heartbeat decorator for AlertOnDown.com."""

from .client import AlertOnDown, AlertOnDownError, Heartbeat, heartbeat

__version__ = "1.0.0"
__all__ = ["AlertOnDown", "AlertOnDownError", "Heartbeat", "heartbeat", "__version__"]
