/** Card with the measurements of the weather stations of a location. */

import { configForm, ENTITY_FIELD, IdokepCard, TITLE_FIELDS } from "./card.js";
import { escapeHtml, opens } from "./html.js";
import { weatherOf } from "./location.js";

const MISSING = "–";
/** Translation keys of the sensors of a single station. */
const STATION_KEYS = {
  temperature: "temperature",
  humidity: "station_humidity",
  pressure: "station_pressure",
  wind_bearing: "station_wind_bearing",
  wind_speed: "station_wind_speed",
  wind_gust: "station_wind_gust",
  precipitation_intensity: "station_precipitation_intensity",
  precipitation_24h: "station_precipitation_24h",
};

/**
 * Return a function that finds the entity of a value.
 *
 * With several stations the location has common sensors, which switch to a station
 * with fresh data. With a single one, or a chosen one, its own sensors are used.
 */
function source(location, deviceId) {
  const station = deviceId
    ? location.stations.find((item) => item.deviceId === deviceId)
    : location.stations.length === 1 && location.stations[0];
  if (station) return (key) => station.entities[`sensor.${STATION_KEYS[key]}`];
  return (key) => location.sensor(`measured_${key}`);
}

function compass(location, entity) {
  const bearing = location.state(entity);
  const ticks = Array.from({ length: 24 }, (_, index) => {
    const end = index % 6 ? -42 : -38;
    return `<path d="M0 -46V${end}" transform="rotate(${index * 15})"/>`;
  });
  const needle =
    bearing === null
      ? ""
      : `<path class="needle" transform="rotate(${Number(bearing) + 180})" d="M0 -32L11 22L0 13L-11 22Z"/>`;
  const letter = (name, x, y) => `<text x="${x}" y="${y}">${location.t(`compass.${name}`)}</text>`;
  const label = [location.t("station.wind_bearing"), location.formatted(entity) ?? MISSING];
  return `<svg class="compass" viewBox="-60 -60 120 120" aria-label="${escapeHtml(label.join(": "))}"${opens(entity)}><g class="ticks">${ticks.join("")}</g>${letter("n", 0, -50)}${letter("e", 54, 4)}${letter("s", 0, 58)}${letter("w", -54, 4)}${needle}</svg>`;
}

function stationRow(location, station, shown) {
  const time = station.entities["sensor.station_measured_at"];
  const measuredAt = location.state(time);
  const temperature = location.formatted(station.entities["sensor.temperature"]);
  const text = [
    temperature,
    measuredAt && location.t("station.measured", { time: location.time(measuredAt) }),
  ].filter(Boolean);
  return `<li${opens(time)}><b>${escapeHtml(station.name)}</b><span>${escapeHtml(text.join(", ") || location.t("station.stale"))}</span>${shown ? `<em>${escapeHtml(location.t("station.shown"))}</em>` : ""}</li>`;
}

export function renderStations(location, config) {
  if (!location.stations.length) {
    return `<div class="empty">${escapeHtml(location.t("station.none"))}</div>`;
  }
  if (config.station && !location.stations.some((item) => item.deviceId === config.station)) {
    return `<ha-alert alert-type="warning">${escapeHtml(location.t("station.not_found"))}</ha-alert>`;
  }
  const entityOf = source(location, config.station);
  const measure = (key) => {
    const entity = entityOf(key);
    const { value, unit } = location.measurement(entity) ?? { value: MISSING, unit: "" };
    return `<div class="value"${opens(entity)}><strong>${escapeHtml(value)}${unit && ` <small>${escapeHtml(unit)}</small>`}</strong><span>${escapeHtml(location.t(`station.${key}`))}</span></div>`;
  };
  const temperature = entityOf("temperature");
  const degrees = location.measurement(temperature);
  const main = `<div class="temperature" aria-label="${escapeHtml(location.formatted(temperature) ?? MISSING)}"${opens(temperature)}>${escapeHtml(degrees?.value ?? MISSING)}${degrees ? "<sup>°</sup>" : ""}</div>`;

  const active = location.attribute(temperature, "station");
  const isShown = (station) =>
    config.station ? station.deviceId === config.station : station.title === active;
  const list =
    config.hide_stations || location.stations.length < 2
      ? ""
      : `<ul>${location.stations.map((station) => stationRow(location, station, isShown(station))).join("")}</ul>`;
  return `<div class="measurements">${main}
<div>${measure("humidity")}${measure("pressure")}</div>
<div class="wind">${compass(location, entityOf("wind_bearing"))}<div>${measure("wind_speed")}${measure("wind_gust")}</div></div>
<div>${measure("precipitation_intensity")}${measure("precipitation_24h")}</div></div>${list}`;
}

export class IdokepStationsCard extends IdokepCard {
  static key = "stations";
  static cardSize = 5;

  static getStubConfig(hass) {
    // Prefer a location that has a station.
    const station = Object.values(hass.entities ?? {}).find(
      (entry) => entry.platform === "idokep" && entry.translation_key === "station_measured_at",
    );
    const entity = station && weatherOf(hass, station.entity_id);
    return entity ? { entity } : super.getStubConfig(hass);
  }

  static getConfigForm() {
    return configForm(
      [
        ENTITY_FIELD,
        {
          name: "station",
          selector: { device: { filter: { integration: "idokep", model: "Weather station" } } },
        },
        ...TITLE_FIELDS,
        { name: "hide_stations", selector: { boolean: {} } },
      ],
      ["entity", "station", "title"],
    );
  }

  content() {
    return `<div class="body">${this._title()}${renderStations(this.location, this._config)}</div>`;
  }

  static styles = `
.measurements { display: grid; grid-template-columns: repeat(4, auto); justify-content: space-between; gap: 24px; align-items: center; }
.temperature { width: max-content; font-size: 84px; font-weight: 300; line-height: 1; letter-spacing: -.03em; }
.temperature sup { font-size: .55em; line-height: 0; }
.value + .value { margin-top: 14px; }
.value strong { display: block; font-size: 20px; line-height: 1.25; }
.value small { font-size: .7em; font-weight: 500; }
.value span { display: block; font-size: 14px; line-height: 1.35; color: var(--soft); }
.wind { display: flex; align-items: center; gap: 18px; }
.compass { flex: none; width: 120px; height: 120px; }
.ticks path { stroke: var(--soft); stroke-width: 1.2; }
.compass text { font-size: 11px; font-weight: 600; text-anchor: middle; fill: var(--ink); }
.needle { fill: var(--accent); }
ul { list-style: none; margin: 18px 0 0; padding: 0; font-size: 14px; }
li { display: flex; flex-wrap: wrap; gap: 2px 16px; padding: 8px 0; border-top: 1px solid var(--line); line-height: 1.4; }
li b { min-width: 10em; font-weight: 600; }
li span { color: var(--soft); }
li em { font-style: normal; color: var(--accent); font-weight: 600; }
@container (max-width: 760px) { .measurements { grid-template-columns: 1fr 1fr; justify-content: stretch; } }
@container (max-width: 560px) { .temperature { font-size: 64px; } .wind { grid-column: 1 / -1; order: 1; } }
`;
}
