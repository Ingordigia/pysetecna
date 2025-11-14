# pysetecna

Python library for Setecna Reg System API - An async client for controlling Setecna thermostats and HVAC systems.

## Features

- Async/await support using aiohttp
- Full type hints
- Automatic CSRF token handling
- Session management
- Zone-based climate control
- Temperature and humidity monitoring
- Setpoint management (comfort/economy modes for summer/winter)
- Forcing modes support

## Installation

```bash
pip install pysetecna
```

## Quick Start

```python
import asyncio
from pysetecna import SetecnaClient, Season

async def main():
    # Create client
    async with SetecnaClient(
        username="your@email.com",
        password="your_password",
        system_id="your_system_id"
    ) as client:
        # Fetch system data
        data = await client.update()
        
        # Print system info
        print(f"Season: {data.season.name}")
        print(f"Last update: {data.last_update}")
        
        # Print zone data
        if data.zones:
            for zone_num, zone in data.zones.items():
                print(f"\nZone {zone_num}:")
                print(f"  Temperature: {zone.temperature}°C")
                print(f"  Humidity: {zone.humidity}%")
                print(f"  Output: {'ON' if zone.output_state else 'OFF'}")
                print(f"  Forcing mode: {zone.forcing_mode.name}")
        
        # Set a setpoint
        await client.set_zone_setpoint(
            zone_number=1,
            parameter="SET_CW",  # Comfort winter setpoint
            value=21.5  # °C
        )

asyncio.run(main())
```

## API Reference

### SetecnaClient

Main client class for interacting with the Setecna API.

#### Methods

- `async connect()` - Initialize connection and authenticate
- `async close()` - Close the session
- `async login()` - Authenticate with username/password
- `async ask_refresh()` - Request system to refresh data
- `async fetch_data() -> SystemData` - Fetch current system data
- `async update() -> SystemData` - Refresh and fetch data (convenience method)
- `async set_zone_setpoint(zone_number, parameter, value)` - Set zone setpoint
- `async set_zone_forcing(zone_number, mode)` - Set zone forcing mode

#### Context Manager

The client supports async context manager protocol:

```python
async with SetecnaClient(...) as client:
    data = await client.update()
```

### Models

#### SystemData

Contains data for the entire system:
- `system_id: str` - System identifier
- `season: Season` - Current season (WINTER/SUMMER)
- `last_update: datetime | None` - Last data update
- `zones: dict[int, ZoneData] | None` - Dictionary of zone data

#### ZoneData

Contains data for a single zone:
- `zone_number: int` - Zone number (1-based)
- `temperature: float | None` - Current temperature (°C)
- `humidity: float | None` - Current humidity (%)
- `output_state: bool` - Output active (heating/cooling)
- `forcing_mode: ForcingMode` - Current forcing mode
- `setpoint_economy_winter: float | None` - Economy setpoint for winter (°C)
- `setpoint_comfort_winter: float | None` - Comfort setpoint for winter (°C)
- `setpoint_economy_summer: float | None` - Economy setpoint for summer (°C)
- `setpoint_comfort_summer: float | None` - Comfort setpoint for summer (°C)
- `setpoint_humidity: float | None` - Target humidity (%)

#### Enums

- `Season.WINTER` / `Season.SUMMER` - Season modes
- `ForcingMode.NONE` / `FORCED_OFF` / `FORCED_ECONOMY` / `FORCED_COMFORT` - Forcing modes

### Exceptions

- `SetecnaError` - Base exception
- `AuthenticationError` - Authentication failed
- `ConnectionError` - Connection issues
- `InvalidResponseError` - Invalid API response
- `TimeoutError` - Request timeout

## Setpoint Parameters

Common setpoint parameters:
- `SET_CW` - Comfort Winter
- `SET_EW` - Economy Winter
- `SET_CS` - Comfort Summer
- `SET_ES` - Economy Summer
- `SET_RH` - Relative Humidity

## Development

```bash
# Clone repository
git clone https://github.com/ingordigia/pysetecna.git
cd pysetecna

# Install dependencies
pip install -e ".[dev]"

# Run tests
pytest
```

## License

Apache License 2.0

## Disclaimer

This library is developed by reverse engineering the Setecna web interface and is not officially supported by Setecna. Use at your own risk.

## Credits

Based on the work done for the [homeassistant-addon-setecna](https://github.com/Ingordigia/homeassistant-addon-setecna) project.
