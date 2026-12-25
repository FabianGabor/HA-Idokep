"""
Pure HTML parsers for idokep.hu pages.

This module has no Home Assistant imports so it can be tested in isolation and
executed in an executor thread.
"""

from __future__ import annotations

import datetime as dt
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
    "jégeső": "hail",
    "havazás": "snowy",
    "intenzív havazás": "snowy",
    "hószállingózás": "snowy",
    "hófúvás": "snowy",
    "hófúvás havazással": "snowy",
    "hózápor": "snowy",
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
_ALERT_LEVEL_WORDS: tuple[tuple[str, str], ...] = (
    ("sárga", "yellow"),
    ("narancs", "orange"),
    ("piros", "red"),
    ("vörös", "red"),
)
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

# Időkép describes the strength in words only (the classes of its wind icons). The
# speeds (km/h) are the midpoints of the matching Beaufort ranges of HungaroMet.
# "Gyenge" covers levels 1-3, because Időkép has no weaker word above calm.
WIND_SPEED_MAP: dict[str, int] = {
    "szelcsend": 0,
    "gyenge": 10,
    "mersekelt": 25,
    "elenk": 35,
    "eros": 45,
    "viharos": 55,
    "erosen viharos": 66,
    "szelvihar": 79,
    "orkan": 118,
}

_WIND_TEXT_RE = re.compile(
    r"(szelcsend|.+?)(?: (?:eszak|del)?(?:i|keleti|nyugati))?(?: szel)?"
)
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

_unknown_conditions: set[str] = set()
_unknown_winds: set[str] = set()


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
    # The current page embeds the daily forecast strip; its first column is today.
    if (first_col := document.css_first("div.dailyForecastCol")) is not None:
        result["precipitation"] = _daily_precipitation(first_col)
        today = _today(now)
        result["daily_warnings"] = _parse_daily_warnings(document, today)
        # Időkép drops today's column in the evening.
        result["daily_warnings_from"] = _daily_date(first_col, today).isoformat()
    return result


def _alert_type(description: str) -> str:
    lowered = description.lower()
    for hungarian, english in ALERT_TYPE_MAP.items():
        if hungarian in lowered:
            return english
    return "general"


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

    for container in document.css("div.genericHourlyAlert"):
        link = container.css_first("a.hover-over")
        description = _attr(link, "data-bs-content")
        if link is None or not description:
            continue
        lowered = description.lower()
        level = next((lvl for word, lvl in _ALERT_LEVEL_WORDS if word in lowered), None)
        if level is None:
            continue
        src = _attr(link.css_first("img.forecast-alert-icon"), "src")
        icon_url = f"{BASE_URL}{src}" if src and src.startswith("/") else src
        add(level, description, icon_url)
    return alerts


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


def _parse_hourly_card(
    card: LexborNode, day: dt.date, hour: int, minute: int
) -> dict[str, Any]:
    temp = card.css_first("div.tempValue a")
    icon = card.css_first("div.forecast-icon-container a")
    chance_div = card.css_first("div.hourly-rain-chance")
    chance = _PERCENT_RE.search(_text(chance_div))
    wind_speed, wind_bearing = _hourly_wind(card)
    return {
        "datetime": dt.datetime.combine(
            day, dt.time(hour, minute), tzinfo=BUDAPEST_TZ
        ).isoformat(),
        "temperature": _first_int(_text(temp)),
        "condition": map_condition(_attr(icon, "data-bs-content")),
        "precipitation": _hourly_precipitation(card),
        "precipitation_probability": int(chance.group(1)) if chance else None,
        "wind_speed": wind_speed,
        "wind_bearing": wind_bearing,
    }


def _wind_speed(text: str | None) -> int | None:
    """Estimate the wind speed in km/h from text like "Mérsékelt déli szél"."""
    if not text or (match := _WIND_TEXT_RE.fullmatch(_fold(text))) is None:
        return None
    strength = match.group(1)
    if (speed := WIND_SPEED_MAP.get(strength)) is None and (
        strength not in _unknown_winds
    ):
        _unknown_winds.add(strength)
        LOGGER.warning(
            "Unknown Időkép wind strength %r, please report it at "
            "https://github.com/FabianGabor/HA-Idokep/issues",
            text,
        )
    return speed


def _hourly_wind(card: LexborNode) -> tuple[int | None, int | None]:
    """Return the estimated speed (km/h) and the bearing the wind blows from."""
    container = card.css_first("div.hourly-wind")
    if container is None:
        return None, None
    speed = _wind_speed(_attr(container.css_first("a"), "data-bs-content"))
    style = _attr(container.css_first("div.wind"), "style")
    angle = _WIND_ANGLE_RE.search(style or "")
    # A calm hour has no direction.
    return speed, int(angle.group(1)) % 360 if angle and speed != 0 else None


def parse_hourly(html: str, now: dt.datetime | None = None) -> dict[str, Any]:
    """Parse the hourly forecast page (/elorejelzes/<location>), including alerts."""
    document = _document(html)
    local_now = _local_now(now)
    day = local_now.date()
    last_hour: int | None = local_now.hour
    forecast: list[dict[str, Any]] = []
    for card in document.css("div.wide-hourly-forecast-card"):
        hour_div = card.css_first("div.wide-hourly-forecast-hour")
        match = _TIME_RE.search(_text(hour_div))
        if match is None:
            continue
        hour, minute = int(match.group(1)), int(match.group(2))
        if hour > 23 or minute > 59:  # noqa: PLR2004
            continue
        if last_hour is not None and hour < last_hour:
            day += dt.timedelta(days=1)
        last_hour = hour
        forecast.append(_parse_hourly_card(card, day, hour, minute))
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
            month_index = fallback.year * 12 + fallback.month - 1 + month_offset
            year, month = divmod(month_index, 12)
            try:
                candidates.append(dt.date(year, month + 1, day))
            except ValueError:
                continue
        if candidates:
            return min(
                candidates, key=lambda candidate: abs((candidate - fallback).days)
            )
    return fallback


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
