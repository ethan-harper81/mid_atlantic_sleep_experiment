#!/usr/bin/env python3
"""
Interactive command-line interface for Hatch Restore 2 Alarm clock control.

Usage:
    python hatch_cli.py [command] [options]

Commands:
    wake-time SET <hour>:<minute>  Set wake time for tomorrow
    wake-time GET                  Get current wake time settings
    snooze SET <minutes>           Set snooze duration in minutes
    snooze GET                     Get current snooze settings
    volume SET <level>             Set volume level (0-10)
    volume GET                     Get current volume level
    mute SET <on|off>              Mute/unmute the alarm
    mute GET                       Get current mute status
    settings GET                   Get all alarm settings
    time GET                       Get current time from clock
    help                           Show this help message
"""

import asyncio
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional

# Add parent directory to path for hatch_rest_api import
sys.path.insert(0, str(Path(__file__).parent.parent))

from aiohttp import ClientSession
from hatch_rest_api import (
    Alarm,
    AlarmSettings,
    Volume,
    set_wake_time,
    set_snooze,
    set_volume,
    mute_alarm,
    get_time,
    get_settings,
)
import hatch_rest_api as hra

# Default API configuration
API_BASE_URL = "https://api.hatchclock.com/v1"
SESSION_TIMEOUT = 30


class HatchCLI:
    """Interactive command-line interface for Hatch Restore 2 Alarm control."""

    def __init__(self, api_url: Optional[str] = None):
        self.api_url = api_url or API_BASE_URL
        self.session: Optional[ClientSession] = None

    async def create_session(self) -> None:
        """Create aiohttp session."""
        self.session = ClientSession(
            timeout=ClientTimeout(total=SESSION_TIMEOUT)
        )

    async def close_session(self) -> None:
        """Close aiohttp session."""
        if self.session:
            await self.session.close()

    async def get_api_client(self) -> hra.AlarmClient:
        """Get authenticated API client."""
        if not self.session:
            await self.create_session()

        client = hra.AlarmClient(
            base_url=self.api_url,
            session=self.session,
        )
        return client

    def print_error(self, message: str) -> None:
        """Print error message to stderr."""
        print(f"\nError: {message}", file=sys.stderr)

    async def cmd_wake_time_set(self, hour: int, minute: int) -> None:
        """Set wake time for tomorrow."""
        try:
            client = await self.get_api_client()
            await set_wake_time(
                client=client,
                hour=hour,
                minute=minute,
            )
            print(f"✓ Wake time set to {hour:02d}:{minute:02d} for tomorrow")
        except Exception as e:
            self.print_error(f"Failed to set wake time: {e}")

    async def cmd_wake_time_get(self) -> None:
        """Get current wake time settings."""
        try:
            client = await self.get_api_client()
            wake_time = await get_wake_time(client=client)
            print(f"Current wake time: {wake_time.hour:02d}:{wake_time.minute:02d}")
        except Exception as e:
            self.print_error(f"Failed to get wake time: {e}")

    async def cmd_snooze_set(self, minutes: int) -> None:
        """Set snooze duration."""
        try:
            client = await self.get_api_client()
            await set_snooze(client=client, minutes=minutes)
            print(f"✓ Snooze set to {minutes} minutes")
        except Exception as e:
            self.print_error(f"Failed to set snooze: {e}")

    async def cmd_snooze_get(self) -> None:
        """Get current snooze settings."""
        try:
            client = await self.get_api_client()
            snooze = await get_snooze(client=client)
            print(f"Current snooze: {snooze.minutes} minutes")
        except Exception as e:
            self.print_error(f"Failed to get snooze: {e}")

    async def cmd_volume_set(self, level: int) -> None:
        """Set volume level (0-10)."""
        try:
            client = await self.get_api_client()
            await set_volume(client=client, level=level)
            print(f"✓ Volume set to {level}")
        except Exception as e:
            self.print_error(f"Failed to set volume: {e}")

    async def cmd_volume_get(self) -> None:
        """Get current volume level."""
        try:
            client = await self.get_api_client()
            volume = await get_volume(client=client)
            print(f"Current volume: {volume.level}")
        except Exception as e:
            self.print_error(f"Failed to get volume: {e}")

    async def cmd_mute_set(self, state: bool) -> None:
        """Mute or unmute the alarm."""
        try:
            client = await self.get_api_client()
            await mute_alarm(client=client, state=state)
            status = "muted" if state else "unmuted"
            print(f"✓ Alarm {status}")
        except Exception as e:
            self.print_error(f"Failed to mute/unmute: {e}")

    async def cmd_mute_get(self) -> None:
        """Get current mute status."""
        try:
            client = await self.get_api_client()
            mute_state = await get_mute_state(client=client)
            print(f"Alarm {'is' if mute_state else 'is not'} muted")
        except Exception as e:
            self.print_error(f"Failed to get mute status: {e}")

    async def cmd_time_get(self) -> None:
        """Get current time from clock."""
        try:
            client = await self.get_api_client()
            time = await get_time(client=client)
            print(f"Current time: {time}")
        except Exception as e:
            self.print_error(f"Failed to get time: {e}")

    async def cmd_settings_get(self) -> None:
        """Get all alarm settings."""
        try:
            client = await self.get_api_client()
            settings = await get_settings(client=client)
            
            print("\n=== Alarm Settings ===")
            print(f"Current time: {settings.time}")
            print(f"Wake time: {settings.wake_time.hour:02d}:{settings.wake_time.minute:02d}")
            print(f"Snooze: {settings.snooze.minutes} minutes")
            print(f"Volume: {settings.volume.level}")
            print(f"Mute: {'Yes' if settings.muted else 'No'}")
        except Exception as e:
            self.print_error(f"Failed to get settings: {e}")

    def print_help(self) -> None:
        """Print help message."""
        print(__doc__)

    async def run(self) -> None:
        """Run the interactive CLI."""
        try:
            await self.create_session()
        except Exception as e:
            self.print_error(f"Failed to create session: {e}")
            return

        print("Hatch Restore 2 Alarm Clock Controller")
        print(f"API URL: {self.api_url}")
        print()

        while True:
            try:
                prompt = "\r\n"
                user_input = input(prompt)
                if not user_input:
                    continue

                parts = user_input.split(None, 1)
                if not parts:
                    continue

                command = parts[0].lower()

                if command == "help":
                    self.print_help()
                elif command == "wake-time":
                    if len(parts) < 2:
                        print("Usage: wake-time SET <hour>:<minute> or wake-time GET")
                        continue
                    subcommand = parts[1].lower()
                    if subcommand == "set":
                        if len(parts) < 3:
                            print("Usage: wake-time SET <hour>:<minute>")
                            continue
                        time_str = parts[2]
                        try:
                            hour, minute = map(int, time_str.split(":"))
                            if not (0 <= hour <= 23 and 0 <= minute <= 59):
                                print("Invalid time. Hour must be 0-23, minute 0-59")
                                continue
                            await self.cmd_wake_time_set(hour, minute)
                        except ValueError:
                            print("Invalid time format. Use HH:MM")
                    elif subcommand == "get":
                        await self.cmd_wake_time_get()
                    else:
                        print(f"Unknown subcommand: {subcommand}")
                        print("Use 'wake-time GET' to get current settings")
                elif command == "snooze":
                    if len(parts) < 2:
                        print("Usage: snooze SET <minutes> or snooze GET")
                        continue
                    subcommand = parts[1].lower()
                    if subcommand == "set":
                        try:
                            minutes = int(parts[2])
                            if minutes < 0:
                                print("Minutes must be non-negative")
                                continue
                            await self.cmd_snooze_set(minutes)
                        except ValueError:
                            print("Invalid minutes. Must be an integer")
                    elif subcommand == "get":
                        await self.cmd_snooze_get()
                    else:
                        print(f"Unknown subcommand: {subcommand}")
                elif command == "volume":
                    if len(parts) < 2:
                        print("Usage: volume SET <level> or volume GET")
                        continue
                    subcommand = parts[1].lower()
                    if subcommand == "set":
                        try:
                            level = int(parts[2])
                            if not (0 <= level <= 10):
                                print("Volume must be between 0 and 10")
                                continue
                            await self.cmd_volume_set(level)
                        except ValueError:
                            print("Invalid volume level. Must be an integer 0-10")
                    elif subcommand == "get":
                        await self.cmd_volume_get()
                    else:
                        print(f"Unknown subcommand: {subcommand}")
                elif command == "mute":
                    if len(parts) < 2:
                        print("Usage: mute SET <on|off> or mute GET")
                        continue
                    subcommand = parts[1].lower()
                    if subcommand == "set":
                        if len(parts) < 3:
                            print("Usage: mute SET <on|off>")
                            continue
                        state = parts[2].lower() in ("on", "yes", "true")
                        await self.cmd_mute_set(state)
                    elif subcommand == "get":
                        await self.cmd_mute_get()
                    else:
                        print(f"Unknown subcommand: {subcommand}")
                elif command == "time":
                    if len(parts) < 2:
                        print("Usage: time GET")
                        continue
                    subcommand = parts[1].lower()
                    if subcommand == "get":
                        await self.cmd_time_get()
                    else:
                        print(f"Unknown subcommand: {subcommand}")
                elif command == "settings":
                    if len(parts) < 2:
                        print("Usage: settings GET")
                        continue
                    subcommand = parts[1].lower()
                    if subcommand == "get":
                        await self.cmd_settings_get()
                    else:
                        print(f"Unknown subcommand: {subcommand}")
                else:
                    print(f"Unknown command: {command}")
                    print("Type 'help' for available commands")
            except EOFError:
                break
            except KeyboardInterrupt:
                print("\n\nGoodbye!")
                break


async def main() -> None:
    """Run the CLI."""
    cli = HatchCLI()
    await cli.run()


if __name__ == "__main__":
    asyncio.run(main())
