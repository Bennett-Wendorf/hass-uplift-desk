"""Tests for the desk cover entity.

Covers the entity's identity and supported features, the position mapping
(height mm <-> 0-100% across the desk's effective height limits, including
the fallback range and a limits change), the open/close/stop/set-position
command paths (each reusing the coordinator's move-to-height mechanism), the
opening/closing state derived from the commanded setpoint direction, the
unknown state while the height is unknown, and availability on disconnect.

State assertions (state/attributes) go through a full config-entry setup and
``hass.states``, because ``CoordinatorEntity`` only registers
``_handle_coordinator_update`` in ``async_added_to_hass``. The coordinator's
own move/setpoint behavior is tested in test_setpoint.py.

The desk reports in 1 mm (cm mode) quanta; every test reports the display
unit (``0x0E``) before any height packet, like the other entity tests.
"""

from __future__ import annotations

import pytest
from homeassistant.components.cover import CoverEntityFeature
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import (
    STATE_CLOSED,
    STATE_CLOSING,
    STATE_OPEN,
    STATE_OPENING,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component

from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.uplift_desk.coordinator import (
    UpliftDeskBluetoothCoordinator,
)

from .conftest import (
    DESK_ADDRESS,
    DESK_CONFIG,
    DESK_DOMAIN,
    FakeBleHub,
    FakeBleakClient,
    wait_until,
)
from .test_number import (
    make_command_packet,
    make_height_packet,
    make_limits_config_packet,
    make_units_packet,
)

# The 0x2B Stop command frame, as written to the input characteristic.
STOP_PACKET = bytes((0xF1, 0xF1, 0x2B, 0, 0x2B, 0x7E))


# --- Helpers -----------------------------------------------------------------


async def _setup_entry(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    fake_ble: FakeBleHub,
    monkeypatch: pytest.MonkeyPatch,
) -> tuple[UpliftDeskBluetoothCoordinator, FakeBleakClient]:
    """Run a full config-entry setup against the fake desk.

    Returns the entry's coordinator and the connected fake client.
    """
    # The manifest's bluetooth dependency would open a real BlueZ mgmt socket
    # during component setup; stub the bluetooth component (no-op success),
    # same as test_number.py.
    async def _stub_bluetooth_setup(hass, config):
        return True

    monkeypatch.setattr(
        "homeassistant.components.bluetooth.async_setup", _stub_bluetooth_setup
    )
    await async_setup_component(hass, "homeassistant", {})

    client = fake_ble.valid_client()
    fake_ble.queue_client(client)
    await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.LOADED
    return entry.runtime_data, client


def _cover_entity_id(hass: HomeAssistant) -> str:
    """Resolve the desk cover's entity id via the entity registry."""
    registry = er.async_get(hass)
    entity_id = registry.async_get_entity_id(
        "cover", DESK_DOMAIN, f"{DESK_ADDRESS}_desk_cover"
    )
    assert entity_id is not None, "desk cover entity not in registry"
    return entity_id


def _input_writes(client: FakeBleakClient) -> list[bytes]:
    """The command frames written to the desk's input characteristic."""
    return [
        data
        for char_uuid, data, _ in client.writes
        if char_uuid == DESK_CONFIG.input_char_uuid
    ]


def _move_frame(height_mm: int) -> bytes:
    """The 0x1B move-to-height command frame for the given height (mm)."""
    return make_command_packet(0x1B, height_mm.to_bytes(2, "big"))


async def _desk_at(
    client: FakeBleakClient, coordinator: UpliftDeskBluetoothCoordinator, height_mm: int
) -> None:
    """Report the display unit and a known height, like a desk at rest."""
    await client.simulate_notification(make_units_packet(0x00))
    await client.simulate_notification(make_height_packet(height_mm))
    await wait_until(lambda: coordinator.height_mm == float(height_mm))


async def _wait_for_position(
    hass: HomeAssistant, entity_id: str, position: int | None
) -> None:
    """Wait until the cover's reported position is the given value (or None)."""
    await wait_until(
        lambda: (state := hass.states.get(entity_id)) is not None
        and state.attributes.get("current_position") == position
    )


# --- Tests --------------------------------------------------------------------


async def test_cover_entity_created(
    hass, config_entry, fake_ble, monkeypatch
):
    """The cover entity is created with the expected identity, features, and initial state."""
    await _setup_entry(hass, config_entry, fake_ble, monkeypatch)
    entity_id = _cover_entity_id(hass)

    entity_entry = er.async_get(hass).async_get(entity_id)
    assert entity_entry is not None
    assert entity_entry.unique_id == f"{DESK_ADDRESS}_desk_cover"

    state = hass.states.get(entity_id)
    assert state is not None
    # The explicit feature set keeps SET_POSITION available even while the
    # height is unknown.
    assert state.attributes["supported_features"] == (
        CoverEntityFeature.OPEN
        | CoverEntityFeature.CLOSE
        | CoverEntityFeature.STOP
        | CoverEntityFeature.SET_POSITION
    )
    # No height has been reported yet: the position and state are unknown.
    assert state.state == STATE_UNKNOWN
    assert state.attributes.get("current_position") is None


async def test_position_maps_across_effective_limits(
    hass, config_entry, fake_ble, monkeypatch
):
    """The position maps the height across the effective height limits.

    With no limit reports, the fallback 500-1300 mm range applies: 0% is the
    bottom limit, 100% the top. Heights outside the limits clamp to the ends.
    """
    coordinator, client = await _setup_entry(hass, config_entry, fake_ble, monkeypatch)
    entity_id = _cover_entity_id(hass)
    await client.simulate_notification(make_units_packet(0x00))

    for height_mm, expected in [
        (500, 0),     # bottom limit -> closed
        (540, 5),     # 40 mm above the bottom
        (900, 50),    # mid height
        (1100, 75),
        (1300, 100),  # top limit -> open
        (480, 0),     # below the limits clamps to 0
        (1350, 100),  # above the limits clamps to 100
    ]:
        await client.simulate_notification(make_height_packet(height_mm))
        await wait_until(lambda: coordinator.height_mm == float(height_mm))
        await _wait_for_position(hass, entity_id, expected)

    # A reported limits change re-maps the position automatically.
    await client.simulate_notification(make_limits_config_packet(1200, 600))
    await wait_until(
        lambda: coordinator.height_limit_min_mm == 600
        and coordinator.height_limit_max_mm == 1200
    )
    await client.simulate_notification(make_height_packet(900))
    await wait_until(lambda: coordinator.height_mm == 900.0)
    await _wait_for_position(hass, entity_id, 50)


async def test_closed_and_open_states_from_height(
    hass, config_entry, fake_ble, monkeypatch
):
    """At or below the bottom limit the cover is closed; above it, open."""
    coordinator, client = await _setup_entry(hass, config_entry, fake_ble, monkeypatch)
    entity_id = _cover_entity_id(hass)

    await _desk_at(client, coordinator, 500)
    assert hass.states.get(entity_id).state == STATE_CLOSED

    await _desk_at(client, coordinator, 700)
    assert hass.states.get(entity_id).state == STATE_OPEN

    await _desk_at(client, coordinator, 1300)
    assert hass.states.get(entity_id).state == STATE_OPEN


async def test_open_cover_moves_to_top_limit(
    hass, config_entry, fake_ble, monkeypatch
):
    """open_cover commands a move to the top limit and shows opening until arrival."""
    coordinator, client = await _setup_entry(hass, config_entry, fake_ble, monkeypatch)
    entity_id = _cover_entity_id(hass)
    await _desk_at(client, coordinator, 700)

    await hass.services.async_call(
        "cover", "open_cover", {"entity_id": entity_id}, blocking=True
    )
    # A move command to the top (fallback) limit was sent...
    assert _input_writes(client).count(_move_frame(1300)) == 1
    assert coordinator.height_setpoint_mm == 1300
    # ...and the cover shows opening while the desk rises toward it.
    await wait_until(lambda: hass.states.get(entity_id).state == STATE_OPENING)

    # The desk arrives near the top (within the 4 mm tolerance): the setpoint
    # clears and the cover is open at the top of its range.
    await client.simulate_notification(make_height_packet(1298))
    await wait_until(lambda: coordinator.height_mm == 1298.0)
    await wait_until(lambda: hass.states.get(entity_id).state == STATE_OPEN)
    assert coordinator.height_setpoint_mm is None
    await _wait_for_position(hass, entity_id, 100)


async def test_close_cover_moves_to_bottom_limit(
    hass, config_entry, fake_ble, monkeypatch
):
    """close_cover commands a move to the bottom limit and shows closing until arrival."""
    coordinator, client = await _setup_entry(hass, config_entry, fake_ble, monkeypatch)
    entity_id = _cover_entity_id(hass)
    await _desk_at(client, coordinator, 700)

    await hass.services.async_call(
        "cover", "close_cover", {"entity_id": entity_id}, blocking=True
    )
    # A move command to the bottom (fallback) limit was sent...
    assert _input_writes(client).count(_move_frame(500)) == 1
    assert coordinator.height_setpoint_mm == 500
    # ...and the cover shows closing while the desk lowers toward it.
    await wait_until(lambda: hass.states.get(entity_id).state == STATE_CLOSING)

    # The desk arrives near the bottom: the setpoint clears and it is closed.
    await client.simulate_notification(make_height_packet(502))
    await wait_until(lambda: coordinator.height_mm == 502.0)
    await wait_until(lambda: hass.states.get(entity_id).state == STATE_CLOSED)
    assert coordinator.height_setpoint_mm is None
    await _wait_for_position(hass, entity_id, 0)


async def test_set_cover_position_moves_to_mapped_height(
    hass, config_entry, fake_ble, monkeypatch
):
    """set_cover_position moves to the height for the percentage of the range."""
    coordinator, client = await _setup_entry(hass, config_entry, fake_ble, monkeypatch)
    entity_id = _cover_entity_id(hass)
    await _desk_at(client, coordinator, 700)

    # 50% of the fallback 500-1300 mm range is 900 mm: above the current
    # height, so the cover opens while the desk rises.
    await hass.services.async_call(
        "cover",
        "set_cover_position",
        {"entity_id": entity_id, "position": 50},
        blocking=True,
    )
    assert _input_writes(client).count(_move_frame(900)) == 1
    assert coordinator.height_setpoint_mm == 900
    await wait_until(lambda: hass.states.get(entity_id).state == STATE_OPENING)

    await client.simulate_notification(make_height_packet(900))
    await wait_until(lambda: coordinator.height_mm == 900.0)
    await wait_until(lambda: hass.states.get(entity_id).state == STATE_OPEN)
    assert coordinator.height_setpoint_mm is None
    await _wait_for_position(hass, entity_id, 50)

    # 25% is 700 mm: below the current height, so the cover closes.
    await hass.services.async_call(
        "cover",
        "set_cover_position",
        {"entity_id": entity_id, "position": 25},
        blocking=True,
    )
    assert _input_writes(client).count(_move_frame(700)) == 1
    assert coordinator.height_setpoint_mm == 700
    await wait_until(lambda: hass.states.get(entity_id).state == STATE_CLOSING)

    await client.simulate_notification(make_height_packet(702))
    await wait_until(lambda: coordinator.height_mm == 702.0)
    await wait_until(lambda: hass.states.get(entity_id).state == STATE_OPEN)
    assert coordinator.height_setpoint_mm is None
    await _wait_for_position(hass, entity_id, 25)


async def test_stop_cover_cancels_the_move(
    hass, config_entry, fake_ble, monkeypatch
):
    """stop_cover sends Stop, clears the setpoint, and leaves the rest state."""
    coordinator, client = await _setup_entry(hass, config_entry, fake_ble, monkeypatch)
    entity_id = _cover_entity_id(hass)
    await _desk_at(client, coordinator, 700)

    # Start a move toward the top.
    await hass.services.async_call(
        "cover", "open_cover", {"entity_id": entity_id}, blocking=True
    )
    assert coordinator.height_setpoint_mm == 1300
    await wait_until(lambda: hass.states.get(entity_id).state == STATE_OPENING)

    await hass.services.async_call(
        "cover", "stop_cover", {"entity_id": entity_id}, blocking=True
    )
    # The Stop frame was sent and the setpoint cleared...
    assert (DESK_CONFIG.input_char_uuid, STOP_PACKET, False) in client.writes
    assert coordinator.height_setpoint_mm is None
    # ...so the cover rests at the last reported height (not opening/closing).
    assert hass.states.get(entity_id).state == STATE_OPEN
    await _wait_for_position(hass, entity_id, 25)


async def test_opening_closing_follow_the_setpoint_direction(
    hass, config_entry, fake_ble, monkeypatch
):
    """Opening/closing come from the commanded setpoint vs. the current height.

    Above the current height -> opening; below -> closing; equal -> neither
    (the setpoint clears immediately, and the cover rests open).
    """
    coordinator, client = await _setup_entry(hass, config_entry, fake_ble, monkeypatch)
    entity_id = _cover_entity_id(hass)
    await _desk_at(client, coordinator, 700)

    await coordinator.async_move_to_height(900)
    await wait_until(lambda: hass.states.get(entity_id).state == STATE_OPENING)

    await coordinator.async_move_to_height(500)
    await wait_until(lambda: hass.states.get(entity_id).state == STATE_CLOSING)

    await coordinator.async_move_to_height(700)
    await wait_until(lambda: coordinator.height_setpoint_mm is None)
    assert hass.states.get(entity_id).state == STATE_OPEN


async def test_cover_unavailable_when_disconnected(
    hass, config_entry, fake_ble, monkeypatch
):
    """The cover goes unavailable on a link drop and recovers on reconnect."""
    coordinator, client = await _setup_entry(hass, config_entry, fake_ble, monkeypatch)
    entity_id = _cover_entity_id(hass)
    await _desk_at(client, coordinator, 700)
    assert hass.states.get(entity_id).state == STATE_OPEN

    # Simulate an unexpected link drop; a fresh client is queued so the
    # proactive reconnect loop can restore the connection.
    client.simulate_disconnect()
    fake_ble.queue_client(fake_ble.valid_client())

    await wait_until(
        lambda: coordinator.is_connected is False
        and hass.states.get(entity_id).state == STATE_UNAVAILABLE
    )
    assert coordinator.is_connected is False

    await wait_until(
        lambda: coordinator.is_connected is True
        and hass.states.get(entity_id).state == STATE_UNKNOWN
    )
    # No height survives the reconnect: the cover is available but unknown.
    assert coordinator.height_mm is None