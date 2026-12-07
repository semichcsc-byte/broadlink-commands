"""The Broadlink Commands integration."""

from __future__ import annotations

import asyncio
import logging
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass
from typing import Any

from broadlink.device import Device
from broadlink.exceptions import BroadlinkException
from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryError, ConfigEntryNotReady
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import issue_registry as ir

from . import device as bl
from .const import (
    CONF_DEVTYPE,
    CONF_HOST,
    CONF_MAC,
    CONF_MODEL,
    DOMAIN,
    LIBRARY_RECOVERY_URL,
)

_LOGGER = logging.getLogger(__name__)
PLATFORMS = [Platform.BUTTON]

type BroadlinkConfigEntry = ConfigEntry[BroadlinkRuntime]


@callback
def async_check_library(hass: HomeAssistant) -> bool:
    """Surface incompatible dependency code as an actionable repair."""
    try:
        bl.check_library()
    except bl.IncompatibleLibrary as err:
        _LOGGER.error("%s", err)
        ir.async_create_issue(
            hass,
            DOMAIN,
            "incompatible_library",
            is_fixable=False,
            is_persistent=True,
            severity=ir.IssueSeverity.ERROR,
            translation_key="incompatible_library",
            translation_placeholders={"documentation_url": LIBRARY_RECOVERY_URL},
            learn_more_url=LIBRARY_RECOVERY_URL,
        )
        return False
    ir.async_delete_issue(hass, DOMAIN, "incompatible_library")
    return True


@dataclass
class BroadlinkRuntime:
    """What the platforms need at runtime."""

    host: str
    mac: str
    devtype: int
    loaded: Any = None

    def connect(self) -> AbstractAsyncContextManager[Device]:
        """Authenticate fresh; sessions expire and the device may have rebooted."""
        return bl.connect(self.host, self.mac, self.devtype)


async def async_setup_entry(hass: HomeAssistant, entry: BroadlinkConfigEntry) -> bool:
    if not async_check_library(hass):
        raise ConfigEntryError(
            translation_domain=DOMAIN,
            translation_key="incompatible_library",
        )

    runtime = BroadlinkRuntime(
        host=entry.data[CONF_HOST],
        mac=entry.data[CONF_MAC],
        devtype=entry.data[CONF_DEVTYPE],
    )

    try:
        async with runtime.connect():
            pass
    except bl.DeviceLocked as err:
        raise ConfigEntryNotReady(
            translation_domain=DOMAIN,
            translation_key="device_locked",
        ) from err
    except (OSError, BroadlinkException) as err:
        raise ConfigEntryNotReady(f"Cannot reach {runtime.host}") from err

    runtime.loaded = _snapshot(entry)
    entry.runtime_data = runtime

    # Owned by the config entry rather than by a command, so that adding a command
    # cannot reassign it and orphan the previous command's button.
    dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, entry.unique_id or entry.entry_id)},
        connections={(dr.CONNECTION_NETWORK_MAC, dr.format_mac(runtime.mac))},
        name=entry.title,
        manufacturer="Broadlink",
        model=entry.data.get(CONF_MODEL),
        # The device page has no hook for adding a subentry, so link to the page
        # that does have the "Add command" button.
        configuration_url=(
            f"homeassistant://config/integrations/integration/{DOMAIN}"
            f"#config_entry={entry.entry_id}"
        ),
    )

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_reload))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: BroadlinkConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


def _snapshot(entry: BroadlinkConfigEntry) -> Any:
    return (
        entry.title,
        dict(entry.data),
        [(sid, sub.title, dict(sub.data)) for sid, sub in entry.subentries.items()],
    )


async def _async_reload(hass: HomeAssistant, entry: BroadlinkConfigEntry) -> None:
    """Adding or removing a command changes which buttons should exist.

    An import adds many commands at once and each one queues this listener;
    serialising them and skipping when nothing changed reloads only once.
    """
    # Listeners start eagerly, mid-import; yield so every command is in place.
    await asyncio.sleep(0)
    locks: dict[str, asyncio.Lock] = hass.data.setdefault(DOMAIN, {})
    async with locks.setdefault(entry.entry_id, asyncio.Lock()):
        if (
            entry.state is ConfigEntryState.LOADED
            and entry.runtime_data.loaded == _snapshot(entry)
        ):
            return
        await hass.config_entries.async_reload(entry.entry_id)
