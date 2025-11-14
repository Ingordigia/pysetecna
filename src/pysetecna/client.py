"""Setecna API client."""

from __future__ import annotations

import asyncio
import logging
from typing import Any
from urllib.parse import urlencode

import aiohttp
from bs4 import BeautifulSoup

from .exceptions import (
    AuthenticationError,
    ConnectionError,
    InvalidResponseError,
    TimeoutError,
)
from .models import APIResponse, ForcingMode, SystemData

_LOGGER = logging.getLogger(__name__)

BASE_URL = "https://s5a.eu"
DEFAULT_TIMEOUT = 30


class SetecnaClient:
    """Client for Setecna API."""

    def __init__(
        self,
        username: str,
        password: str,
        system_id: str,
        session: aiohttp.ClientSession | None = None,
        timeout: int = DEFAULT_TIMEOUT,
    ) -> None:
        """Initialize the client.
        
        Args:
            username: Login username/email
            password: Login password
            system_id: System ID (station ID)
            session: Optional aiohttp session (will create one if not provided)
            timeout: Request timeout in seconds
        """
        self.username = username
        self.password = password
        self.system_id = system_id
        self._session = session
        self._timeout = timeout
        self._last_timestamp: str | None = None
        self._owned_session = session is None

    async def __aenter__(self) -> SetecnaClient:
        """Async context manager entry."""
        await self.connect()
        return self

    async def __aexit__(self, *args: Any) -> None:
        """Async context manager exit."""
        await self.close()

    async def connect(self) -> None:
        """Initialize connection and authenticate."""
        if self._session is None:
            self._session = aiohttp.ClientSession()
        await self.login()

    async def close(self) -> None:
        """Close the session."""
        if self._owned_session and self._session:
            await self._session.close()
            self._session = None

    def _get_session(self) -> aiohttp.ClientSession:
        """Get the session, raising if not initialized."""
        if self._session is None:
            raise ConnectionError("Client not connected. Call connect() first.")
        return self._session

    async def _extract_csrf_token(self, html: str) -> str | None:
        """Extract CSRF token from HTML meta tag.
        
        Args:
            html: HTML content
            
        Returns:
            CSRF token or None if not found
        """
        soup = BeautifulSoup(html, "html.parser")
        meta_tag = soup.find("meta", attrs={"name": "csrf-token"})
        if meta_tag and isinstance(meta_tag, dict):
            return meta_tag.get("content")
        return None

    async def login(self) -> None:
        """Authenticate with the Setecna API.
        
        Raises:
            AuthenticationError: If authentication fails
            ConnectionError: If connection fails
            TimeoutError: If request times out
        """
        session = self._get_session()
        login_url = f"{BASE_URL}/login"

        try:
            # Get login page to extract CSRF token
            async with session.get(
                login_url, timeout=aiohttp.ClientTimeout(total=self._timeout)
            ) as response:
                if response.status != 200:
                    raise AuthenticationError(
                        f"Failed to load login page: {response.status}"
                    )
                html = await response.text()
                csrf_token = await self._extract_csrf_token(html)
                
                if not csrf_token:
                    raise AuthenticationError("CSRF token not found in login page")

            # Perform login
            login_data = {
                "_token": csrf_token,
                "email": self.username,
                "password": self.password,
            }

            async with session.post(
                login_url,
                data=login_data,
                timeout=aiohttp.ClientTimeout(total=self._timeout),
            ) as response:
                # Successful login typically redirects (302/303) or returns 200
                if response.status not in (200, 302, 303):
                    raise AuthenticationError(
                        f"Login failed with status: {response.status}"
                    )
                
                # Check if we got a session cookie
                if not session.cookie_jar:
                    raise AuthenticationError("No session cookie received after login")

            _LOGGER.debug("Successfully authenticated with Setecna API")

        except asyncio.TimeoutError as err:
            raise TimeoutError("Login request timed out") from err
        except aiohttp.ClientError as err:
            raise ConnectionError(f"Connection error during login: {err}") from err

    async def ask_refresh(self) -> None:
        """Request the system to refresh data.
        
        Should be called before fetch_data() to ensure fresh data.
        
        Raises:
            ConnectionError: If request fails
            TimeoutError: If request times out
        """
        session = self._get_session()
        url = f"{BASE_URL}/station/{self.system_id}/askrefresh?connrq=1"

        try:
            async with session.get(
                url, timeout=aiohttp.ClientTimeout(total=self._timeout)
            ) as response:
                if response.status != 200:
                    _LOGGER.warning("Ask refresh returned status %s", response.status)
        except asyncio.TimeoutError as err:
            raise TimeoutError("Ask refresh request timed out") from err
        except aiohttp.ClientError as err:
            raise ConnectionError(f"Connection error during ask refresh: {err}") from err

    async def fetch_data(self) -> SystemData:
        """Fetch current system data.
        
        Returns:
            SystemData object with all zone information
            
        Raises:
            ConnectionError: If request fails
            InvalidResponseError: If response is invalid
            TimeoutError: If request times out
        """
        session = self._get_session()
        
        # Build URL with optional timestamp
        url = f"{BASE_URL}/station/{self.system_id}/getres"
        if self._last_timestamp:
            url += f"?timestamp={self._last_timestamp}"

        try:
            async with session.get(
                url, timeout=aiohttp.ClientTimeout(total=self._timeout)
            ) as response:
                if response.status != 200:
                    raise ConnectionError(
                        f"Fetch data failed with status: {response.status}"
                    )

                data = await response.json()
                
                # Parse response
                if not isinstance(data, dict):
                    raise InvalidResponseError("Response is not a JSON object")
                
                api_response = APIResponse(
                    status=data.get("Status", ""),
                    timestamp=data.get("Timestamp", ""),
                    latest=data.get("Latest", ""),
                    rows=data.get("Rows", 0),
                    data=data.get("Data", []),
                )
                
                # Update last timestamp for incremental updates
                if api_response.timestamp:
                    self._last_timestamp = api_response.timestamp
                
                # Convert to SystemData
                system_data = SystemData.from_api_response(
                    self.system_id, api_response.data
                )
                
                return system_data

        except asyncio.TimeoutError as err:
            raise TimeoutError("Fetch data request timed out") from err
        except aiohttp.ClientError as err:
            raise ConnectionError(f"Connection error during fetch: {err}") from err
        except (KeyError, ValueError) as err:
            raise InvalidResponseError(f"Invalid response format: {err}") from err

    async def update(self) -> SystemData:
        """Refresh and fetch system data.
        
        Convenience method that calls ask_refresh() and then fetch_data().
        
        Returns:
            SystemData object with all zone information
        """
        await self.ask_refresh()
        return await self.fetch_data()

    async def set_zone_setpoint(
        self,
        zone_number: int,
        parameter: str,
        value: float,
    ) -> None:
        """Set a zone setpoint parameter.
        
        Args:
            zone_number: Zone number (1-based)
            parameter: Parameter name (e.g., "SET_CW", "SET_EW", "SET_CS", "SET_ES", "SET_RH")
            value: Temperature value in °C (will be multiplied by 10 for API)
            
        Raises:
            ConnectionError: If request fails
            TimeoutError: If request times out
        """
        key = f"Z{zone_number}_{parameter}"
        # API expects values in tenths (multiply by 10)
        api_value = int(value * 10)
        await self._push_parameter(key, str(api_value))

    async def set_zone_forcing(
        self,
        zone_number: int,
        mode: ForcingMode,
    ) -> None:
        """Set zone forcing mode.
        
        Args:
            zone_number: Zone number (1-based)
            mode: Forcing mode
            
        Raises:
            ConnectionError: If request fails
            TimeoutError: If request times out
        """
        key = f"Z{zone_number}_FORCING"
        await self._push_parameter(key, str(mode.value))

    async def _push_parameter(self, parameter: str, value: str) -> None:
        """Push a parameter update to the API.
        
        Args:
            parameter: Parameter name
            value: Parameter value
            
        Raises:
            ConnectionError: If request fails
            TimeoutError: If request times out
        """
        session = self._get_session()
        
        # Build URL with parameters
        params = {
            "statid": self.system_id,
            "userid": "guest",
            "pcount": "1",
            "p0": parameter,
            "nb0": value,
        }
        url = f"{BASE_URL}/station/{self.system_id}/putmprop?{urlencode(params)}"

        try:
            async with session.get(
                url, timeout=aiohttp.ClientTimeout(total=self._timeout)
            ) as response:
                if response.status != 200:
                    raise ConnectionError(
                        f"Push parameter failed with status: {response.status}"
                    )
                _LOGGER.debug("Set %s = %s", parameter, value)

        except asyncio.TimeoutError as err:
            raise TimeoutError("Push parameter request timed out") from err
        except aiohttp.ClientError as err:
            raise ConnectionError(
                f"Connection error during parameter push: {err}"
            ) from err
