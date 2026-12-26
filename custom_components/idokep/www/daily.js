/** Card with the daily forecast: a temperature range, precipitation and phenomena per day. */

import {
  checkWholeNumber,
  configForm,
  ENTITY_FIELD,
  IdokepCard,
  TITLE_FIELDS,
  wholeNumberField,
} from "./card.js";
import { colorsAt, degrees, escapeHtml, icon, isNumber, weatherIcon } from "./html.js";

const MAX_DAYS = 30;
const PHENOMENON_ICONS = {
  cold_front: "snowflake-variant",
  fog: "weather-fog",
  warm_front: "white-balance-sunny",
  wind: "weather-windy",
};
/** Colors of temperatures in °C. */
const TEMPERATURE_COLORS = [
  [-12, "#8E7BD6"],
  [0, "#4E9FD6"],
  [8, "#3FB39B"],
  [18, "#E3BC45"],
  [28, "#EC7F3B"],
  [37, "#CF3B4E"],
];
const MIN_TEMPERATURE_RANGE = 6;
/** The precipitation of a full bar is at least this much. */
const MIN_PRECIPITATION_SCALE = { mm: 4, in: 0.16 };

const phenomenonIcon = (type) => icon(PHENOMENON_ICONS[type] ?? "alert-circle-outline");
const dayOf = (item) => item.datetime.slice(0, 10);

function phenomenaByDay(location) {
  const list = location.attribute(location.sensor("next_phenomenon"), "phenomena") ?? [];
  // Not Map.groupBy: wall tablets often have an older browser.
  const days = new Map();
  for (const phenomenon of list) {
    days.set(phenomenon.date, [...(days.get(phenomenon.date) ?? []), phenomenon]);
  }
  return days;
}

function temperatureColor(value, fahrenheit) {
  const [rgb] = colorsAt(TEMPERATURE_COLORS, fahrenheit ? (value - 32) / 1.8 : value);
  return `rgb(${rgb})`;
}

export function renderDaily(location, forecast, config) {
  const days = (forecast ?? []).slice(0, config.days ?? MAX_DAYS);
  if (!days.length) {
    return `<div class="empty">${escapeHtml(location.missingForecast(forecast))}</div>`;
  }
  const fahrenheit = location.attribute(location.weather, "temperature_unit") === "°F";
  const unit = location.attribute(location.weather, "precipitation_unit") ?? "mm";
  const phenomena = config.hide_phenomena ? new Map() : phenomenaByDay(location);

  const temperatures = days.flatMap((day) => [day.temperature, day.templow]).filter(isNumber);
  const low = Math.min(...temperatures);
  const high = Math.max(...temperatures, low + MIN_TEMPERATURE_RANGE);
  const top = (value) => ((high - value) / (high - low)) * 100;
  const wettest = Math.max(
    MIN_PRECIPITATION_SCALE[unit] ?? MIN_PRECIPITATION_SCALE.mm,
    ...days.map((day) => day.precipitation ?? 0),
  );

  const range = (day) => {
    const max = day.temperature;
    if (!isNumber(max)) return "";
    const min = isNumber(day.templow) ? day.templow : max;
    const colors = [max, min].map((value) => temperatureColor(value, fahrenheit));
    const style = `top:${top(max).toFixed(1)}%;bottom:${(100 - top(min)).toFixed(1)}%;background:linear-gradient(${colors})`;
    return (
      `<i style="${style}"></i><b style="top:${top(max).toFixed(1)}%">${degrees(max)}</b>` +
      (isNumber(day.templow)
        ? `<span style="top:${top(min).toFixed(1)}%">${degrees(min)}</span>`
        : "")
    );
  };

  const column = (day, index) => {
    // Noon, so that no time zone moves the date.
    const date = new Date(`${dayOf(day)}T12:00:00`);
    const format = (options) => date.toLocaleDateString(location.language, options);
    const events = phenomena.get(dayOf(day)) ?? [];
    const rain = day.precipitation || 0;
    const rainText = location.number(rain, { maximumFractionDigits: unit === "in" ? 2 : 1 });
    const weekend = date.getDay() % 6 === 0;
    const label = [
      format({ month: "long", day: "numeric", weekday: "long" }),
      location.condition(day.condition),
      ...[day.temperature, day.templow].filter(isNumber).map(degrees),
      ...events.map((event) => event.description),
      rain && `${rainText} ${unit}`,
    ].filter(Boolean);
    return `<li class="day${weekend ? " weekend" : ""}" title="${escapeHtml(label.join(", "))}"><span class="hidden">${escapeHtml(label.join(", "))}</span><div aria-hidden="true">
${config.hide_phenomena ? "" : `<div class="phenomenon">${events.length ? phenomenonIcon(events[0].type) : ""}</div>`}
${icon(weatherIcon(day.condition), "condition")}
<div class="range">${range(day)}</div>
${config.hide_precipitation ? "" : `<div class="rain">${rain ? `<i style="height:${((rain / wettest) * 100).toFixed(0)}%"></i><span>${rainText}</span>` : ""}</div>`}
<div class="date">${date.getDate()}</div>
<div class="weekday">${escapeHtml(index === 0 || date.getDate() === 1 ? format({ month: "short" }) : format({ weekday: "short" }))}</div></div></li>`;
  };

  const shown = new Map(
    days
      .flatMap((day) => phenomena.get(dayOf(day)) ?? [])
      .map((event) => [`${event.type} ${event.description}`, event]),
  );
  const legend = [...shown.values()].map(
    (event) => `<span>${phenomenonIcon(event.type)}${escapeHtml(event.description)}</span>`,
  );
  if (!config.hide_precipitation) {
    legend.push(
      `<span><i class="swatch"></i>${escapeHtml(location.t("precipitation.unit", { unit }))}</span>`,
    );
  }
  return `${legend.length ? `<div class="legend">${legend.join("")}</div>` : ""}
<div class="scroll" tabindex="0"><ol class="days" style="--days:${days.length}">${days.map(column).join("")}</ol></div>`;
}

export class IdokepDailyCard extends IdokepCard {
  static key = "daily";
  static forecasts = ["daily"];
  static cardSize = 8;
  static gridOptions = { columns: "full", min_columns: 6 };

  static getStubConfig(hass) {
    return { ...super.getStubConfig(hass), days: MAX_DAYS };
  }

  static getConfigForm() {
    return configForm(
      [
        ENTITY_FIELD,
        wholeNumberField("days", 1, MAX_DAYS),
        ...TITLE_FIELDS,
        { name: "hide_phenomena", selector: { boolean: {} } },
        { name: "hide_precipitation", selector: { boolean: {} } },
      ],
      ["entity", "title"],
    );
  }

  checkConfig(config) {
    super.checkConfig(config);
    checkWholeNumber(config, "days", 1, MAX_DAYS);
  }

  content() {
    const forecast = this._forecasts.daily;
    const count = Math.min(forecast?.length ?? 0, this._config.days ?? MAX_DAYS);
    const title = count ? this._title({ count }) : "";
    return `<div class="body">${title}${renderDaily(this.location, forecast, this._config)}</div>`;
  }

  static styles = `
.legend { display: flex; flex-wrap: wrap; gap: 6px 20px; margin-bottom: 12px; font-size: 14px; color: var(--soft); }
.legend span { display: flex; align-items: center; gap: 6px; }
.legend ha-icon, .phenomenon { color: var(--flag); --mdc-icon-size: 20px; }
.swatch { width: 10px; height: 14px; background: var(--rain); border-radius: 2px; }
.scroll { margin: 0 -16px; padding: 0 16px; }
.days { display: flex; min-width: calc(var(--days) * 34px); margin: 0; padding: 0; list-style: none; }
.day { position: relative; flex: 1; text-align: center; }
.hidden { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
.phenomenon { height: 24px; }
.condition { color: var(--soft); --mdc-icon-size: 22px; }
.range { position: relative; height: 150px; margin: 28px 0 30px; }
.range i { position: absolute; left: 50%; width: 10px; min-height: 10px; margin-left: -5px; border-radius: 5px; }
.range b, .range span { position: absolute; left: 0; right: 0; font-size: 14px; line-height: 1; }
.range b { margin-top: -19px; font-weight: 600; }
.range span { margin-top: 13px; color: var(--soft); }
.rain { position: relative; height: 52px; margin-bottom: 8px; padding-top: 16px; border-bottom: 1px solid var(--line); display: flex; flex-direction: column; align-items: center; justify-content: flex-end; }
.rain i { width: 10px; min-height: 2px; background: var(--rain); border-radius: 2px 2px 0 0; order: 2; }
.rain span { font-size: 11px; line-height: 14px; color: var(--soft); }
.date { font-size: 15px; font-weight: 500; line-height: 1.25; }
.weekday { font-size: 12px; line-height: 1.3; color: var(--soft); }
.weekend .date, .weekend .weekday { font-weight: 700; color: var(--ink); }
`;
}
