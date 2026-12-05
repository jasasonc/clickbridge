"""Bridge behaviour that does not need BLE hardware: telemetry frames and the --no-reset loop."""
import asyncio
import threading
import time

from clickbridge import bridge as bridge_mod
from clickbridge.bridge import Bridge, Options
from clickbridge.protocol import (
    CH_ASYNC,
    CH_SYNC_RX,
    CH_SYNC_TX,
    SVC_RIDE,
)

# Captured from the live log: a periodic frame the device sends on its own.
TELEMETRY_FRAME = bytes.fromhex("ff0500fa05180a0c383835343642463333383137205a2864309c1638bf16")


class Char:
    def __init__(self, uuid):
        self.uuid = uuid


class Service:
    characteristics = [Char(CH_ASYNC), Char(CH_SYNC_RX), Char(CH_SYNC_TX)]


class Services:
    def get_service(self, uuid):
        return Service() if uuid == SVC_RIDE else None


class Dev:
    address = "C8:54:6B:F3:38:17"


class CountingEvent(asyncio.Event):
    """asyncio.Event that counts set()/clear() calls, so a fast set-clear pair is observable."""

    def __init__(self):
        super().__init__()
        self.n_set = 0
        self.n_clear = 0

    def set(self):
        self.n_set += 1
        super().set()

    def clear(self):
        self.n_clear += 1
        super().clear()


def make_fake_clients():
    """(FakeClient class, instances list, written payloads list) for a fake BLE link."""
    clients, writes = [], []

    class FakeClient:
        services = Services()

        def __init__(self, _dev, disconnected_callback=None, timeout=None):
            self.kill = disconnected_callback
            clients.append(self)

        async def connect(self):
            pass

        async def disconnect(self):
            pass

        async def start_notify(self, _ch, _cb):
            pass

        async def write_gatt_char(self, _ch, data, response=False):
            writes.append(bytes(data))

    return FakeClient, clients, writes


def test_telemetry_frame_does_not_set_stopped():
    unit = Bridge(Options(), {}, None).units["left"]
    unit.on_data("async", TELEMETRY_FRAME)
    assert not unit.stopped.is_set()


def test_no_reset_clears_stopped_instead_of_spinning(monkeypatch):
    """Regression: with --no-reset the session loop must clear the stopped event.

    The buggy loop spins without ever awaiting, so the session runs in its own
    thread and the watchdog runs in the main thread.
    """
    FakeClient, clients, writes = make_fake_clients()
    monkeypatch.setattr(bridge_mod, "BleakClient", FakeClient)
    unit = Bridge(Options(reset=False, ff04=False), {}, None).units["left"]
    unit.dev = Dev()
    unit.stopped = CountingEvent()
    state = {}

    def run_session():
        loop = asyncio.new_event_loop()
        state["loop"] = loop
        try:
            loop.run_until_complete(unit.session())
            state["outcome"] = "ok"
        except BaseException as exc:  # noqa: BLE001 - report to the main thread
            state["error"] = exc
        finally:
            state["done"] = True
            loop.close()

    def wait_for(predicate, seconds, what):
        deadline = time.monotonic() + seconds
        while not predicate() and time.monotonic() < deadline:
            time.sleep(0.01)
        assert predicate(), f"timed out waiting for {what}"

    thread = threading.Thread(target=run_session, daemon=True)
    thread.start()
    wait_for(lambda: clients and writes, 5, "the RideOn handshake")
    clears_before = unit.stopped.n_clear  # session() cleared once when it connected
    state["loop"].call_soon_threadsafe(unit.stopped.set)
    wait_for(lambda: unit.stopped.n_set > 0, 2, "the session loop to see the stopped event")
    wait_for(lambda: unit.stopped.n_clear > clears_before, 2, "the session loop to clear it")
    state["loop"].call_soon_threadsafe(clients[0].kill, None)
    wait_for(lambda: state.get("done"), 5, "the session to finish")
    assert state.get("outcome") == "ok", state.get("error")
