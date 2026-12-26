"""Tests for the pure HTML parsers."""

from __future__ import annotations

import datetime as dt
import json
import logging
from itertools import pairwise

import pytest

from custom_components.idokep import parser
from custom_components.idokep.parser import (
    BUDAPEST_TZ,
    CONDITIONS,
    IdokepParseError,
    canonical_location,
    location_matches,
    map_condition,
    parse_alert_levels,
    parse_current,
    parse_daily,
    parse_hourly,
    parse_observations,
    parse_wind_speeds,
)

from .conftest import load_fixture

NOW = dt.datetime(2026, 12, 18, 17, 30, tzinfo=BUDAPEST_TZ)

ALERT_HTML = """
<html><body>
<div id="topalertbar" class="alertbar orange"><a href="/x">Budapest: narancs
 riasztás széllökés miatt</a></div>
<div class="genericHourlyAlert"><a class="hover-over"
 data-bs-content="Sárga figyelmeztetés zivatar miatt">
 <img class="forecast-alert-icon" src="/assets/alert.png"></a></div>
<div class="genericHourlyAlert"><a class="hover-over"
 data-bs-content="Sárga figyelmeztetés zivatar miatt"></a></div>
<div class="genericHourlyAlert"><a class="hover-over"
 data-bs-content="Piros figyelmeztetés hőség miatt">
 <img class="forecast-alert-icon" src="https://cdn/x.png"></a></div>
<div class="genericHourlyAlert"><a class="hover-over"
 data-bs-content="Tájékoztatás"></a></div>
<div class="genericHourlyAlert"><span>no link</span></div>
<div class="wide-hourly-forecast-card">
 <div class="wide-hourly-forecast-hour">23:00</div>
 <div class="tempValue"><a>-3 °C</a></div>
 <div class="forecast-icon-container"><a data-bs-content="Havazás"></a></div>
 <div class="hourly-rain-chance">40 %</div>
 <div><div class="rainlevel"></div><a data-bs-content="1,5 mm"></a></div>
</div>
<div class="wide-hourly-forecast-card">
 <div class="wide-hourly-forecast-hour">0:00</div>
 <div class="tempValue"><a>-4 °C</a></div>
 <div class="rainlevel-na"></div>
</div>
<div class="wide-hourly-forecast-card">
 <div class="wide-hourly-forecast-hour">1:00</div>
 <div><div class="rainlevel"></div></div>
</div>
<div class="wide-hourly-forecast-card">
 <div class="wide-hourly-forecast-hour">25:00</div>
</div>
<div class="wide-hourly-forecast-card"><div>no hour</div></div>
</body></html>
"""


def test_parse_current_fixture() -> None:
    """The current page yields temperature, condition, sun and forecast text."""
    result = parse_current(load_fixture("current_budapest.html"), NOW)

    assert result["location_name"] == "Budapest"
    assert result["temperature"] == 7
    assert result["condition_hu"] == "Erősen felhős"
    assert result["condition"] == "cloudy"
    assert result["sunrise"] == dt.datetime(2026, 12, 18, 7, 27, tzinfo=BUDAPEST_TZ)
    assert result["sunset"] == dt.datetime(2026, 12, 18, 15, 53, tzinfo=BUDAPEST_TZ)
    assert result["short_forecast"] == "Melegfronti tünetek jelentkezhetnek"
    assert result["precipitation"] == 0.0


def test_parse_current_daily_warnings() -> None:
    """Warnings are read per day; plain conditions are not warnings."""
    assert parse_current(load_fixture("current_budapest.html"), NOW)[
        "daily_warnings"
    ] == [
        {"date": "2026-12-18", "type": "fog", "description": "Köd"},
        {"date": "2026-12-19", "type": "wind", "description": "Szeles nap"},
        {"date": "2026-12-20", "type": "wind", "description": "Szeles nap"},
        {"date": "2026-12-21", "type": "cold_front", "description": "Hidegfront"},
        {"date": "2026-12-22", "type": "wind", "description": "Szeles nap"},
    ]


def test_parse_current_daily_warnings_without_popover() -> None:
    """Days without a popover or with an empty line yield no warning."""
    html = """
    <title>Budapest időjárás</title><div class="current-temperature">1 °C</div>
    <div class="dailyForecastCol"></div>
    <div class="dailyForecastCol"><div class="dfIconAlert"><a data-bs-content="
      <div class='fc-line'><img src='/assets/alertIcons/kod.png'></div>
      <div class='fc-line'><img src='/assets/alertIcons/x.png'>Melegfront</div>
    "></a></div></div>
    """
    assert parse_current(html, NOW)["daily_warnings"] == [
        {"date": "2026-12-19", "type": "warm_front", "description": "Melegfront"}
    ]


def test_parse_current_naive_time_uses_budapest_timezone() -> None:
    """A naive parser timestamp is interpreted in the source timezone."""
    now = dt.datetime(2026, 12, 18, 23, 30)  # noqa: DTZ001

    result = parse_current(load_fixture("current_budapest.html"), now)

    assert result["sunrise"].date() == dt.date(2026, 12, 18)


def test_parse_current_minimal_page() -> None:
    """Only the location and temperature are mandatory."""
    result = parse_current(
        "<title>Budapest időjárás - Időkép</title>"
        '<div class="current-temperature">-12 ˚C</div>'
        '<div class="dailyForecastCol"><span class="dfDayNum">18</span>'
        '<span class="mm">3,5 mm</span></div>',
        NOW,
    )
    assert result == {
        "location_name": "Budapest",
        "temperature": -12,
        "precipitation": 3.5,
        "daily_warnings": [],
        "daily_warnings_from": "2026-12-18",
    }


def test_parse_current_uses_visible_weather_data() -> None:
    """Noscript placeholders and script text are not weather readings."""
    result = parse_current(
        """<title>Budapest időjárás - Időkép</title>
        <noscript><div class="current-temperature">99 °C</div></noscript>
        <div class="current-temperature">
          <script>const cachedTemperature = "88 °C";</script>
          <span>7</span> °C
        </div>""",
        NOW,
    )

    assert result["temperature"] == 7


@pytest.mark.parametrize(
    "html",
    [
        "",
        "<html><title>Hiba</title></html>",
        '<div class="current-temperature">n/a</div>',
    ],
)
def test_parse_current_without_temperature(html: str) -> None:
    """A page without temperature is a parse error, not a zero reading."""
    with pytest.raises(IdokepParseError):
        parse_current(html, NOW)


def test_parse_current_without_location() -> None:
    """A valid temperature without a location is not trustworthy."""
    with pytest.raises(IdokepParseError, match="location"):
        parse_current('<div class="current-temperature">12 °C</div>', NOW)


def test_parse_hourly_fixture() -> None:
    """The hourly page yields 36 timezone aware forecast items."""
    result = parse_hourly(load_fixture("hourly_budapest.html"), NOW)
    forecast = result["hourly_forecast"]

    assert len(forecast) == 36
    assert forecast[0] == {
        "datetime": "2026-12-18T18:00:00+01:00",
        "temperature": 7,
        "condition": "cloudy",
        "precipitation": None,
        "precipitation_probability": None,
        "wind_description": "Mérsékelt déli szél",
        "wind_bearing": 190,
    }
    assert all(0 <= item["wind_bearing"] < 360 for item in forecast)
    # Hours roll over to the next day.
    assert forecast[6]["datetime"] == "2026-12-19T00:00:00+01:00"
    assert all(item["condition"] in CONDITIONS for item in forecast)
    assert result["alerts"] == []
    assert result["alerts_by_level"] == {"yellow": [], "orange": [], "red": []}


def test_parse_hourly_synthetic_page() -> None:
    """Precipitation only comes from explicit values, alerts are de-duplicated."""
    result = parse_hourly(ALERT_HTML, NOW)
    forecast = result["hourly_forecast"]

    assert [item["datetime"] for item in forecast] == [
        "2026-12-18T23:00:00+01:00",
        "2026-12-19T00:00:00+01:00",
        "2026-12-19T01:00:00+01:00",
    ]
    assert forecast[0]["temperature"] == -3
    assert forecast[0]["condition"] == "snowy"
    assert forecast[0]["precipitation"] == 1.5
    assert forecast[0]["precipitation_probability"] == 40
    assert forecast[1]["precipitation"] == 0.0
    assert forecast[1]["condition"] is None
    assert forecast[2]["precipitation"] is None
    assert forecast[2]["temperature"] is None

    assert result["alerts"] == [
        {
            "level": "orange",
            "type": "wind",
            "description": "riasztás széllökés miatt",
            "icon_url": None,
        },
        {
            "level": "yellow",
            "type": "thunderstorm",
            "description": "Sárga figyelmeztetés zivatar miatt",
            "icon_url": "https://www.idokep.hu/assets/alert.png",
        },
        {
            "level": "red",
            "type": "heat",
            "description": "Piros figyelmeztetés hőség miatt",
            "icon_url": "https://cdn/x.png",
        },
    ]
    assert [len(v) for v in result["alerts_by_level"].values()] == [1, 1, 1]
    assert result["alerts_by_level"]["yellow"] == [
        {
            "type": "thunderstorm",
            "description": "Sárga figyelmeztetés zivatar miatt",
            "icon_url": "https://www.idokep.hu/assets/alert.png",
        }
    ]


def test_parse_hourly_rollover_at_midnight() -> None:
    """The first midnight forecast is dated tomorrow when fetched before midnight."""
    html = """
    <div class="wide-hourly-forecast-card">
      <div class="wide-hourly-forecast-hour">0:00</div>
    </div>
    """
    now = dt.datetime(2026, 12, 31, 23, 55, tzinfo=BUDAPEST_TZ)

    result = parse_hourly(html, now)

    assert result["hourly_forecast"][0]["datetime"] == "2027-01-01T00:00:00+01:00"


@pytest.mark.parametrize(
    ("text", "description"),
    [
        ("Mérsekelt keleti szél", "Mérsekelt keleti szél"),
        ("Szélcsend", "Szélcsend"),
        ("", None),
    ],
)
def test_parse_hourly_wind(text: str, description: str | None) -> None:
    """The wind text is kept as Időkép wrote it, next to the bearing."""
    html = f"""
    <div class="wide-hourly-forecast-card">
      <div class="wide-hourly-forecast-hour">18:00</div>
      <div class="hourly-wind"><a data-bs-content="{text}">
        <div class="ik wind" style="--rotateAngle:315deg"></div></a></div>
    </div>
    """
    item = parse_hourly(html, NOW)["hourly_forecast"][0]

    assert item["wind_description"] == description
    assert item["wind_bearing"] == 315


@pytest.mark.parametrize(
    ("now", "hours", "offsets"),
    [
        ((2026, 10, 25), (1, 2, 2, 3), ("+02:00", "+02:00", "+01:00", "+01:00")),
        ((2027, 3, 28), (1, 3, 4), ("+01:00", "+02:00", "+02:00")),
    ],
    ids=["autumn", "spring"],
)
def test_parse_hourly_clock_change(
    now: tuple[int, int, int], hours: tuple[int, ...], offsets: tuple[str, ...]
) -> None:
    """Each card is one hour after the previous one, also when the clock changes."""
    html = "".join(
        '<div class="wide-hourly-forecast-card">'
        f'<div class="wide-hourly-forecast-hour">{hour}:00</div></div>'
        for hour in hours
    )
    start = dt.datetime(*now, 0, 30, tzinfo=BUDAPEST_TZ)
    times = [item["datetime"] for item in parse_hourly(html, start)["hourly_forecast"]]
    assert [time[-6:] for time in times] == list(offsets)
    instants = [dt.datetime.fromisoformat(time).timestamp() for time in times]
    assert [b - a for a, b in pairwise(instants)] == [3600] * (len(hours) - 1)


def test_parse_hourly_empty() -> None:
    """A page without hourly cards is a parse error."""
    with pytest.raises(IdokepParseError):
        parse_hourly("<html></html>", NOW)


def test_parse_daily_fixture() -> None:
    """The 30 day page yields dated forecasts with min/max and precipitation."""
    forecast = parse_daily(load_fixture("daily_budapest.html"), NOW)["daily_forecast"]

    assert len(forecast) == 30
    assert forecast[0] == {
        "datetime": "2026-12-18",
        "temperature": 9,
        "templow": 2,
        "condition": "cloudy",
        "precipitation": 0.0,
    }
    assert forecast[3]["datetime"] == "2026-12-21"
    assert forecast[3]["precipitation"] == 8.0
    assert forecast[-1]["datetime"] == "2027-01-16"


def test_parse_daily_fallbacks() -> None:
    """Missing dates fall back to the column index; odd markup yields None."""
    html = """
    <div class="dailyForecastCol">
      <div class="max"><a>5</a></div><div class="min"><a>-1</a></div>
      <div class="dfIconAlert"><a class="interact" title="2026. smarch 40."
        data-bs-content="<img src='/forecastIcons/x.svg'>Ónos eső"></a></div>
      <div class="rainlevel-container"><span class="mm">.</span></div>
    </div>
    <div class="dailyForecastCol">
      <div class="dfIconAlert"><a class="interact" title="2026. február 30."
        data-bs-content="nothing"></a></div>
      <div class="rainlevel-container"></div>
    </div>
    <div class="dailyForecastCol">
      <div class="dfIconAlert"><a data-bs-content=
        "<img alt='Zivatar' src='/forecastIcons/x.svg'>"></a></div>
      <div class="min-max-close"><a>10</a><a>3</a></div>
    </div>
    """
    forecast = parse_daily(html, NOW)["daily_forecast"]

    assert [item["datetime"] for item in forecast] == [
        "2026-12-18",
        "2026-12-19",
        "2026-12-20",
    ]
    assert forecast[0]["temperature"] == 5
    assert forecast[0]["templow"] == -1
    assert forecast[0]["condition"] == "snowy-rainy"
    assert forecast[0]["precipitation"] == 0.0
    assert forecast[1]["condition"] is None
    assert forecast[1]["precipitation"] is None
    assert forecast[1]["temperature"] is None
    assert forecast[2]["condition"] == "lightning-rainy"
    assert (forecast[2]["temperature"], forecast[2]["templow"]) == (10, 3)
    assert forecast[2]["precipitation"] == 0.0


@pytest.mark.parametrize(
    ("now", "day_number", "expected"),
    [
        (NOW, "19", "2026-12-19"),
        (
            dt.datetime(2026, 12, 31, 12, tzinfo=BUDAPEST_TZ),
            "1",
            "2027-01-01",
        ),
        # The neighbouring February has no 31st.
        (
            dt.datetime(2027, 1, 30, 12, tzinfo=BUDAPEST_TZ),
            "31",
            "2027-01-31",
        ),
    ],
)
def test_parse_daily_uses_header_day_without_title(
    now: dt.datetime, day_number: str, expected: str
) -> None:
    """The displayed day number provides a date fallback across month/year ends."""
    html = f"""
    <div class="dailyForecastCol">
      <span class="dfDayNum">{day_number}</span>
      <div class="dfIconAlert"><a class="interact"></a></div>
    </div>
    """

    result = parse_daily(html, now)

    assert result["daily_forecast"][0]["datetime"] == expected


def test_parse_daily_reads_title_without_interact_class() -> None:
    """A title date is used even if Idokep changes the link's class."""
    html = """
    <div class="dailyForecastCol">
      <div class="dfIconAlert">
        <a title="Kedd<br>2026. november 17."></a>
      </div>
    </div>
    """

    result = parse_daily(html, dt.datetime(2026, 11, 16, 20, tzinfo=BUDAPEST_TZ))

    assert result["daily_forecast"][0]["datetime"] == "2026-11-17"


def test_parse_daily_missing_middle_date_follows_previous_column() -> None:
    """A missing title/header inherits the sequence from the previous date."""
    html = """
    <div class="dailyForecastCol">
      <div class="dfIconAlert">
        <a title="Kedd<br>2026. november 17."></a>
      </div>
    </div>
    <div class="dailyForecastCol"></div>
    <div class="dailyForecastCol">
      <div class="dfIconAlert">
        <a title="Csütörtök<br>2026. november 19."></a>
      </div>
    </div>
    """

    result = parse_daily(html, dt.datetime(2026, 11, 16, 20, tzinfo=BUDAPEST_TZ))

    assert [item["datetime"] for item in result["daily_forecast"]] == [
        "2026-11-17",
        "2026-11-18",
        "2026-11-19",
    ]


def test_parse_daily_empty() -> None:
    """A page without daily columns is a parse error."""
    with pytest.raises(IdokepParseError):
        parse_daily("<html></html>", NOW)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Napos", "sunny"),
        ("  Erősen   felhős ", "cloudy"),
        ("ZÁPOR", "rainy"),
        ("", None),
        (None, None),
    ],
)
def test_map_condition(text: str | None, expected: str | None) -> None:
    """Hungarian texts map case and whitespace insensitively."""
    assert map_condition(text) == expected


def test_map_condition_unknown_warns_once(caplog: pytest.LogCaptureFixture) -> None:
    """Unknown conditions return None and are only logged once."""
    parser._unknown_conditions.discard("ufo")
    with caplog.at_level(logging.WARNING):
        assert map_condition("UFO") is None
        assert map_condition("ufo") is None
    assert caplog.text.count("Unknown Időkép weather condition") == 1


def test_condition_map_values_are_valid() -> None:
    """Every mapped condition is a valid Home Assistant weather condition."""
    from homeassistant.components import weather  # noqa: PLC0415

    valid = {
        value
        for name, value in vars(weather).items()
        if name.startswith("ATTR_CONDITION_") and name != "ATTR_CONDITION_CLASS"
    }
    assert len(valid) > 10
    assert set(CONDITIONS) <= valid


@pytest.mark.parametrize(
    ("requested", "resolved", "expected"),
    [
        ("Budapest", "Budapest", True),
        ("pecs", "Pécs", True),
        ("Budapest XI. kerület", "Budapest XI. ker", True),
        ("Budapest XI. ker", "Budapest XII. ker", False),
        ("Budapest XI. kerület", "Budapest", False),
        ("Budapest", "Budapest XI. ker", False),
        ("Budapest 24. kerület", "Budapest", False),
        ("Budapest Nemletezo", "Budapest", False),
        ("Budapest", None, False),
        ("Bud", "Budapest", False),
        ("Gyor", "Budapest", False),
        ("   ", "Budapest", False),
    ],
)
def test_location_matches(
    requested: str, resolved: str | None, *, expected: bool
) -> None:
    """Időkép's silent fallback to Budapest is detected."""
    assert location_matches(requested, resolved) is expected


@pytest.mark.parametrize(
    ("location", "expected"),
    [
        ("Budapest XI. ker", "Budapest XI. ker"),
        ("budapest xi kerület", "Budapest XI. ker"),
        ("Budapest, XI. Ker.", "Budapest XI. ker"),
        ("Budapest 11.kerulet", "Budapest XI. ker"),
        ("XXIII. kerület", "Budapest XXIII. ker"),
        ("Budapest 1. kerület", "Budapest I. ker"),
        ("Budapest 0. kerület", "Budapest 0. kerület"),
        ("Budapest 24. kerület", "Budapest 24. kerület"),
        ("Budapest IIX. kerület", "Budapest IIX. kerület"),
        ("Budapest", "Budapest"),
        (" Kerkakutas ", "Kerkakutas"),
    ],
)
def test_canonical_location(location: str, expected: str) -> None:
    """Every spelling of a Budapest district maps to the name Időkép resolves."""
    assert canonical_location(location) == expected


def test_undated_column_is_not_taken_for_today() -> None:
    """Without a date it is unknown which day the precipitation belongs to."""
    html = """
    <title>Budapest időjárás - Időkép</title>
    <div class="current-temperature">5 ˚C</div>
    <div class="dailyForecastCol"><span class="mm">8 mm</span></div>
    """
    assert "precipitation" not in parse_current(html, NOW)


def test_parse_observations() -> None:
    """Observations keep the place and the weather, not the photo."""
    budapest, szolnok, szeged = parse_observations(
        load_fixture("observations.json").encode()
    )
    assert budapest["place"] == "Budapest XII.ker - Krisztinaváros"
    assert budapest["description"] == "gyengén felhős"
    assert budapest["temperature"] is None
    assert budapest["observed_at"] == dt.datetime.fromtimestamp(1797610000, dt.UTC)
    assert budapest["icon_url"].endswith("/assets/forecastIcons/321.svg")
    assert szolnok["description"] == "borult"
    assert szolnok["temperature"] == 4.8
    # The clear night icon only exists as a map icon.
    assert szeged["icon_url"].endswith("/images/idokep/ikon58/002.png")


def test_parse_observations_skips_unreadable_items() -> None:
    """One bad item does not hide the others."""
    items = json.loads(load_fixture("observations.json"))
    items[0]["tip"] = "borult"
    del items[1]["eszaki"]
    items[2]["ikon"] = "../x"
    items.append({**items[2], "eszaki": 200})
    result = parse_observations(json.dumps(items).encode())
    assert [item["place"] for item in result] == ["Szeged"]
    assert result[0]["icon_url"] is None


@pytest.mark.parametrize("content", [b"<html>", b"{}", b'[{"tip": "x"}]'])
def test_parse_observations_invalid(content: bytes) -> None:
    """Unusable data is an error, not an empty map."""
    with pytest.raises(IdokepParseError):
        parse_observations(content)


def _alerts(now: object, today: object) -> str:
    return json.dumps({"alert": {"now": now, "today": today}})


@pytest.mark.parametrize(
    ("text", "level", "alert_type"),
    [
        ("Sárga figyelmeztetés sűrű ködre", "yellow", "fog"),
        ("NARANCS figyelmeztetés\n\t\tzivatarra", "orange", "thunderstorm"),
        ("Piros figyelmeztetés ónos esőre", "red", "freezing_rain"),
        ("Narancs figyelmeztetés havazásra", "orange", "snow"),
        ("Sárga figyelmeztetés", "yellow", "general"),
    ],
)
def test_parse_alert_banner(text: str, level: str, alert_type: str) -> None:
    """The banner above the forecast is an alert too, listed once."""
    banner = (
        '<a href="/radar#riasztas"><div class="background inlineWeatherAlert">'
        f'\n<i class="fas"></i> {text}\n</div></a>'
    )
    result = parse_hourly(ALERT_HTML.replace("<body>", f"<body>{banner * 2}"), NOW)

    alerts = [a for a in result["alerts"] if a["description"] == " ".join(text.split())]
    assert alerts == [
        {
            "level": level,
            "type": alert_type,
            "description": " ".join(text.split()),
            "icon_url": None,
        }
    ]
    assert len(result["alerts"]) == 4


def test_parse_alert_banners_and_hourly_alerts() -> None:
    """Different banners are kept, a text known from an hour is not repeated."""
    banners = "".join(
        f'<div class="inlineWeatherAlert"><i></i> {text}</div>'
        for text in (
            "Sárga figyelmeztetés zivatar miatt",
            "Sárga figyelmeztetés ködre<br>Narancs figyelmeztetés szélre",
        )
    )
    result = parse_hourly(ALERT_HTML.replace("<body>", f"<body>{banners}"), NOW)

    assert [(a["level"], a["description"]) for a in result["alerts"]] == [
        ("orange", "riasztás széllökés miatt"),
        ("yellow", "Sárga figyelmeztetés zivatar miatt"),
        ("orange", "Sárga figyelmeztetés ködre Narancs figyelmeztetés szélre"),
        ("red", "Piros figyelmeztetés hőség miatt"),
    ]


@pytest.mark.parametrize("text", ["", "Tájékoztatás"])
def test_parse_alert_banner_without_level(text: str) -> None:
    """A banner without a level is not an alert."""
    banner = f'<div class="inlineWeatherAlert"><i></i>{text}</div>'
    result = parse_hourly(ALERT_HTML.replace("<body>", f"<body>{banner}"), NOW)

    assert len(result["alerts"]) == 3


def test_parse_alert_levels_fixture() -> None:
    """All types are read; those listed only for today have no current level."""
    levels = parse_alert_levels(load_fixture("alerts_budapest.json"))["alert_levels"]
    assert set(levels) == set(parser.API_ALERT_TYPES.values())
    assert levels["fog"] == {"level": "yellow", "now": None, "today": "yellow"}
    assert levels["wind"] == {"level": "none", "now": "none", "today": "none"}


@pytest.mark.parametrize(
    ("now", "today", "expected"),
    [
        (1, 3, {"level": "red", "now": "yellow", "today": "red"}),
        (2, 0, {"level": "orange", "now": "orange", "today": "none"}),
        ("1", "2", {"level": "orange", "now": "yellow", "today": "orange"}),
        # Unreadable levels must not look like "no alert".
        (0, 4, {"level": None, "now": "none", "today": None}),
        (0, None, {"level": None, "now": "none", "today": None}),
        (2, "magas", {"level": "orange", "now": "orange", "today": None}),
        (-1, 0, {"level": None, "now": None, "today": "none"}),
        (4, 0, {"level": None, "now": None, "today": "none"}),
        (True, 1, {"level": "yellow", "now": None, "today": "yellow"}),
        (1.5, 1, {"level": "yellow", "now": None, "today": "yellow"}),
    ],
)
def test_parse_alert_levels_combines_periods(
    now: object, today: object, expected: dict
) -> None:
    """The higher level counts; unreadable levels are unknown."""
    content = _alerts(
        [{"type": "szel", "level": now}], [{"type": "szel", "level": today}]
    )
    assert parse_alert_levels(content)["alert_levels"] == {"wind": expected}


@pytest.mark.parametrize("now", [None, [], [{"type": "ho", "level": 0}]])
def test_parse_alert_levels_without_current_level(now: object) -> None:
    """Only types that never have a current level are "none" without it."""
    today = [{"type": "szel", "level": 0}, {"type": "kod", "level": 0}]
    levels = parse_alert_levels(_alerts(now, today))["alert_levels"]
    assert levels["wind"]["level"] is None
    assert levels["fog"]["level"] == "none"


def test_parse_alert_levels_skips_odd_entries(
    caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Odd entries are skipped, unknown types are logged once, duplicates merged."""
    monkeypatch.setattr(parser, "_unknown_alert_types", set())
    content = _alerts(
        None,
        [
            "x",
            {"level": 1},
            {"type": ["szel"], "level": 1},
            {"type": "homokvihar", "level": 3},
            {"type": "homokvihar", "level": 3},
            {"type": "eso", "level": 2},
            {"type": "eso", "level": 1},
        ],
    )
    assert parse_alert_levels(content)["alert_levels"] == {
        "rain": {"level": "orange", "now": None, "today": "orange"}
    }
    assert caplog.text.count("homokvihar") == 1


@pytest.mark.parametrize(
    ("content", "message"),
    [
        ("<html>", "not valid JSON"),
        ("", "not valid JSON"),
        ("[]", "not an object"),
        ('{"error": {"message": "Nincs ilyen város!"}}', "Nincs ilyen város!"),
        ('{"error": "karbantartás"}', "karbantartás"),
        ("{}", "No alerts"),
        ('{"alert": []}', "No alerts"),
        (_alerts([], []), "No alerts"),
        (_alerts([], [{"type": "szel"}]), "No alerts"),
    ],
)
def test_parse_alert_levels_invalid(content: str, message: str) -> None:
    """Responses without any usable level raise instead of clearing the alerts."""
    with pytest.raises(IdokepParseError, match=message):
        parse_alert_levels(content)


@pytest.mark.parametrize(
    ("speed", "expected"),
    [
        ("0", 0),
        (300, 300),
        ("301", None),
        ("-1", None),
        ("8.5", None),
        ("", None),
        (None, None),
        (True, None),
    ],
)
def test_parse_wind_speeds(speed: object, expected: int | None) -> None:
    """Calm is a value, implausible and unreadable speeds are left out."""
    hours = [
        "x",
        {"wind_speed": "5"},
        {"time": "100", "wind_speed": "12"},
        {"time": "200", "wind_speed": speed},
    ]
    speeds = parse_wind_speeds(json.dumps({"next_hours": hours}))["wind_speeds"]
    assert speeds[100] == 12
    assert speeds.get(200) == expected


@pytest.mark.parametrize(
    "content",
    [
        "<html>",
        "{}",
        '{"next_hours": {}}',
        '{"next_hours": []}',
        '{"next_hours": [{"time": "100"}]}',
        '{"error": {"message": "Nincs ilyen varos!"}}',
    ],
)
def test_parse_wind_speeds_invalid(content: str) -> None:
    """A response without any speed is an error."""
    with pytest.raises(IdokepParseError):
        parse_wind_speeds(content)
