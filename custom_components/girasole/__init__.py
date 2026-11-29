"""Girasole: the sun forecast from the roof's own last 14 days and Open-Meteo, for the Girasole page and
the Energy dashboard."""
from __future__ import annotations

import logging
import os

import voluptuous as vol

from homeassistant.components.recorder import get_instance
from homeassistant.components.recorder.statistics import async_add_external_statistics, statistics_during_period
from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv, issue_registry as ir
from homeassistant.helpers.event import async_track_time_change
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .bills import Bills, kind_of
from .const import (BILLS_DIR, BILLS_STORE, CONF_PUN, CONFIG_FILE, DOMAIN, FILES_STORE, ISSUE_PICK, ISSUE_WEATHER,
                    PUN_STORE, SERVICE_PRICES)
from .coordinator import STAT_METADATA, GirasoleCoordinator
from .panel import async_serve_files, async_setup_panel, remove_panel

_LOGGER = logging.getLogger(__name__)
PLATFORMS = [Platform.SENSOR]
OLD_DOMAIN = "solar_view"  # the integration's name until November 2026
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

type GirasoleConfigEntry = ConfigEntry[GirasoleCoordinator]

BANDS = ("f1", "f2", "f3", "f23")
PRICES_SCHEMA = vol.Schema({
    vol.Required("month"): vol.All(cv.string, vol.Match(r"^(19|20)\d{2}-(0[1-9]|1[0-2])\Z")),
    # Bounded so nan and inf never reach the sensor's attributes.
    **{vol.Optional(b): vol.All(vol.Coerce(float), vol.Range(min=0, max=100)) for b in BANDS},
    # Below 0 too: a bonus can outweigh the fixed part.
    vol.Optional("fixed"): vol.All(vol.Coerce(float), vol.Range(min=-100000, max=100000)),
})


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    await async_serve_files(hass)

    async def set_prices(call: ServiceCall) -> None:
        """A finished month's bill figures stored and priced; the month alone removes it."""
        entry = next((e for e in hass.config_entries.async_entries(DOMAIN)
                      if e.state is ConfigEntryState.LOADED), None)
        if entry is None:
            raise ServiceValidationError("Girasole is not loaded")
        month = call.data["month"]
        if month >= dt_util.now().strftime("%Y-%m"):
            raise ServiceValidationError(f"{month} is not over yet: only finished months take a bill's prices")
        bands = {b: call.data[b] for b in BANDS if b in call.data}
        if not bands and "fixed" in call.data:
            raise ServiceValidationError("A month needs its band prices beside the fixed part")
        if bands and kind_of(bands) is None:
            raise ServiceValidationError("Give f1, f2 and f3; or f1 and f23; or f1 alone")
        figures = {**bands, **({"fixed": call.data["fixed"]} if "fixed" in call.data else {})} if bands else None
        await entry.runtime_data.bills.async_set(month, figures)

    hass.services.async_register(DOMAIN, SERVICE_PRICES, set_prices, schema=PRICES_SCHEMA)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: GirasoleConfigEntry) -> bool:
    await _adopt_old_name(hass)  # first: the panel reads girasole.yaml
    # The panel first: the page works without the forecast, so it stays in the sidebar while Open-Meteo is down
    # and the first refresh fails (setup retries, and replaces it).
    await async_setup_panel(hass, {**entry.data, **entry.options})
    coordinator = GirasoleCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    coordinator.bills = bills = Bills(hass, pun=bool((entry.options or {}).get(CONF_PUN)), config={**entry.data, **entry.options})
    await coordinator.bills.async_load()
    entry.runtime_data = coordinator
    # A coordinator without listeners stops polling: keep it running when the sensor is disabled, since the
    # Energy forecast and the stored day-ahead values come from the same runs.
    entry.async_on_unload(coordinator.async_add_listener(lambda: None))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    async def _read_and_price(always: bool) -> None:
        if not await bills.async_read_folder() and always:  # a bill read has priced already
            await bills.async_price()

    # In the background: a year of billed months reads a year of hourly statistics, the new bills are parsed
    # first, and startup need not wait.
    entry.async_create_background_task(hass, _read_and_price(True), "girasole bills")
    # This month's estimate grows with its statistics: priced again at a quarter past each hour, once Home
    # Assistant has written the last hour's (the page asks for them then too). The bills folder is read then too,
    # always: a folder made after setup is found within the hour (without one the read is a single is_dir).
    async def _hourly(_now) -> None:
        await _read_and_price(bills.pun)

    entry.async_on_unload(async_track_time_change(hass, _hourly, minute=15, second=0))
    entry.async_on_unload(entry.add_update_listener(_reload))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: GirasoleConfigEntry) -> bool:
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    # Here and not through entry.async_on_unload, whose callbacks also run when setup fails and retries.
    if unloaded:
        remove_panel(hass)
    return unloaded


async def async_remove_entry(hass: HomeAssistant, entry: GirasoleConfigEntry) -> None:
    """Removed: its panel, its repair issues, its stored weather and day-ahead values, its bills, read files and PUN
    means go too. The sun_forecast statistic stays, as every removed integration's statistics do (Developer tools >
    Statistics deletes it)."""
    remove_panel(hass)  # an entry deleted while its setup retries is never unloaded
    for issue in (ISSUE_WEATHER, ISSUE_PICK):
        ir.async_delete_issue(hass, DOMAIN, issue)
    await Store(hass, 1, DOMAIN).async_remove()
    await Store(hass, 1, BILLS_STORE).async_remove()
    await Store(hass, 1, PUN_STORE).async_remove()
    await Store(hass, 1, FILES_STORE).async_remove()


async def _adopt_old_name(hass: HomeAssistant) -> None:
    """What Solar view (solar_view) kept, taken over once by an install that has none of its own: solar_view.yaml and
    solar_view_bills/ renamed, the stores copied (hand-set bill prices cannot be read again) and, on the first start,
    the sun_forecast history copied. The old entry deletes its own stores when it is removed."""
    def rename_files() -> None:
        for old, new in ((f"{OLD_DOMAIN}.yaml", CONFIG_FILE), (f"{OLD_DOMAIN}_bills", BILLS_DIR)):
            if os.path.exists(old := hass.config.path(old)) and not os.path.exists(new := hass.config.path(new)):
                try:
                    os.rename(old, new)
                except OSError as err:
                    _LOGGER.warning("Girasole: %s could not be renamed to %s: %s", old, new, err)

    if not hass.config_entries.async_entries(OLD_DOMAIN):  # Solar view still installed reads them under its names
        await hass.async_add_executor_job(rename_files)
    first = False
    for key in (DOMAIN, BILLS_STORE, PUN_STORE, FILES_STORE):
        new = Store(hass, 1, key)
        if await new.async_load() is None and (old := await Store(hass, 1, OLD_DOMAIN + key[len(DOMAIN):]).async_load()) is not None:
            await new.async_save(old)
            first = first or key == DOMAIN
    if not first:
        return
    # The recorder renames only its own statistics, so the hours are written again under the new id.
    old_id = f"{OLD_DOMAIN}:sun_forecast"
    try:
        rows = (await get_instance(hass).async_add_executor_job(
            statistics_during_period, hass, dt_util.utc_from_timestamp(0), None, {old_id}, "hour", None, {"mean"})).get(old_id, [])
        if hours := [{"start": dt_util.utc_from_timestamp(r["start"]), "mean": r["mean"]} for r in rows if r.get("mean") is not None]:
            async_add_external_statistics(hass, STAT_METADATA, hours)
            _LOGGER.info("Girasole: %s hours of the sun forecast copied from %s", len(hours), old_id)
    except Exception as err:  # noqa: BLE001 - the history is a nicety, setup goes on without it
        _LOGGER.warning("Girasole: the sun forecast history of %s could not be copied: %s", old_id, err)


async def _reload(hass: HomeAssistant, entry: GirasoleConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)
