import asyncio

from aiohttp import ClientSession

from hatch_rest_api import RestIot, get_rest_devices

from dotenv import load_dotenv
import os
from rich import print
import inspect
load_dotenv()

async def main() -> None:
    async with ClientSession() as session:
        api, mqtt_connection, devices, expiration = await get_rest_devices(
            email=os.getenv("HATCH_EMAIL"),
            password=os.getenv("HATCH_PASSWORD"),
            client_session=session,
        )
        try:
            for device in devices:
                print(device.device_name)
                print(device.thing_name) 

                
                print(repr(device))

                print(device.alarms)

                # # Called after every state update reported by the device.
                # device.register_callback(lambda: print("updated"))

                # if isinstance(device, RestIot):
                #     # Sends the command without blocking the event loop.
                #     await device.async_command(device.set_volume, 30)
        except Exception as e:
            print(f"Error: {e}")
        # finally:
        #     for device in devices:
        #         await device.async_unsubscribe()
        #     await asyncio.to_thread(lambda: mqtt_connection.disconnect().result())


asyncio.run(main())