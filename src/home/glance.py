"""
The weather and the calendar at a glance (ADR-0173, request, 2026-12-13: "ein konfigurierbares Wetter-Widget und ein
konfigurierbares Kalender-Widget"): what the start page's two widgets show.

The weather is the forecast the weather source fetches with its days (sources/weather, data type "forecast"): kept as
it came, never a measured value. The calendar is the person's own entries in kindly and the appointments of the
connected calendars, as in the week plan (planner).
"""

from __future__ import annotations

from datetime import date, time, timedelta

from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

# WMO weather codes as Open-Meteo gives them: (words, icon of the sprite)
SKY = {
    0: (_("Clear"), "sun"),
    1: (_("Mostly clear"), "cloud-sun"),
    2: (_("Partly cloudy"), "cloud-sun"),
    3: (_("Overcast"), "cloud"),
    45: (_("Fog"), "cloud-fog"),
    48: (_("Fog"), "cloud-fog"),
    51: (_("Drizzle"), "cloud-drizzle"),
    53: (_("Drizzle"), "cloud-drizzle"),
    55: (_("Drizzle"), "cloud-drizzle"),
    56: (_("Freezing drizzle"), "cloud-drizzle"),
    57: (_("Freezing drizzle"), "cloud-drizzle"),
    61: (_("Light rain"), "cloud-rain"),
    63: (_("Rain"), "cloud-rain"),
    65: (_("Heavy rain"), "cloud-rain"),
    66: (_("Freezing rain"), "cloud-rain"),
    67: (_("Freezing rain"), "cloud-rain"),
    71: (_("Light snow"), "cloud-snow"),
    73: (_("Snow"), "cloud-snow"),
    75: (_("Heavy snow"), "cloud-snow"),
    77: (_("Snow grains"), "cloud-snow"),
    80: (_("Showers"), "cloud-rain"),
    81: (_("Showers"), "cloud-rain"),
    82: (_("Heavy showers"), "cloud-rain"),
    85: (_("Snow showers"), "cloud-snow"),
    86: (_("Snow showers"), "cloud-snow"),
    95: (_("Thunderstorm"), "cloud-lightning"),
    96: (_("Thunderstorm with hail"), "cloud-lightning"),
    99: (_("Thunderstorm with hail"), "cloud-lightning"),
}


def _clock(hours) -> str | None:
    if not isinstance(hours, (int, float)):
        return None
    minutes = round(hours * 60)
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def _number(value, digits=0):
    return round(value, digits) if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def weather(widget, ctx) -> dict:
    from sources.models import RawRecord, SourceConnection

    subject_id = ctx["subject_id"]
    settings = widget["s"]
    today = timezone.localdate()
    last = today + timedelta(days=settings["days"] - 1)
    connected = SourceConnection.objects.filter(subject_id=subject_id, source="weather").exists()
    rows = (
        RawRecord.objects.filter(
            subject_id=subject_id,
            source="weather",
            data_type="forecast",
            deleted_at__isnull=True,
            source_key__in=[f"forecast:{today + timedelta(days=i)}" for i in range(settings["days"])],
        ).values_list("payload", "last_seen_at")
        if connected
        else []
    )
    days, fetched = [], None
    for payload, seen in sorted(rows, key=lambda row: str((row[0] or {}).get("date"))):
        try:
            day = date.fromisoformat(payload["date"])
        except (KeyError, TypeError, ValueError):
            continue
        if not today <= day <= last:
            continue
        words, icon = SKY.get(payload.get("code"), (_("Weather"), "cloud"))
        days.append(
            {
                "day": day,
                "sky": str(words),
                "icon": icon,
                "high": _number(payload.get("temp_max")),
                "low": _number(payload.get("temp_min")),
                "rain": _number(payload.get("precipitation"), 1),
                "rain_chance": _number(payload.get("rain_chance")),
                "wind": _number(payload.get("wind_max")),
                "uv": _number(payload.get("uv_max"), 1),
                "sunshine": _number(payload.get("sunshine_h"), 1),
                "sunrise": _clock(payload.get("sunrise")),
                "sunset": _clock(payload.get("sunset")),
            }
        )
        fetched = max(fetched, seen) if fetched else seen
    return {
        "connected": connected,
        "days": days,
        "show": settings["show"],
        "fetched": fetched,
        "href": reverse("sources:connect", args=["weather"])
        if not connected
        else reverse("sources:detail", args=["weather"]),
    }


def calendar(widget, ctx) -> dict:
    """The next days: each day's entries by time, the all-day ones first."""
    from planner.external import appointments, calendar_choices, connected_sources, per_day
    from planner.models import SUGGESTED
    from planner.today import entries_on

    subject_id = ctx["subject_id"]
    settings = widget["s"]
    today = timezone.localdate()
    last = today + timedelta(days=settings["days"] - 1)
    sources = connected_sources(subject_id)
    skip = set(settings["skip"])  # calendars left out one by one, or a whole connection (before 2026-12-18)
    shown = [s for s in sources if s not in skip]
    found: dict[date, list] = {today + timedelta(days=i): [] for i in range(settings["days"])}
    if settings["own"]:
        for day in found:
            for entry in entries_on(subject_id, day):
                found[day].append(
                    {
                        "start": entry["start"],
                        "end": entry["end"],
                        "title": entry["title"],
                        "place": "",
                        "source": "",
                        "color": "own",
                        "suggested": entry["status"] == SUGGESTED,
                    }
                )
    if shown:
        picked = [
            a for a in appointments(subject_id, today, last) if a["source"] in shown and a["calendar_key"] not in skip
        ]
        for day, items in per_day(picked, today, last).items():
            for a in items:
                timed = not a["all_day"] and a["start"].date() == day
                found[day].append(
                    {
                        "start": a["start"].time() if timed else None,
                        "end": a["end"].time() if timed and a["end"].date() == day else None,
                        "title": a["title"] or str(_("(no title)")),
                        "place": a["location"],
                        "source": " · ".join(x for x in (str(a["source_label"]), a.get("calendar") or "") if x),
                        "color": a["calendar_key"],
                        "suggested": False,
                    }
                )
    now = timezone.localtime().time()
    days = []
    for day, items in found.items():
        items.sort(key=lambda i: (i["start"] is not None, i["start"] or time.min, i["title"].lower()))
        days.append(
            {
                "day": day,
                "items": [
                    {
                        "time": i["start"].strftime("%H:%M") if i["start"] else "",
                        "end": i["end"].strftime("%H:%M") if i["end"] else "",
                        "title": i["title"],
                        "place": i["place"],
                        "source": i["source"],
                        "color": i["color"],
                        "suggested": i["suggested"],
                        # today's appointments that are over are shown faded
                        "past": day == today and (i["end"] or i["start"] or time.max) < now,
                    }
                    for i in items
                ],
            }
        )
    return {
        "view": settings["view"],
        "days": days,
        "calendars": [{"value": k, "label": str(v)} for k, v in calendar_choices(subject_id).items()],
        # the colours the person chose, by calendar ("own": kindly's entries); the others get one of their own
        "colours": dict(settings.get("colours") or {}),
        "href": reverse("planner:week"),
    }
