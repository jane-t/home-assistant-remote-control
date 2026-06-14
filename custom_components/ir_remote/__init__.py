"""IR Remote Buttons — learn, detect, and transmit IR remote commands."""

from __future__ import annotations

import logging

from homeassistant.components.infrared import (  # type: ignore[import-not-found]
    async_get_receivers,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady

from .const import CONF_RECEIVER, CONF_TRANSMITTER

_LOGGER = logging.getLogger(__name__)


def _platforms_for(entry: ConfigEntry) -> list[Platform]:
    """Return the platforms required by this entry."""
    platforms = [Platform.EVENT]
    if entry.data.get(CONF_TRANSMITTER):
        platforms.append(Platform.BUTTON)
    return platforms


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up IR Remote from a config entry."""
    receiver_id: str = entry.data[CONF_RECEIVER]

    # If the infrared platform hasn't finished loading yet, ConfigEntryNotReady
    # tells HA to retry setup automatically rather than failing permanently.
    if receiver_id not in async_get_receivers(hass):
        raise ConfigEntryNotReady(
            f"IR receiver {receiver_id!r} is not yet available — will retry"
        )

    # Remember which platforms were actually loaded so unload matches setup
    # even if the transmitter option changed in between.
    entry.runtime_data = _platforms_for(entry)
    await hass.config_entries.async_forward_entry_setups(entry, entry.runtime_data)
    # Reload on options change or subentry add/remove so the event entity
    # is rebuilt with the updated event_types list.
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    platforms = entry.runtime_data or _platforms_for(entry)
    return await hass.config_entries.async_unload_platforms(entry, platforms)


async def _async_update_listener(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload the entry when options or subentries change."""
    await hass.config_entries.async_reload(entry.entry_id)
