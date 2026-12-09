"""Scheduled runner có shutdown hợp tác: chờ worker xong trước khi đóng app."""

from __future__ import annotations

import logging
import time
from functools import partial

import anyio

from sandbox_kit_clone.manager.manager import Manager

log = logging.getLogger(__name__)


async def maintenance_loop(manager: Manager, stop: anyio.Event) -> None:
    next_orphans = 0.0
    while not stop.is_set():
        try:
            sweep = time.monotonic() >= next_orphans
            await anyio.to_thread.run_sync(partial(manager.maintenance, sweep_orphans=sweep))
            if sweep:
                next_orphans = time.monotonic() + manager.settings.orphan_interval_seconds
        except Exception:
            log.exception("Maintenance thất bại; giữ tài nguyên và thử lại ở chu kỳ sau")
        with anyio.move_on_after(manager.settings.maintenance_interval_seconds):
            await stop.wait()
