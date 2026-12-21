"""Platform for cover integration."""
from __future__ import annotations
import logging
from typing import Any

from homeassistant.components.cover import (
    ATTR_POSITION,
    CoverEntity,
    CoverEntityFeature,
)
from homeassistant.core import (
    HomeAssistant,
)
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import Uplift_Desk_DeskConfigEntry
from .coordinator import UpliftDeskBluetoothCoordinator
from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

# All cover commands go to the desk's single BLE connection, so serialize them.
PARALLEL_UPDATES = 1

async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: Uplift_Desk_DeskConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Add the desk cover for each desk in the config_entry"""
    _LOGGER.debug("Setting up entry for desk %s", config_entry.runtime_data.desk_info)

    async_add_entities([UpliftDeskCover(config_entry.runtime_data)])

class UpliftDeskCover(
    CoordinatorEntity[UpliftDeskBluetoothCoordinator], 
    CoverEntity):
    """Representation of the desk as a cover.

    Open moves the desk to its top height limit, close to its bottom limit,
    stop cancels the move, and set-position moves to the height matching the
    requested percentage. The position (0-100%) maps across the desk's
    effective height limits, so 0% is the bottom limit (closed) and 100% is
    the top limit (open). Opening/closing reflect commanded moves (the
    height setpoint); moves made from the desk's keypad update the position
    but not the opening/closing state.
    """

    _attr_should_poll = False
    _attr_supported_features = (
        CoverEntityFeature.OPEN
        | CoverEntityFeature.CLOSE
        | CoverEntityFeature.STOP
        | CoverEntityFeature.SET_POSITION
    )
    # The desk is the device's main feature, so the cover takes the device name.
    _attr_name = None
    _attr_has_entity_name = True
    _attr_translation_key = "desk_cover"

    def __init__(self, coordinator: UpliftDeskBluetoothCoordinator) -> None:
        """Initialize the cover."""
        _LOGGER.debug("Initializing desk cover for desk %s", coordinator.desk_info)
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.desk_address}_desk_cover"

    @property
    def device_info(self):
        """Return information to link this entity with the correct device."""
        return {"identifiers": {(DOMAIN, self.coordinator.desk_address)}, "name": self.coordinator.desk_name}

    @property
    def available(self) -> bool:
        """Return True if the desk is available"""
        return self.coordinator.is_connected

    @property
    def current_cover_position(self) -> int | None:
        """The desk's height mapped to 0-100% across the effective height limits.

        0 is the bottom limit (closed), 100 is the top limit (open); None
        while the desk's height is unknown.
        """
        height_mm = self.coordinator.height_mm
        if height_mm is None:
            return None
        min_mm, max_mm = self.coordinator.effective_height_limits_mm
        span_mm = max_mm - min_mm
        position = round((height_mm - min_mm) / span_mm * 100)
        # The desk can report within a quantum or two outside its limits;
        # clamp so the position stays on the 0-100 scale.
        return max(0, min(100, position))

    @property
    def is_closed(self) -> bool | None:
        """True at or below the bottom limit; None while the height is unknown.

        The rounded position already gives the arrival leniency the desk
        needs (it reports in 1 mm / 2.54 mm quanta and may stop ~1-2 mm
        short of the limit).
        """
        position = self.current_cover_position
        if position is None:
            return None
        return position <= 0

    @property
    def is_opening(self) -> bool:
        """True while a commanded move targets a height above the current one."""
        setpoint_mm = self.coordinator.height_setpoint_mm
        height_mm = self.coordinator.height_mm
        return (
            setpoint_mm is not None
            and height_mm is not None
            and setpoint_mm > height_mm
        )

    @property
    def is_closing(self) -> bool:
        """True while a commanded move targets a height below the current one."""
        setpoint_mm = self.coordinator.height_setpoint_mm
        height_mm = self.coordinator.height_mm
        return (
            setpoint_mm is not None
            and height_mm is not None
            and setpoint_mm < height_mm
        )

    async def async_open_cover(self, **kwargs: Any) -> None:
        """Move the desk to its top height limit."""
        _, max_mm = self.coordinator.effective_height_limits_mm
        await self.coordinator.async_move_to_height(max_mm)

    async def async_close_cover(self, **kwargs: Any) -> None:
        """Move the desk to its bottom height limit."""
        min_mm, _ = self.coordinator.effective_height_limits_mm
        await self.coordinator.async_move_to_height(min_mm)

    async def async_stop_cover(self, **kwargs: Any) -> None:
        """Stop the desk and cancel any pending move."""
        await self.coordinator.async_stop_movement()

    async def async_set_cover_position(self, **kwargs: Any) -> None:
        """Move the desk to the height for the requested position (0-100%)."""
        position = kwargs[ATTR_POSITION]
        min_mm, max_mm = self.coordinator.effective_height_limits_mm
        span_mm = max_mm - min_mm
        target_mm = min_mm + (position / 100) * span_mm
        # HA clamps the incoming position to 0-100, so the clamp is defensive
        # only: the target is always within the desk's limits.
        target_mm = max(min_mm, min(max_mm, target_mm))
        await self.coordinator.async_move_to_height(int(round(target_mm)))