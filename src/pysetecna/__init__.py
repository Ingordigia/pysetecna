"""Python library for Setecna Reg System API."""

from .client import SetecnaClient
from .exceptions import (
    AuthenticationError,
    ConnectionError,
    InvalidResponseError,
    SetecnaError,
    TimeoutError,
)
from .models import ForcingMode, Season, SystemData, ZoneData

__version__ = "0.1.0"

__all__ = [
    "SetecnaClient",
    "SetecnaError",
    "AuthenticationError",
    "ConnectionError",
    "InvalidResponseError",
    "TimeoutError",
    "SystemData",
    "ZoneData",
    "Season",
    "ForcingMode",
]
