"""Data models for Setecna API."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import IntEnum
from typing import Any


class Season(IntEnum):
    """Season enum."""

    WINTER = 0
    SUMMER = 1


class ForcingMode(IntEnum):
    """Forcing mode enum."""

    NONE = 0
    FORCED_OFF = 1
    FORCED_ECONOMY = 2
    FORCED_COMFORT = 3


@dataclass
class ZoneData:
    """Data for a single zone."""

    zone_number: int
    temperature: float | None = None  # Current temperature in °C
    humidity: float | None = None  # Current humidity in %
    output_state: bool = False  # Output active (heating/cooling)
    forcing_mode: ForcingMode = ForcingMode.NONE
    
    # Setpoints (°C)
    setpoint_economy_winter: float | None = None
    setpoint_comfort_winter: float | None = None
    setpoint_economy_summer: float | None = None
    setpoint_comfort_summer: float | None = None
    setpoint_humidity: float | None = None

    @classmethod
    def from_api_data(cls, zone_number: int, data: dict[str, str]) -> ZoneData:
        """Create ZoneData from API response."""
        prefix = f"Z{zone_number}_"
        
        def get_float(key: str) -> float | None:
            """Get float value divided by 10."""
            value = data.get(f"{prefix}{key}")
            if value is None or value == "":
                return None
            try:
                return float(value) / 10.0
            except (ValueError, TypeError):
                return None
        
        def get_bool(key: str) -> bool:
            """Get boolean value."""
            value = data.get(f"{prefix}{key}")
            return value == "1"
        
        def get_forcing() -> ForcingMode:
            """Get forcing mode."""
            value = data.get(f"{prefix}FORCING")
            if value is None or value == "":
                return ForcingMode.NONE
            try:
                return ForcingMode(int(value))
            except (ValueError, TypeError):
                return ForcingMode.NONE
        
        return cls(
            zone_number=zone_number,
            temperature=get_float("TEMP"),
            humidity=get_float("RH"),
            output_state=get_bool("OUTPUT"),
            forcing_mode=get_forcing(),
            setpoint_economy_winter=get_float("SET_EW"),
            setpoint_comfort_winter=get_float("SET_CW"),
            setpoint_economy_summer=get_float("SET_ES"),
            setpoint_comfort_summer=get_float("SET_CS"),
            setpoint_humidity=get_float("SET_RH"),
        )


@dataclass
class SystemData:
    """Data for the entire Setecna system."""

    system_id: str
    season: Season = Season.WINTER
    last_update: datetime | None = None
    zones: dict[int, ZoneData] | None = None

    @classmethod
    def from_api_response(cls, system_id: str, response_data: list[dict[str, Any]]) -> SystemData:
        """Create SystemData from API response."""
        # Convert list to dict for easier access
        data_dict: dict[str, str] = {}
        for item in response_data:
            if "Id" in item and "V" in item:
                # Handle both string and int values
                value = str(item["V"]) if item["V"] is not None else ""
                data_dict[item["Id"]] = value
        
        # Parse season
        season_value = data_dict.get("GLOBAL_SEASON", "0")
        try:
            season = Season(int(season_value))
        except (ValueError, TypeError):
            season = Season.WINTER
        
        # Parse last update
        last_update = None
        last_update_str = data_dict.get("LAST_UPDATE")
        if last_update_str:
            try:
                # Parse format: "2006-01-02 15:04:05.000000-07"
                last_update = datetime.fromisoformat(last_update_str.replace(" ", "T"))
            except (ValueError, TypeError):
                pass
        
        # Detect zones (look for Z*_TEMP parameters)
        zone_numbers = set()
        for key in data_dict:
            if key.startswith("Z") and "_" in key:
                try:
                    zone_num = int(key.split("_")[0][1:])
                    zone_numbers.add(zone_num)
                except (ValueError, IndexError):
                    pass
        
        # Create zone data
        zones = {}
        for zone_num in sorted(zone_numbers):
            zones[zone_num] = ZoneData.from_api_data(zone_num, data_dict)
        
        return cls(
            system_id=system_id,
            season=season,
            last_update=last_update,
            zones=zones if zones else None,
        )


@dataclass
class APIResponse:
    """Response from Setecna API."""

    status: str
    timestamp: str
    latest: str
    rows: int
    data: list[dict[str, Any]]
