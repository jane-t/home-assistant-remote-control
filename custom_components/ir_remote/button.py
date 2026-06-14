"""IR Remote virtual button entities — press to transmit a learned IR command."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from infrared_protocols.commands import Command
from infrared_protocols.commands.nec import NECCommand

from homeassistant.components.button import ButtonEntity
from homeassistant.components.infrared import (  # type: ignore[import-not-found]
    InfraredEmitterConsumerEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_NAME
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import (
    CONF_FINGERPRINT,
    CONF_TIMINGS,
    CONF_TRANSMITTER,
    DOMAIN,
    IR_CARRIER_FREQUENCY,
    TRANSMIT_REPEAT_GAP,
    TRANSMIT_REPEATS,
)

_LOGGER = logging.getLogger(__name__)

# NEC protocol timing constants (µs) used to rebuild raw fingerprints when no
# captured timings are available (e.g. manually entered codes).  Values match
# infrared_protocols.commands.nec.
_NEC_HEADER_MARK = 9000
_NEC_HEADER_SPACE = -4500
_NEC_BIT_MARK = 562
_NEC_ONE_SPACE = -1687
_NEC_ZERO_SPACE = -562


class ReplayCommand(Command):
    """Command that replays captured raw timings verbatim.

    infrared_protocols (verified at 6.0.0) provides no generic raw-timings
    command class, so this implements the Command contract directly:
    get_raw_timings() plus the modulation/repeat_count attributes set by
    Command.__init__.
    """

    def __init__(self, timings: list[int], *, modulation: int) -> None:
        """Initialise with the exact timings to transmit."""
        super().__init__(modulation=modulation)
        self._timings = timings

    def get_raw_timings(self) -> list[int]:
        """Return the captured timings unchanged."""
        return self._timings


def _build_command(fp: str, timings: list[int] | None) -> Command:
    """Build an infrared_protocols Command for a learned button.

    Prefers replaying the exact captured timings (protocol-agnostic and
    faithful to the original remote).  Falls back to NEC encoding or a
    NEC-style reconstruction for manually entered codes.
    """
    if timings:
        return ReplayCommand(list(timings), modulation=IR_CARRIER_FREQUENCY)
    if fp.startswith("nec:"):
        _, addr_hex, cmd_hex = fp.split(":")
        return NECCommand(
            address=int(addr_hex, 16),
            command=int(cmd_hex, 16),
            modulation=IR_CARRIER_FREQUENCY,
        )
    if fp.startswith("raw:"):
        # Lossy fallback: the raw fingerprint stores one bit per space, so we
        # rebuild a NEC-style frame.  Only used when no timings were captured.
        bits = fp[4:]
        frame: list[int] = [_NEC_HEADER_MARK, _NEC_HEADER_SPACE]
        for bit in bits:
            frame.append(_NEC_BIT_MARK)
            frame.append(_NEC_ONE_SPACE if bit == "1" else _NEC_ZERO_SPACE)
        frame.append(_NEC_BIT_MARK)
        return ReplayCommand(frame, modulation=IR_CARRIER_FREQUENCY)
    raise ValueError(f"Unrecognised fingerprint format: {fp!r}")


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up IR Remote virtual button entities from a config entry."""
    transmitter_id: str | None = entry.data.get(CONF_TRANSMITTER)
    if not transmitter_id:
        return

    async_add_entities(
        [
            IrRemoteButtonEntity(
                entry=entry,
                transmitter_entity_id=transmitter_id,
                name=sub.data[CONF_NAME],
                fp=sub.data[CONF_FINGERPRINT],
                timings=sub.data.get(CONF_TIMINGS),
                subentry_id=sub_id,
            )
            for sub_id, sub in entry.subentries.items()
            if CONF_FINGERPRINT in sub.data and CONF_NAME in sub.data
        ]
    )


class IrRemoteButtonEntity(InfraredEmitterConsumerEntity, ButtonEntity):
    """Virtual button that transmits a learned IR code when pressed."""

    _attr_has_entity_name = True

    def __init__(
        self,
        entry: ConfigEntry,
        transmitter_entity_id: str,
        name: str,
        fp: str,
        timings: list[int] | None,
        subentry_id: str,
    ) -> None:
        """Initialise the virtual button entity."""
        # InfraredEmitterConsumerEntity is configured via this attribute, not __init__ args.
        self._infrared_emitter_entity_id = transmitter_entity_id
        self._fingerprint = fp
        self._timings = timings
        self._attr_name = name
        self._attr_unique_id = f"{entry.entry_id}_{subentry_id}_button"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
        )

    async def async_press(self) -> None:
        """Transmit the learned IR code via the configured emitter entity."""
        _LOGGER.debug(
            "Transmitting %s (captured timings: %s)",
            self._fingerprint,
            "yes" if self._timings else "no",
        )
        try:
            command = _build_command(self._fingerprint, self._timings)
        except ValueError as err:
            raise HomeAssistantError(
                f"Cannot transmit button — stored code is invalid: {err}"
            ) from err

        try:
            for attempt in range(TRANSMIT_REPEATS):
                if attempt:
                    await asyncio.sleep(TRANSMIT_REPEAT_GAP)
                await self._send_command(command)
        except HomeAssistantError:
            raise
        except Exception as err:
            raise HomeAssistantError(
                f"Failed to transmit IR command: {err}"
            ) from err
