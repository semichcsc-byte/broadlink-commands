"""Export and import learned commands as readable YAML."""

from __future__ import annotations

from types import MappingProxyType
from typing import Any

import voluptuous as vol
import yaml
from homeassistant.config_entries import ConfigEntry, ConfigSubentry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar

from .const import (
    CODE_TYPE_IR,
    CODE_TYPE_RF,
    CONF_AREA_ID,
    CONF_CODE,
    CONF_CODE_TYPE,
    CONF_FREQUENCY,
    SUBENTRY_TYPE_COMMAND,
)


class InvalidImport(ValueError):
    """The pasted text is not a list of commands this integration can use."""


def _hex_code(value: Any) -> str:
    text = "".join(str(value).split()).lower()
    try:
        if not text or not bytes.fromhex(text):
            raise ValueError
    except ValueError as err:
        raise vol.Invalid("code must be hexadecimal") from err
    return text


COMMAND_SCHEMA = vol.Schema(
    {
        vol.Required("name"): vol.All(str, vol.Strip, vol.Length(min=1)),
        vol.Required("type"): vol.In([CODE_TYPE_IR, CODE_TYPE_RF]),
        vol.Required("code"): _hex_code,
        vol.Optional("frequency"): vol.Any(
            None, vol.All(vol.Coerce(float), vol.Range(min=300, max=1000))
        ),
        vol.Optional("area"): vol.Any(None, str),
    }
)
DOCUMENT_SCHEMA = vol.Schema({vol.Required("commands"): [COMMAND_SCHEMA]})


def export_commands(hass: HomeAssistant, entry: ConfigEntry) -> str:
    """Area names rather than ids, so the file still means something elsewhere."""
    areas = ar.async_get(hass)
    commands = []
    for subentry in entry.subentries.values():
        data = subentry.data
        command: dict[str, Any] = {
            "name": subentry.title,
            "type": data.get(CONF_CODE_TYPE) or CODE_TYPE_IR,
        }
        if data.get(CONF_FREQUENCY):
            command["frequency"] = float(data[CONF_FREQUENCY])
        area = areas.async_get_area(data[CONF_AREA_ID]) if data.get(CONF_AREA_ID) else None
        if area is not None:
            command["area"] = area.name
        command["code"] = data[CONF_CODE]
        commands.append(command)
    return yaml.safe_dump(
        {"commands": commands}, sort_keys=False, allow_unicode=True, width=4096
    )


def parse_commands(text: str) -> list[dict[str, Any]]:
    try:
        document = yaml.safe_load(text)
        return DOCUMENT_SCHEMA(document)["commands"]
    except (yaml.YAMLError, vol.Invalid) as err:
        raise InvalidImport(str(err)) from err


def import_commands(
    hass: HomeAssistant,
    entry: ConfigEntry,
    commands: list[dict[str, Any]],
    supports_rf: bool,
) -> tuple[int, int, int]:
    """Add each command as a new button.

    Returns (added, already present, RF commands this device cannot send).
    """
    areas = ar.async_get(hass)
    existing = {
        (subentry.title, subentry.data.get(CONF_CODE))
        for subentry in entry.subentries.values()
    }
    added = skipped = unsupported = 0
    for command in commands:
        if command["type"] == CODE_TYPE_RF and not supports_rf:
            unsupported += 1
            continue
        if (command["name"], command["code"]) in existing:
            skipped += 1
            continue
        area = areas.async_get_area_by_name(command["area"]) if command.get("area") else None
        subentry = ConfigSubentry(
            data=MappingProxyType(
                {
                    CONF_CODE: command["code"],
                    CONF_CODE_TYPE: command["type"],
                    CONF_AREA_ID: area.id if area else None,
                    CONF_FREQUENCY: command.get("frequency")
                    if command["type"] == CODE_TYPE_RF
                    else None,
                }
            ),
            subentry_type=SUBENTRY_TYPE_COMMAND,
            title=command["name"],
            unique_id=None,
        )
        hass.config_entries.async_add_subentry(entry, subentry)
        existing.add((command["name"], command["code"]))
        added += 1
    return added, skipped, unsupported
