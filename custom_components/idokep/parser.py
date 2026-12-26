"""
Pure HTML parsers for idokep.hu pages.

This module has no Home Assistant imports so it can be tested in isolation and
executed in an executor thread.
"""

from __future__ import annotations

import datetime as dt
import html as html_lib
import json
import re
import unicodedata
from typing import Any
from zoneinfo import ZoneInfo

from selectolax.lexbor import LexborHTMLParser, LexborNode

from .const import LOGGER

BUDAPEST_TZ = ZoneInfo("Europe/Budapest")
BASE_URL = "https://www.idokep.hu"


class IdokepParseError(Exception):
    """Raised when a page does not contain the expected data."""


class IdokepStationNotFoundError(IdokepParseError):
    """Raised when the user has no weather station."""


CONDITION_MAP: dict[str, str] = {
    "napos": "sunny",
    "derült": "sunny",
    "borult": "cloudy",
    "erősen felhős": "cloudy",
    "közepesen felhős": "partlycloudy",
    "gyengén felhős": "partlycloudy",
    "száraz zivatar": "lightning",
    "villámlás": "lightning",
    "zivatar": "lightning-rainy",
    "zápor": "rainy",
    "szitálás": "rainy",
    "gyenge eső": "rainy",
    "eső": "rainy",
    "eső viharos széllel": "rainy",
    "köd": "fog",
    "ködös": "fog",
    "ködszitálás": "fog",
    "párás": "fog",
    "pára": "fog",
    "porvihar": "exceptional",
    "erős eső": "pouring",
    "intenzív eső": "pouring",
    "jégeső": "hail",
    "havazás": "snowy",
    "intenzív havazás": "snowy",
    "hószállingózás": "snowy",
    "hófúvás": "snowy",
    "hófúvás havazással": "snowy",
    "hózápor": "snowy",
    "hózivatar": "snowy",
    "havas eső": "snowy-rainy",
    "fagyott eső": "snowy-rainy",
    "ónos eső": "snowy-rainy",
    "szeles": "windy",
}
CONDITIONS: tuple[str, ...] = tuple(sorted(set(CONDITION_MAP.values())))

ALERT_LEVELS: tuple[str, ...] = ("yellow", "orange", "red")
ALERT_TYPE_MAP: dict[str, str] = {
    "ónos eső": "freezing_rain",
    "ónosesőre": "freezing_rain",
    "vihar": "storm",
    "zivatar": "thunderstorm",
    "szél": "wind",
    "hó": "snow",
    "havazás": "snow",
    "eső": "rain",
    "köd": "fog",
    "hőség": "heat",
    "hideg": "cold",
    "fagy": "frost",
}
# Checked before ALERT_TYPE_MAP: "Hidegfront erős széllel" is a front, not wind.
_DAILY_WARNING_TYPES: tuple[tuple[str, str], ...] = (
    ("hidegfront", "cold_front"),
    ("melegfront", "warm_front"),
    ("szeles", "wind"),
    ("havazás", "snow"),
)
# The most severe first, in case a text mentions several levels.
_ALERT_LEVEL_WORDS: tuple[tuple[str, str], ...] = (
    ("piros", "red"),
    ("vörös", "red"),
    ("narancs", "orange"),
    ("sárga", "yellow"),
)
# Alert types of the API and their English names (the levels are 0-3).
API_ALERT_TYPES: dict[str, str] = {
    "zivatar": "thunderstorm",
    "szel": "wind",
    "eso": "rain",
    "onoseso": "freezing_rain",
    "hofuvas": "blowing_snow",
    "ho": "snow",
    "kod": "fog",
    "fagy": "frost",
    "meleg": "heat",
}
# Időkép lists the other types only for the day.
_CURRENT_ALERT_TYPES = frozenset(
    {"thunderstorm", "wind", "rain", "freezing_rain", "blowing_snow"}
)
API_ALERT_LEVELS: tuple[str, ...] = ("none", *ALERT_LEVELS)
# Station fields of the API: our name and the plausible range. The units are °C, hPa,
# degrees, m/s, %, mm/h and mm.
STATION_FIELDS: dict[str, tuple[str, float, float]] = {
    "hom": ("temperature", -60, 60),
    "p": ("pressure", 850, 1100),
    "szelirany": ("wind_bearing", 0, 360),
    "szelero": ("wind_speed", 0, 120),
    "szellokes": ("wind_gust", 0, 120),
    "rh": ("humidity", 0, 100),
    "csap1": ("precipitation_intensity", 0, 1000),
    "csap24": ("precipitation_24h", 0, 1000),
}
# Plausible limit of the hourly forecast in km/h.
_MAX_WIND_SPEED = 300
# Older measurements are not current any more; stations report every few minutes.
MAX_MEASUREMENT_AGE = dt.timedelta(hours=1)
_MAX_CLOCK_DRIFT = dt.timedelta(minutes=10)
_HU_MONTHS: dict[str, int] = {
    "január": 1,
    "február": 2,
    "március": 3,
    "április": 4,
    "május": 5,
    "június": 6,
    "július": 7,
    "augusztus": 8,
    "szeptember": 9,
    "október": 10,
    "november": 11,
    "december": 12,
}

_WIND_ANGLE_RE = re.compile(r"--rotateAngle:\s*(-?\d+)")
_TEMP_RE = re.compile(r"(-?\d+)[^\d]*(?:C|\u2103)")
_INT_RE = re.compile(r"-?\d+")
_TIME_RE = re.compile(r"(\d{1,2}):(\d{2})")
_PERCENT_RE = re.compile(r"(\d{1,3})\s*%")
_MM_RE = re.compile(r"(\d+(?:[.,]\d+)?)\s*mm")
_HU_DATE_RE = re.compile(r"(\d{4})\.\s*([a-záéíóöőúüű]+)\s+(\d{1,2})\.", re.IGNORECASE)
_MAX_DAY_NUMBER = 31
_TITLE_RE = re.compile(r"^\s*(.+?)\s+időjárás\b", re.IGNORECASE)
_BUDAPEST_DISTRICTS: tuple[str, ...] = (
    *("I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII"),
    *("XIII", "XIV", "XV", "XVI", "XVII", "XVIII", "XIX", "XX", "XXI", "XXII"),
    "XXIII",
)
_BUDAPEST_DISTRICT_RE = re.compile(
    r"(?:budapest,? )?(\d{1,2}|[ivx]+)(?:\. ?| )ker(?:\.|ulet)?"
)
_POPOVER_ALT_RE = re.compile(
    r"forecastIcons/[^'\"]+['\"][^>]*alt=['\"]([^'\"]+)['\"]"
    r"|alt=['\"]([^'\"]+)['\"][^>]*forecastIcons/"
)
_POPOVER_TEXT_RE = re.compile(r"forecastIcons/[^>]+>([^<]+)")

_OBSERVATION_RE = re.compile(
    r"(?P<description>[^<]*?)(?:,\s*(?P<temperature>-?\d+(?:[.,]\d+)?)\s*°C)?"
    r"\s*<br>(?P<place>[^<]+),\s*\d{1,2}:\d{2}\b"
)
_ICON_RE = re.compile(r"\d{3}")
# Map icon codes without a forecast icon: clear night and night fog only exist as map
# icons, the others look like a neighbouring code.
_MAP_ONLY_ICONS = frozenset({"002", "300"})
_ICON_ALIASES: dict[str, str] = {
    "044": "043",
    "050": "051",
    "080": "081",
    "082": "083",
    "091": "090",
    "093": "088",
    "364": "064",
}

_unknown_conditions: set[str] = set()
_unknown_alert_types: set[str] = set()


def map_condition(text: str | None) -> str | None:
    """Map an Időkép (Hungarian) condition text to a Home Assistant condition."""
    if not text:
        return None
    key = " ".join(text.split()).lower()
    if (condition := CONDITION_MAP.get(key)) is not None:
        return condition
    if key not in _unknown_conditions:
        _unknown_conditions.add(key)
        LOGGER.warning(
            "Unknown Időkép weather condition %r, please report it at "
            "https://github.com/FabianGabor/HA-Idokep/issues",
            text,
        )
    return None


def _fold(text: str) -> str:
    """Return the text without accents, case and repeated whitespace."""
    decomposed = unicodedata.normalize("NFKD", text)
    stripped = "".join(c for c in decomposed if not unicodedata.combining(c))
    return " ".join(stripped.casefold().split())


def canonical_location(text: str) -> str:
    """
    Return the place name in the form Időkép resolves.

    Budapest districts have their own data, but only under "Budapest XI. ker";
    any other spelling (e.g. "Budapest XI. kerület") silently serves Budapest.
    """
    if match := _BUDAPEST_DISTRICT_RE.fullmatch(_fold(text)):
        number = match.group(1).upper()
        if number.isdecimal() and 1 <= int(number) <= len(_BUDAPEST_DISTRICTS):
            number = _BUDAPEST_DISTRICTS[int(number) - 1]
        if number in _BUDAPEST_DISTRICTS:
            return f"Budapest {number}. ker"
    return text.strip()


def normalize_location(text: str) -> str:
    """Normalize a place name for comparison."""
    return _fold(canonical_location(text))


def location_matches(requested: str, resolved: str | None) -> bool:
    """
    Return True if the page Időkép served belongs to the requested location.

    Időkép silently falls back to Budapest for unknown locations (HTTP 200), so
    the resolved name from the page title is compared with the request.
    """
    req = normalize_location(requested)
    return bool(req and resolved and req == normalize_location(resolved))


def _document(html: str) -> LexborHTMLParser:
    document = LexborHTMLParser(html, scripting=True)
    document.strip_tags(["script", "style"])
    return document


def _attr(tag: LexborNode | None, attr: str) -> str | None:
    return tag.attrs.get(attr) if tag is not None else None


def _text(tag: LexborNode | None, *, strip: bool = False) -> str:
    return tag.text(strip=strip) if tag is not None else ""


def _first_int(text: str | None) -> int | None:
    if text and (match := _INT_RE.search(text)):
        return int(match.group())
    return None


def _mm(text: str | None) -> float | None:
    if text and (match := _MM_RE.search(text)):
        return float(match.group(1).replace(",", "."))
    return None


def _local_now(now: dt.datetime | None) -> dt.datetime:
    current = now or dt.datetime.now(BUDAPEST_TZ)
    if current.tzinfo is None:
        current = current.replace(tzinfo=BUDAPEST_TZ)
    return current.astimezone(BUDAPEST_TZ)


def _today(now: dt.datetime | None) -> dt.date:
    return _local_now(now).date()


def _parse_location_name(document: LexborHTMLParser) -> str | None:
    if match := _TITLE_RE.match(_text(document.css_first("head title"))):
        return match.group(1).strip()
    return None


def _parse_sun_times(
    document: LexborHTMLParser, today: dt.date
) -> dict[str, dt.datetime]:
    result: dict[str, dt.datetime] = {}
    for key, label in (("sunrise", "Napkelte"), ("sunset", "Napnyugta")):
        for img in document.css(f'img[alt="{label}"]'):
            if (parent := img.parent) is not None and (
                match := _TIME_RE.search(parent.text(separator=" ", strip=True))
            ):
                result[key] = dt.datetime.combine(
                    today,
                    dt.time(int(match.group(1)), int(match.group(2))),
                    tzinfo=BUDAPEST_TZ,
                )
                break
    return result


def _daily_precipitation(col: LexborNode) -> float | None:
    """Return the daily precipitation amount in mm ("." means none)."""
    span = col.css_first("span.mm")
    if span is None:
        # Időkép only draws a rain bar for days with expected precipitation.
        return None if col.css_first("div.rainlevel-container") is not None else 0.0
    text = span.text(strip=True)
    if text in ("", "."):
        return 0.0
    return _mm(text)


def _warning_type(description: str) -> str:
    lowered = description.lower()
    for hungarian, english in _DAILY_WARNING_TYPES:
        if hungarian in lowered:
            return english
    return _alert_type(description)


def _parse_daily_warnings(
    document: LexborHTMLParser, today: dt.date
) -> list[dict[str, Any]]:
    """Return the warnings (e.g. fog, cold front) shown in the daily strip."""
    warnings: list[dict[str, Any]] = []
    fallback = today
    for col in document.css("div.dailyForecastCol"):
        day = _daily_date(col, fallback)
        fallback = day + dt.timedelta(days=1)
        popover = _attr(col.css_first("div.dfIconAlert a"), "data-bs-content")
        if not popover:
            continue
        for line in LexborHTMLParser(popover).css("div.fc-line"):
            if line.css_first('img[src*="alertIcons/"]') is None:
                continue
            if description := " ".join(line.text().split()):
                warnings.append(
                    {
                        "date": day.isoformat(),
                        "type": _warning_type(description),
                        "description": description,
                    }
                )
    return warnings


def parse_current(html: str, now: dt.datetime | None = None) -> dict[str, Any]:
    """Parse the current conditions page (/idojaras/<location>)."""
    document = _document(html)
    match = _TEMP_RE.search(_text(document.css_first("div.current-temperature")))
    if match is None:
        msg = "Current temperature not found on the page"
        raise IdokepParseError(msg)

    if not (location := _parse_location_name(document)):
        msg = "Current location not found in the page title"
        raise IdokepParseError(msg)

    result: dict[str, Any] = {
        "location_name": location,
        "temperature": int(match.group(1)),
    }
    cond_div = document.css_first("div.current-weather")
    if condition_hu := _text(cond_div, strip=True):
        result["condition_hu"] = condition_hu
        result["condition"] = map_condition(condition_hu)
    if (title_div := document.css_first("div.current-weather-title")) is not None:
        result["weather_title"] = title_div.text(strip=True)
    result.update(_parse_sun_times(document, _today(now)))
    desc = document.css_first("div.shortCurrentWeatherText div.scTextDescription")
    if short_forecast := _text(desc, strip=True):
        result["short_forecast"] = short_forecast
    # The page embeds the daily forecast strip, without today's column in the evening.
    if (first_col := document.css_first("div.dailyForecastCol")) is not None:
        today = _today(now)
        first_day = _published_date(first_col, today)
        if first_day == today:
            result["precipitation"] = _daily_precipitation(first_col)
        result["daily_warnings"] = _parse_daily_warnings(document, today)
        result["daily_warnings_from"] = (first_day or today).isoformat()
    return result


def _alert_type(description: str) -> str:
    lowered = description.lower()
    for hungarian, english in ALERT_TYPE_MAP.items():
        if hungarian in lowered:
            return english
    return "general"


def _alert_level(description: str) -> str | None:
    lowered = description.lower()
    return next((lvl for word, lvl in _ALERT_LEVEL_WORDS if word in lowered), None)


def _parse_alerts(document: LexborHTMLParser) -> list[dict[str, Any]]:
    alerts: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()

    def add(level: str, description: str, icon_url: str | None) -> None:
        if (level, description) in seen:
            return
        seen.add((level, description))
        alerts.append(
            {
                "level": level,
                "type": _alert_type(description),
                "description": description,
                "icon_url": icon_url,
            }
        )

    bar = document.css_first("div#topalertbar")
    if bar is not None:
        classes = (_attr(bar, "class") or "").split()
        level = next((lvl for lvl in ALERT_LEVELS if lvl in classes), None)
        link = bar.css_first("a")
        if level and link is not None:
            text = link.text(strip=True)
            add(level, re.sub(r"^[\s\S]*?riasztás", "riasztás", text).strip(), None)

    # The banner above the forecast, e.g. "Sárga figyelmeztetés sűrű ködre".
    for banner in document.css("div.inlineWeatherAlert"):
        text = " ".join(banner.text(separator=" ").split())
        if (level := _alert_level(text)) is not None:
            add(level, text, None)

    for container in document.css("div.genericHourlyAlert"):
        link = container.css_first("a.hover-over")
        description = _attr(link, "data-bs-content")
        if link is None or not description:
            continue
        if (level := _alert_level(description)) is None:
            continue
        src = _attr(link.css_first("img.forecast-alert-icon"), "src")
        icon_url = f"{BASE_URL}{src}" if src and src.startswith("/") else src
        add(level, description, icon_url)
    return alerts


def _parse_api(content: str) -> dict[str, Any]:
    """Return the JSON object of an API response; errors come with HTTP 200."""
    try:
        payload = json.loads(content)
    except ValueError as err:
        msg = "The API response is not valid JSON"
        raise IdokepParseError(msg) from err
    if not isinstance(payload, dict):
        msg = "The API response is not an object"
        raise IdokepParseError(msg)
    if (error := payload.get("error")) is not None:
        message = error.get("message") if isinstance(error, dict) else error
        msg = f"The API returned an error: {message}"
        raise IdokepParseError(msg)
    return payload


def _int_value(value: Any) -> int | None:
    """Return an integer the API sent as a number or as a string."""
    if isinstance(value, bool) or not isinstance(value, int | str):
        return None
    try:
        return int(value)
    except ValueError:
        return None


def _api_alert(entry: Any) -> tuple[str, int] | None:
    """Return the English type and the level of an alert, None if unreadable."""
    if not isinstance(entry, dict) or not isinstance(code := entry.get("type"), str):
        return None
    if (alert_type := API_ALERT_TYPES.get(code)) is None:
        if code not in _unknown_alert_types:
            _unknown_alert_types.add(code)
            LOGGER.warning(
                "Unknown Időkép alert type %r, please report it at "
                "https://github.com/FabianGabor/HA-Idokep/issues",
                code,
            )
        return None
    level = _int_value(entry.get("level"))
    if level is None or not 0 <= level < len(API_ALERT_LEVELS):
        return None
    return alert_type, level


def _combined_alert_level(
    alert_type: str, periods: dict[str, int]
) -> dict[str, str | None]:
    names = {period: API_ALERT_LEVELS[level] for period, level in periods.items()}
    expected = {"today"} | ({"now"} if alert_type in _CURRENT_ALERT_TYPES else set())
    highest = max(periods.values())
    return {
        "level": API_ALERT_LEVELS[highest]
        if highest or expected <= set(names)
        else None,
        "now": names.get("now"),
        "today": names.get("today"),
    }


def parse_alert_levels(
    content: str,
    now: dt.datetime | None = None,  # noqa: ARG001
) -> dict[str, Any]:
    """
    Parse the alert level per type from the API (/current_weather/<location>/).

    Every type has a "now" and a "today" level. Időkép lists some types only for
    today; a level that is missing or unreadable is None, never "none". The overall
    level is the higher one, and only "none" if every expected level is known.
    """
    msg = "No alerts found in the API response"
    alert = _parse_api(content).get("alert")
    if not isinstance(alert, dict):
        raise IdokepParseError(msg)
    levels: dict[str, dict[str, int]] = {}
    for period in ("now", "today"):
        entries = alert.get(period)
        for entry in entries if isinstance(entries, list) else []:
            if (parsed := _api_alert(entry)) is not None:
                alert_type, level = parsed
                known = levels.setdefault(alert_type, {})
                known[period] = max(level, known.get(period, 0))
    if not levels:
        raise IdokepParseError(msg)
    return {
        "alert_levels": {
            alert_type: _combined_alert_level(alert_type, periods)
            for alert_type, periods in levels.items()
        }
    }


def parse_wind_speeds(
    content: str,
    now: dt.datetime | None = None,  # noqa: ARG001
) -> dict[str, Any]:
    """
    Parse the hourly wind speed in km/h from the API (/weather/<location>/).

    The website only describes the strength in words. The result is keyed by the
    Unix time of the hour.
    """
    hours = _parse_api(content).get("next_hours")
    speeds: dict[int, int] = {}
    for hour in hours if isinstance(hours, list) else []:
        if not isinstance(hour, dict):
            continue
        timestamp = _int_value(hour.get("time"))
        speed = _int_value(hour.get("wind_speed"))
        if (
            timestamp is not None
            and speed is not None
            and 0 <= speed <= _MAX_WIND_SPEED
        ):
            speeds[timestamp] = speed
    if not speeds:
        msg = "No wind speed found in the API response"
        raise IdokepParseError(msg)
    return {"wind_speeds": speeds}


def alerts_by_level(alerts: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    """Group alerts by severity level."""
    grouped: dict[str, list[dict[str, Any]]] = {lvl: [] for lvl in ALERT_LEVELS}
    for alert in alerts:
        grouped[alert["level"]].append({k: v for k, v in alert.items() if k != "level"})
    return grouped


def _hourly_precipitation(card: LexborNode) -> float | None:
    if card.css_first("div.rainlevel-na") is not None:
        return 0.0
    rainlevel = card.css_first("div.rainlevel")
    if rainlevel is None:
        return None
    # Bar heights are pixels, not millimetres: only report explicit mm values.
    container = rainlevel.parent or card
    texts = [container.text(separator=" ", strip=True)]
    texts += [
        value
        for el in container.css("[data-bs-content]")
        if (value := _attr(el, "data-bs-content"))
    ]
    return next((mm for text in texts if (mm := _mm(text)) is not None), None)


def _parse_hourly_card(card: LexborNode, day: dt.date, time: dt.time) -> dict[str, Any]:
    temp = card.css_first("div.tempValue a")
    icon = card.css_first("div.forecast-icon-container a")
    chance_div = card.css_first("div.hourly-rain-chance")
    chance = _PERCENT_RE.search(_text(chance_div))
    wind_description, wind_bearing = _hourly_wind(card)
    return {
        "datetime": dt.datetime.combine(day, time, tzinfo=BUDAPEST_TZ).isoformat(),
        "temperature": _first_int(_text(temp)),
        "condition": map_condition(_attr(icon, "data-bs-content")),
        "precipitation": _hourly_precipitation(card),
        "precipitation_probability": int(chance.group(1)) if chance else None,
        "wind_description": wind_description,
        "wind_bearing": wind_bearing,
    }


def _hourly_wind(card: LexborNode) -> tuple[str | None, int | None]:
    """Return Időkép's own wind text and the bearing the wind blows from."""
    container = card.css_first("div.hourly-wind")
    if container is None:
        return None, None
    description = _attr(container.css_first("a"), "data-bs-content")
    style = _attr(container.css_first("div.wind"), "style")
    angle = _WIND_ANGLE_RE.search(style or "")
    return description or None, int(angle.group(1)) % 360 if angle else None


def parse_hourly(html: str, now: dt.datetime | None = None) -> dict[str, Any]:
    """Parse the hourly forecast page (/elorejelzes/<location>), including alerts."""
    document = _document(html)
    local_now = _local_now(now)
    day = local_now.date()
    last_hour = local_now.hour
    previous: tuple[int, int] | None = None
    forecast: list[dict[str, Any]] = []
    for card in document.css("div.wide-hourly-forecast-card"):
        hour_div = card.css_first("div.wide-hourly-forecast-hour")
        match = _TIME_RE.search(_text(hour_div))
        if match is None:
            continue
        hour, minute = int(match.group(1)), int(match.group(2))
        if hour > 23 or minute > 59:  # noqa: PLR2004
            continue
        if hour < last_hour:
            day += dt.timedelta(days=1)
        last_hour = hour
        # The same hour twice in a row is the one repeated when summer time ends.
        time = dt.time(hour, minute, fold=int((hour, minute) == previous))
        previous = (hour, minute)
        forecast.append(_parse_hourly_card(card, day, time))
    if not forecast:
        msg = "No hourly forecast found on the page"
        raise IdokepParseError(msg)
    alerts = _parse_alerts(document)
    return {
        "hourly_forecast": forecast,
        "alerts": alerts,
        "alerts_by_level": alerts_by_level(alerts),
    }


def _daily_date(col: LexborNode, fallback: dt.date) -> dt.date:
    return _published_date(col, fallback) or fallback


def _published_date(col: LexborNode, near: dt.date) -> dt.date | None:
    """Return the column's date; a bare day number means the one closest to near."""
    title = _attr(col.css_first("div.dfIconAlert a[title]"), "title")
    if title and (match := _HU_DATE_RE.search(title)):
        month = _HU_MONTHS.get(match.group(2).lower())
        if month:
            try:
                return dt.date(int(match.group(1)), month, int(match.group(3)))
            except ValueError:
                pass
    day_num = col.css_first("span.dfDayNum")
    day = _first_int(_text(day_num))
    if day is not None and 1 <= day <= _MAX_DAY_NUMBER:
        candidates: list[dt.date] = []
        for month_offset in (-1, 0, 1):
            month_index = near.year * 12 + near.month - 1 + month_offset
            year, month = divmod(month_index, 12)
            try:
                candidates.append(dt.date(year, month + 1, day))
            except ValueError:
                continue
        if candidates:
            return min(candidates, key=lambda candidate: abs((candidate - near).days))
    return None


def _daily_temperatures(col: LexborNode) -> tuple[int | None, int | None]:
    close = col.css_first("div.min-max-close, div.min-max-closer")
    if close is not None:
        links = close.css("a")
        if len(links) >= 2:  # noqa: PLR2004
            return (
                _first_int(_text(links[0])),
                _first_int(_text(links[1])),
            )

    def temp(class_: str) -> int | None:
        link = col.css_first(f"div.{class_} a")
        return _first_int(_text(link))

    return temp("max"), temp("min")


def _daily_condition(col: LexborNode) -> str | None:
    popover = _attr(col.css_first("div.dfIconAlert a"), "data-bs-content")
    if not popover:
        return None
    if match := _POPOVER_ALT_RE.search(popover):
        return map_condition((match.group(1) or match.group(2)).strip())
    if match := _POPOVER_TEXT_RE.search(popover):
        return map_condition(match.group(1).strip())
    return None


def parse_daily(html: str, now: dt.datetime | None = None) -> dict[str, Any]:
    """Parse the 30 day forecast page (/30napos/<location>)."""
    document = _document(html)
    today = _today(now)
    forecast: list[dict[str, Any]] = []
    previous_date: dt.date | None = None
    for index, col in enumerate(document.css("div.dailyForecastCol")):
        high, low = _daily_temperatures(col)
        fallback_date = (
            previous_date + dt.timedelta(days=1)
            if previous_date is not None
            else today + dt.timedelta(days=index)
        )
        forecast_date = _daily_date(col, fallback_date)
        forecast.append(
            {
                "datetime": forecast_date.isoformat(),
                "temperature": high,
                "templow": low,
                "condition": _daily_condition(col),
                "precipitation": _daily_precipitation(col),
            }
        )
        previous_date = forecast_date
    if not forecast:
        msg = "No daily forecast found on the page"
        raise IdokepParseError(msg)
    return {"daily_forecast": forecast}


def _observation_icon(code: str) -> str | None:
    if not _ICON_RE.fullmatch(code):
        return None
    if code in _MAP_ONLY_ICONS:
        return f"{BASE_URL}/images/idokep/ikon58/{code}.png"
    return f"{BASE_URL}/assets/forecastIcons/{_ICON_ALIASES.get(code, code)}.svg"


def _parse_observation(item: dict[str, Any]) -> dict[str, Any] | None:
    match = _OBSERVATION_RE.match(html_lib.unescape(str(item["tip"])))
    if match is None:
        return None
    latitude, longitude = float(item["eszaki"]), float(item["keleti"])
    if not (abs(latitude) <= 90 and abs(longitude) <= 180):  # noqa: PLR2004
        return None
    description = match["description"].strip()
    temperature = match["temperature"]
    return {
        # Only used to recognize the next observation of the same observer.
        "observer": str(item["user"]),
        "latitude": latitude,
        "longitude": longitude,
        "observed_at": dt.datetime.fromtimestamp(int(item["time"]), dt.UTC),
        "place": match["place"].strip(),
        "description": description,
        "temperature": float(temperature.replace(",", ".")) if temperature else None,
        "icon_url": _observation_icon(str(item.get("ikon"))),
    }


def parse_observations(content: bytes) -> list[dict[str, Any]]:
    """Parse the observations of the Időkép map, skipping unreadable ones."""
    msg = "No observations found in the map data"
    try:
        items = json.loads(content)
    except ValueError as err:
        raise IdokepParseError(msg) from err
    if not isinstance(items, list):
        raise IdokepParseError(msg)
    observations: list[dict[str, Any]] = []
    for item in items:
        try:
            observation = _parse_observation(item)
        except KeyError, TypeError, ValueError, OverflowError, OSError:
            continue
        if observation is not None:
            observations.append(observation)
    if items and not observations:
        raise IdokepParseError(msg)
    return observations


def _measured_at(record: Any, now: dt.datetime) -> dt.datetime | None:
    """Return the time of a station record, None if it has no believable one."""
    timestamp = (
        _int_value(record.get("timestamp")) if isinstance(record, dict) else None
    )
    if timestamp is None:
        return None
    try:
        measured_at = dt.datetime.fromtimestamp(timestamp, dt.UTC)
    except OverflowError, OSError, ValueError:
        return None
    return measured_at if measured_at <= now + _MAX_CLOCK_DRIFT else None


def _measurement(value: Any, low: float, high: float) -> float | None:
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    # NaN and the infinities are never in the range.
    return value if low <= value <= high else None


def parse_station(content: str, now: dt.datetime | None = None) -> dict[str, Any]:
    """
    Parse a user's weather station (/station_measurements/).

    A record may lack some values, so the newest one of each field is returned
    unless it is too old. "measured_at" is the time of the newest record of any age.
    """
    payload = _parse_api(content)
    station_id = payload.get("id")
    if not isinstance(station_id, int | str) or not (text := str(station_id).strip()):
        msg = "The user has no weather station"
        raise IdokepStationNotFoundError(msg)
    records = payload.get("data")
    if not isinstance(records, list):
        msg = "No measurements found in the API response"
        raise IdokepParseError(msg)
    current = _local_now(now).astimezone(dt.UTC)
    dated = sorted(
        (
            (measured_at, record)
            for record in records
            if (measured_at := _measured_at(record, current)) is not None
        ),
        key=lambda item: item[0],
    )
    measurements: dict[str, float] = {}
    times: dict[str, dt.datetime] = {}
    for measured_at, record in dated:
        if current - measured_at > MAX_MEASUREMENT_AGE:
            continue
        for field, (name, low, high) in STATION_FIELDS.items():
            if (value := _measurement(record.get(field), low, high)) is not None:
                measurements[name] = value
                times[name] = measured_at
    place = payload.get("helyseg")
    return {
        "station_id": text,
        "place": place.strip() if isinstance(place, str) else "",
        "measured_at": dated[-1][0] if dated else None,
        "measurements": measurements,
        "times": times,
    }
