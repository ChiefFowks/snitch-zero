"""Background Bluetooth scanning (BLE + Classic) using bleak on BlueZ.

Runs its own asyncio loop in a thread and pushes Advert objects into a queue.
Duty cycle: 'continuous' or 'eco' (10 s on / 20 s off). Hunt mode forces continuous.
"""

from __future__ import annotations

import asyncio
import queue
import threading
import time

from .models import Advert


class BleScanner:
    ECO_ON, ECO_OFF = 10.0, 20.0

    def __init__(self, out: "queue.Queue[Advert]"):
        self.out = out
        self.mode = "continuous"
        self.error: str | None = None
        self.running = False
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        self._thread = threading.Thread(target=self._run, daemon=True, name="ble")
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    def set_mode(self, mode: str) -> None:
        self.mode = mode

    def _run(self) -> None:
        try:
            asyncio.run(self._main())
        except Exception as e:  # noqa: BLE001  (show any failure on screen)
            self.error = f"{type(e).__name__}: {e}"[:80]
            self.running = False

    def _callback(self, device, adv) -> None:
        props = {}
        details = getattr(device, "details", None)
        if isinstance(details, dict):
            props = details.get("props", {}) or {}
        cod = props.get("Class")
        transport = "classic" if cod is not None and not adv.manufacturer_data and not adv.service_uuids else "le"
        self.out.put(Advert(
            address=device.address,
            rssi=adv.rssi if adv.rssi is not None else -100,
            name=adv.local_name or device.name,
            manufacturer_data=dict(adv.manufacturer_data),
            service_uuids=list(adv.service_uuids),
            service_data=dict(adv.service_data),
            device_class=int(cod) if cod is not None else None,
            tx_power=adv.tx_power,
            transport=transport,
            ts=time.time(),
        ))

    async def _main(self) -> None:
        try:
            from bleak import BleakScanner  # type: ignore
        except ImportError:
            self.error = "bleak not installed (pip install bleak)"
            return
        kwargs = {}
        try:
            from bleak.backends.bluezdbus.scanner import BlueZScannerArgs  # type: ignore
            # Transport "auto" = LE + BR/EDR, so classic HC-05 skimmer modules show up.
            kwargs["bluez"] = BlueZScannerArgs(filters={"Transport": "auto", "DuplicateData": True})
        except ImportError:
            pass
        scanner = BleakScanner(detection_callback=self._callback, **kwargs)
        self.running = True
        while not self._stop.is_set():
            await scanner.start()
            on = self.ECO_ON if self.mode == "eco" else 30.0
            await self._sleep(on)
            if self.mode == "eco":
                await scanner.stop()
                await self._sleep(self.ECO_OFF, wake_on_continuous=True)
            else:
                await scanner.stop()  # brief restart keeps BlueZ reporting RSSI updates
        self.running = False

    async def _sleep(self, seconds: float, wake_on_continuous: bool = False) -> None:
        end = time.monotonic() + seconds
        while time.monotonic() < end and not self._stop.is_set():
            if wake_on_continuous and self.mode == "continuous":
                return
            await asyncio.sleep(0.25)
