"""Import FLO charging history into Home Assistant long-term statistics.

Each finished session (start, end, Wh, cost) is placed hour by hour, then written as
two external statistics usable in the Energy dashboard:

  flo_ev:<uid>_energy  (kWh, sum)
  flo_ev:<uid>_cost    (currency, sum)

The whole history is rebuilt on every import, so running it again is safe.
Approach adapted from sirunderground/ha-flo-ev, Copyright (c) 2026 sirunderground, MIT License.
"""
from __future__ import annotations

import logging
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from typing import Any

from homeassistant.components.recorder import get_instance
from homeassistant.components.recorder.models import StatisticMeanType
from homeassistant.components.recorder.statistics import async_add_external_statistics
from homeassistant.const import UnitOfEnergy
from homeassistant.core import HomeAssistant

from .api import FloApi
from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)
HOUR = timedelta(hours=1)


def _parse(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return (dt if dt.tzinfo else dt.replace(tzinfo=UTC)).astimezone(UTC)


def hourly_buckets(
    sessions: list[dict[str, Any]], power_kw: float | None = None
) -> tuple[dict[datetime, float], dict[datetime, float], str | None]:
    """Return ({hour: kWh}, {hour: cost}, currency) for finished sessions.

    FLO only gives start, end (unplug) and energy. With `power_kw` the energy is
    placed from the start at that power until delivered, like a real car charge;
    if it does not fit before the end, it is spread evenly over the session.
    """
    energy: dict[datetime, float] = defaultdict(float)
    cost: dict[datetime, float] = defaultdict(float)
    currency = None
    for s in sessions:
        start, end = _parse(s.get("startDate")), _parse(s.get("endDate"))
        kwh = (s.get("energyTransferredWh") or 0) / 1000
        if start is None or end is None or end <= start or kwh <= 0:
            continue
        price = s.get("energyCost")
        currency = currency or s.get("currency")
        if power_kw:
            end = min(end, start + timedelta(hours=kwh / power_kw))
        total = (end - start).total_seconds()
        hour = start.replace(minute=0, second=0, microsecond=0)
        while hour < end:
            share = (min(end, hour + HOUR) - max(start, hour)).total_seconds() / total
            energy[hour] += kwh * share
            if isinstance(price, (int, float)):
                cost[hour] += price * share
            hour += HOUR
    return dict(energy), dict(cost), currency


def cumulative_rows(buckets: dict[datetime, float]) -> Any:
    rows, running = [], 0.0
    for hour in sorted(buckets):
        running += buckets[hour]
        rows.append({"start": hour, "state": round(running, 4), "sum": round(running, 4)})
    return rows


def _meta(statistic_id: str, name: str, unit: str, unit_class: str | None) -> Any:
    return {"source": DOMAIN, "statistic_id": statistic_id, "name": name, "has_sum": True,
            "mean_type": StatisticMeanType.NONE, "unit_of_measurement": unit, "unit_class": unit_class}


def statistic_ids(uid: str) -> tuple[str, str]:
    slug = "".join(c if c.isalnum() else "_" for c in uid.lower())
    return f"{DOMAIN}:{slug}_energy", f"{DOMAIN}:{slug}_cost"


async def async_import_history(
    hass: HomeAssistant, api: FloApi, uid: str, name: str, power_kw: float | None
) -> None:
    """Fetch the station's history and write it as external statistics.

    Both statistics are cleared first, so hours that no longer have energy keep no old rows.
    """
    sessions = await api.session_history(uid)
    energy, cost, currency = hourly_buckets(sessions, power_kw)
    if not energy:
        return
    energy_id, cost_id = statistic_ids(uid)
    get_instance(hass).async_clear_statistics([energy_id, cost_id])
    async_add_external_statistics(hass, _meta(energy_id, f"{name} energy", UnitOfEnergy.KILO_WATT_HOUR,
                                              "energy"), cumulative_rows(energy))
    if cost and currency:
        async_add_external_statistics(hass, _meta(cost_id, f"{name} cost", currency, None),
                                      cumulative_rows(cost))
    _LOGGER.debug("FLO history for %s: %d sessions, %.1f kWh over %d hours",
                  name, len(sessions), sum(energy.values()), len(energy))
