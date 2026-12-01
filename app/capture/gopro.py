"""Connect to a GoPro over USB and read its Open GoPro camera state."""

import argparse
import http.client
import json
import os
import re


class GoProConnectionError(Exception):
    """The camera could not be reached or returned an unexpected response."""


class GoPro:
    def __init__(self, serial_suffix: str):
        if not re.fullmatch(r"[0-9]{3}", serial_suffix):
            raise ValueError("Enter the last three digits of the GoPro serial number.")
        first, second, third = serial_suffix
        self.host = f"172.2{first}.1{second}{third}.51"
        self.port = 8080

    def _get(self, path: str) -> dict:
        connection = http.client.HTTPConnection(self.host, self.port, timeout=5)
        try:
            connection.request("GET", path)
            response = connection.getresponse()
            if response.status != 200:
                raise GoProConnectionError(f"{path} returned HTTP {response.status}.")
            payload = json.loads(response.read())
        except (OSError, http.client.HTTPException, ValueError) as exc:
            raise GoProConnectionError(f"{path}: {exc}") from exc
        finally:
            connection.close()

        if not isinstance(payload, dict):
            raise GoProConnectionError(f"{path} returned an unexpected response.")
        return payload

    def connect(self) -> dict:
        """Enable wired control and return the camera's current state."""
        self._get("/gopro/camera/control/wired_usb?p=1")
        return self.get_state()

    def get_state(self) -> dict:
        """Read the camera's settings and status."""
        state = self._get("/gopro/camera/state")
        if not isinstance(state.get("status"), dict) or not isinstance(
            state.get("settings"), dict
        ):
            raise GoProConnectionError("The camera returned an invalid state response.")
        return state


def main():
    parser = argparse.ArgumentParser(description="Check a GoPro USB connection.")
    parser.add_argument(
        "--serial-suffix",
        default=os.getenv("GOPRO_SERIAL_SUFFIX", ""),
        help="Last three digits of the camera serial number (or set GOPRO_SERIAL_SUFFIX)",
    )
    args = parser.parse_args()
    try:
        camera = GoPro(args.serial_suffix)
    except ValueError as exc:
        parser.error(str(exc))

    try:
        state = camera.connect()
    except GoProConnectionError as exc:
        parser.exit(
            1,
            f"Could not connect to GoPro at {camera.host}:{camera.port}. {exc}\n"
            "Check that the camera is on, the USB cable supports data, and the serial suffix is correct.\n",
        )
    print(f"Connected to GoPro at {camera.host}:{camera.port}")
    print(json.dumps(state, indent=2))


if __name__ == "__main__":
    main()
