"""Exceptions for Setecna API."""


class SetecnaError(Exception):
    """Base exception for Setecna API."""


class AuthenticationError(SetecnaError):
    """Authentication failed."""


class ConnectionError(SetecnaError):
    """Connection to API failed."""


class InvalidResponseError(SetecnaError):
    """Invalid response from API."""


class TimeoutError(SetecnaError):
    """Request timeout."""
