"""
Pure HTML parsers for idokep.hu pages.

This module has no Home Assistant imports so it can be tested in isolation and
executed in an executor thread (BeautifulSoup parsing is CPU bound).
"""

from __future__ import annotations

import datetime as dt
import re
import unicodedata
from typing import Any
from zoneinfo import ZoneInfo

from bs4 import BeautifulSoup, Tag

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

_TEMP_RE = re.compile(r"(-?\d+)[^\d]*(?:C|\u2103)")
_INT_RE = re.compile(r"-?\d+")
_TIME_RE = re.compile(r"(\d{1,2}):(\d{2})")
_PERCENT_RE = re.compile(r"(\d{1,3})\s*%")
_MM_RE = re.compile(r"(\d+(?:[.,]\d+)?)\s*mm")
_HU_DATE_RE = re.compile(r"(\d{4})\.\s*([a-záéíóöőúüű]+)\s+(\d{1,2})\.", re.IGNORECASE)
_MAX_DAY_NUMBER = 31
_TITLE_RE = re.compile(r"^\s*(.+?)\s+időjárás\b", re.IGNORECASE)
_BUDAPEST_DISTRICT_RE = re.compile(
    r"budapest (?:[1-9]|1[0-9]|2[0-3]|i|ii|iii|iv|v|vi|vii|viii|ix|"
    r"x|xi|xii|xiii|xiv|xv|xvi|xvii|xviii|xix|xx|xxi|xxii|xxiii)\.? kerulet"
)
_POPOVER_ALT_RE = re.compile(
    r"forecastIcons/[^'\"]+['\"][^>]*alt=['\"]([^'\"]+)['\"]"
    r"|alt=['\"]([^'\"]+)['\"][^>]*forecastIcons/"
)
_POPOVER_TEXT_RE = re.compile(r"forecastIcons/[^>]+>([^<]+)")

_unknown_conditions: set[str] = set()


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


def normalize_location(text: str) -> str:
    """Normalize a place name; Időkép serves Budapest districts as Budapest."""
    decomposed = unicodedata.normalize("NFKD", text)
    stripped = "".join(c for c in decomposed if not unicodedata.combining(c))
    name = " ".join(stripped.casefold().split())
    return "budapest" if _BUDAPEST_DISTRICT_RE.fullmatch(name) else name


def location_matches(requested: str, resolved: str | None) -> bool:
    """
    Return True if the page Időkép served belongs to the requested location.

    Időkép silently falls back to Budapest for unknown locations (HTTP 200), so
    the resolved name from the page title is compared with the request.
    """
    req = normalize_location(requested)
    return bool(req and resolved and req == normalize_location(resolved))


def _soup(html: str) -> BeautifulSoup:
    return BeautifulSoup(html, "html.parser")


def _find(parent: Tag, name: str, class_: str) -> Tag | None:
    found = parent.find(name, class_=class_)
    return found if isinstance(found, Tag) else None


def _attr(tag: Tag | None, attr: str) -> str | None:
    if tag is None:
        return None
    value = tag.get(attr)
    return value if isinstance(value, str) else None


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


def _parse_location_name(soup: BeautifulSoup) -> str | None:
    if soup.title and (match := _TITLE_RE.match(soup.title.get_text())):
        return match.group(1).strip()
    return None


def _parse_sun_times(soup: BeautifulSoup, today: dt.date) -> dict[str, dt.datetime]:
    result: dict[str, dt.datetime] = {}
    for key, label in (("sunrise", "Napkelte"), ("sunset", "Napnyugta")):
        for img in soup.find_all("img", alt=label):
            if not isinstance(img, Tag) or not isinstance(img.parent, Tag):
                continue
            if match := _TIME_RE.search(img.parent.get_text(" ", strip=True)):
                result[key] = dt.datetime.combine(
                    today,
                    dt.time(int(match.group(1)), int(match.group(2))),
                    tzinfo=BUDAPEST_TZ,
                )
                break
    return result


def _parse_short_forecast(soup: BeautifulSoup) -> str | None:
    container = soup.find("div", class_="shortCurrentWeatherText")
    if isinstance(container, Tag) and (
        desc := _find(container, "div", "scTextDescription")
    ):
        return desc.get_text(strip=True) or None
    return None


def _daily_precipitation(col: Tag) -> float | None:
    """Return the daily precipitation amount in mm ("." means none)."""
    span = _find(col, "span", "mm")
    if span is None:
        # Időkép only draws a rain bar for days with expected precipitation.
        return None if col.find("div", class_="rainlevel-container") else 0.0
    text = span.get_text(strip=True)
    if text in ("", "."):
        return 0.0
    return _mm(text)


def parse_current(html: str, now: dt.datetime | None = None) -> dict[str, Any]:
    """Parse the current conditions page (/idojaras/<location>)."""
    soup = _soup(html)
    temp_div = soup.find("div", class_="current-temperature")
    match = _TEMP_RE.search(temp_div.get_text()) if isinstance(temp_div, Tag) else None
    if match is None:
        msg = "Current temperature not found on the page"
        raise IdokepParseError(msg)

    if not (location := _parse_location_name(soup)):
        msg = "Current location not found in the page title"
        raise IdokepParseError(msg)

    result: dict[str, Any] = {
        "location_name": location,
        "temperature": int(match.group(1)),
    }
    cond_div = soup.find("div", class_="current-weather")
    if isinstance(cond_div, Tag) and (condition_hu := cond_div.get_text(strip=True)):
        result["condition_hu"] = condition_hu
        result["condition"] = map_condition(condition_hu)
    title_div = soup.find("div", class_="current-weather-title")
    if isinstance(title_div, Tag):
        result["weather_title"] = title_div.get_text(strip=True)
    result.update(_parse_sun_times(soup, _today(now)))
    if short_forecast := _parse_short_forecast(soup):
        result["short_forecast"] = short_forecast
    # The current page embeds the daily forecast strip; its first column is today.
    first_col = soup.find("div", class_="dailyForecastCol")
    if isinstance(first_col, Tag):
        result["precipitation"] = _daily_precipitation(first_col)
    return result


def _alert_type(description: str) -> str:
    lowered = description.lower()
    for hungarian, english in ALERT_TYPE_MAP.items():
        if hungarian in lowered:
            return english
    return "general"


def _parse_alerts(soup: BeautifulSoup) -> list[dict[str, Any]]:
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

    bar = soup.find("div", id="topalertbar")
    if isinstance(bar, Tag):
        classes: list[str] = bar.get_attribute_list("class")
        level = next((lvl for lvl in ALERT_LEVELS if lvl in classes), None)
        link = bar.find("a")
        if level and isinstance(link, Tag):
            text = link.get_text(strip=True)
            add(level, re.sub(r"^[\s\S]*?riasztás", "riasztás", text).strip(), None)

    for container in soup.find_all("div", class_="genericHourlyAlert"):
        if not isinstance(container, Tag):
            continue
        link = _find(container, "a", "hover-over")
        description = _attr(link, "data-bs-content")
        if not link or not description:
            continue
        lowered = description.lower()
        level = next((lvl for word, lvl in _ALERT_LEVEL_WORDS if word in lowered), None)
        if level is None:
            continue
        src = _attr(_find(link, "img", "forecast-alert-icon"), "src")
        icon_url = f"{BASE_URL}{src}" if src and src.startswith("/") else src
        add(level, description, icon_url)
    return alerts


def alerts_by_level(alerts: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    """Group alerts by severity level."""
    grouped: dict[str, list[dict[str, Any]]] = {lvl: [] for lvl in ALERT_LEVELS}
    for alert in alerts:
        grouped[alert["level"]].append({k: v for k, v in alert.items() if k != "level"})
    return grouped


def _hourly_precipitation(card: Tag) -> float | None:
    if card.find("div", class_="rainlevel-na"):
        return 0.0
    rainlevel = card.find("div", class_="rainlevel")
    if not isinstance(rainlevel, Tag):
        return None
    # Bar heights are pixels, not millimetres: only report explicit mm values.
    container = rainlevel.parent if isinstance(rainlevel.parent, Tag) else card
    texts = [container.get_text(" ", strip=True)]
    texts += [
        value
        for el in container.find_all(None, attrs={"data-bs-content": True})
        if isinstance(el, Tag) and (value := _attr(el, "data-bs-content"))
    ]
    return next((mm for text in texts if (mm := _mm(text)) is not None), None)


def _parse_hourly_card(
    card: Tag, day: dt.date, hour: int, minute: int
) -> dict[str, Any]:
    temp_div = _find(card, "div", "tempValue")
    temp_a = temp_div.find("a") if temp_div else None
    icon = _find(card, "div", "forecast-icon-container")
    icon_a = icon.find("a") if icon else None
    chance_div = _find(card, "div", "hourly-rain-chance")
    chance = _PERCENT_RE.search(chance_div.get_text()) if chance_div else None
    return {
        "datetime": dt.datetime.combine(
            day, dt.time(hour, minute), tzinfo=BUDAPEST_TZ
        ).isoformat(),
        "temperature": _first_int(temp_a.get_text())
        if isinstance(temp_a, Tag)
        else None,
        "condition": map_condition(
            _attr(icon_a if isinstance(icon_a, Tag) else None, "data-bs-content")
        ),
        "precipitation": _hourly_precipitation(card),
        "precipitation_probability": int(chance.group(1)) if chance else None,
    }


def parse_hourly(html: str, now: dt.datetime | None = None) -> dict[str, Any]:
    """Parse the hourly forecast page (/elorejelzes/<location>), including alerts."""
    soup = _soup(html)
    local_now = _local_now(now)
    day = local_now.date()
    last_hour: int | None = local_now.hour
    forecast: list[dict[str, Any]] = []
    for card in soup.find_all("div", class_="wide-hourly-forecast-card"):
        if not isinstance(card, Tag):
            continue
        hour_div = _find(card, "div", "wide-hourly-forecast-hour")
        match = _TIME_RE.search(hour_div.get_text()) if hour_div else None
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
    alerts = _parse_alerts(soup)
    return {
        "hourly_forecast": forecast,
        "alerts": alerts,
        "alerts_by_level": alerts_by_level(alerts),
    }


def _daily_date(col: Tag, fallback: dt.date) -> dt.date:
    icon_alert = _find(col, "div", "dfIconAlert")
    title = _attr(_find(icon_alert, "a", "interact") if icon_alert else None, "title")
    if title and (match := _HU_DATE_RE.search(title)):
        month = _HU_MONTHS.get(match.group(2).lower())
        if month:
            try:
                return dt.date(int(match.group(1)), month, int(match.group(3)))
            except ValueError:
                pass
    day_num = _find(col, "span", "dfDayNum")
    day = _first_int(day_num.get_text() if day_num else None)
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


def _daily_temperatures(col: Tag) -> tuple[int | None, int | None]:
    close = col.find("div", class_=["min-max-close", "min-max-closer"])
    if isinstance(close, Tag):
        links = close.find_all("a")
        if len(links) >= 2:  # noqa: PLR2004
            return _first_int(links[0].get_text()), _first_int(links[1].get_text())

    def temp(class_: str) -> int | None:
        div = _find(col, "div", class_)
        link = div.find("a") if div else None
        return _first_int(link.get_text()) if isinstance(link, Tag) else None

    return temp("max"), temp("min")


def _daily_condition(col: Tag) -> str | None:
    icon_alert = _find(col, "div", "dfIconAlert")
    link = icon_alert.find("a") if icon_alert else None
    popover = _attr(link if isinstance(link, Tag) else None, "data-bs-content")
    if not popover:
        return None
    if match := _POPOVER_ALT_RE.search(popover):
        return map_condition((match.group(1) or match.group(2)).strip())
    if match := _POPOVER_TEXT_RE.search(popover):
        return map_condition(match.group(1).strip())
    return None


def parse_daily(html: str, now: dt.datetime | None = None) -> dict[str, Any]:
    """Parse the 30 day forecast page (/30napos/<location>)."""
    soup = _soup(html)
    today = _today(now)
    forecast: list[dict[str, Any]] = []
    for index, col in enumerate(soup.find_all("div", class_="dailyForecastCol")):
        if not isinstance(col, Tag):
            continue
        high, low = _daily_temperatures(col)
        forecast.append(
            {
                "datetime": _daily_date(
                    col, today + dt.timedelta(days=index)
                ).isoformat(),
                "temperature": high,
                "templow": low,
                "condition": _daily_condition(col),
                "precipitation": _daily_precipitation(col),
            }
        )
    if not forecast:
        msg = "No daily forecast found on the page"
        raise IdokepParseError(msg)
    return {"daily_forecast": forecast}
