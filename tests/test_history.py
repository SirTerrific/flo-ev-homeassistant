"""History import: hour-by-hour split, statistics written, scheduling from setup."""
from datetime import UTC, datetime
from unittest.mock import AsyncMock, patch

import pytest

from custom_components.flo_ev import history
from custom_components.flo_ev.api import FloError


def _h(hour, minute=0):
    return datetime(2026, 12, 1, hour, minute, tzinfo=UTC)


def _session(start, end, wh, cost=None, currency="CAD"):
    return {"startDate": start, "endDate": end, "energyTransferredWh": wh,
            "energyCost": cost, "currency": currency}


def test_spread_evenly_without_power():
    energy, cost, currency = history.hourly_buckets(
        [_session("2026-12-01T01:30:00Z", "2026-12-01T03:30:00Z", 4000, 0.4)])
    assert energy == pytest.approx({_h(1): 1, _h(2): 2, _h(3): 1})
    assert cost == pytest.approx({_h(1): 0.1, _h(2): 0.2, _h(3): 0.1})
    assert currency == "CAD"


def test_power_places_energy_at_the_start():
    # 10 kWh at 10 kW = 1 h of charging, even though the car stayed plugged in 5 h.
    energy, _, _ = history.hourly_buckets(
        [_session("2026-12-01T01:00:00", "2026-12-01T06:00:00+00:00", 10000)], power_kw=10)
    assert energy == pytest.approx({_h(1): 10})


@pytest.mark.parametrize("bad", [
    _session(None, "2026-12-01T03:00:00Z", 1000),
    _session("not a date", "2026-12-01T03:00:00Z", 1000),
    _session("2026-12-01T03:00:00Z", "2026-12-01T03:00:00Z", 1000),  # zero length
    _session("2026-12-01T01:00:00Z", "2026-12-01T03:00:00Z", 0),
])
def test_unusable_sessions_are_skipped(bad):
    assert history.hourly_buckets([bad]) == ({}, {}, None)


def test_cumulative_rows():
    rows = history.cumulative_rows({_h(2): 1.5, _h(1): 1.0})
    assert [(r["start"], r["sum"]) for r in rows] == [(_h(1), 1.0), (_h(2), 2.5)]


@pytest.fixture
def recorder_calls():
    with patch.object(history, "get_instance") as inst, \
         patch.object(history, "async_add_external_statistics") as add:
        yield inst, add


async def test_import_writes_energy_and_cost(hass, recorder_calls):
    inst, add = recorder_calls
    api = AsyncMock()
    api.session_history.return_value = [_session("2026-12-01T01:00:00Z", "2026-12-01T02:00:00Z", 2000, 0.2)]
    await history.async_import_history(hass, api, "U-1", "Garage", None)
    inst.return_value.async_clear_statistics.assert_called_once_with(["flo_ev:u_1_energy", "flo_ev:u_1_cost"])
    (_, e_meta, e_rows), (_, c_meta, c_rows) = (c.args for c in add.call_args_list)
    assert (e_meta["statistic_id"], e_meta["unit_of_measurement"], e_rows[-1]["sum"]) == \
        ("flo_ev:u_1_energy", "kWh", 2.0)
    assert (c_meta["statistic_id"], c_meta["unit_of_measurement"], c_rows[-1]["sum"]) == \
        ("flo_ev:u_1_cost", "CAD", 0.2)


async def test_import_with_no_history_writes_nothing(hass, recorder_calls):
    inst, add = recorder_calls
    api = AsyncMock()
    api.session_history.return_value = []
    await history.async_import_history(hass, api, "U1", "Garage", None)
    inst.assert_not_called()
    add.assert_not_called()


@pytest.mark.parametrize("side_effect", [None, FloError("500")])
async def test_setup_imports_history_when_recorder_is_loaded(hass, entry, api, side_effect):
    hass.config.components.add("recorder")
    with patch.object(history, "async_import_history", AsyncMock(side_effect=side_effect)) as imp:
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    imp.assert_awaited_once()
    assert imp.call_args.args[2:] == ("U1", "Garage", pytest.approx(9.6))  # 40 A x 240 V
