/** Small helpers for building the markup of the cards. */

const ENTITIES = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };

export const escapeHtml = (value) =>
  String(value ?? "").replace(/[&<>"']/g, (character) => ENTITIES[character]);

export const isNumber = (value) => typeof value === "number" && Number.isFinite(value);

export const degrees = (value) =>
  `${Math.round(value) < 0 ? "−" : ""}${Math.abs(Math.round(value))}°`;

export const icon = (name, classes = "") =>
  `<ha-icon${classes && ` class="${classes}"`} icon="mdi:${name}"></ha-icon>`;

/** Attributes of an element that opens the details of an entity. */
export const opens = (entityId) =>
  entityId ? ` data-entity="${escapeHtml(entityId)}" tabindex="0" role="button"` : "";

export const WEATHER_ICONS = {
  "clear-night": "weather-night",
  cloudy: "weather-cloudy",
  exceptional: "weather-cloudy-alert",
  fog: "weather-fog",
  hail: "weather-hail",
  lightning: "weather-lightning",
  "lightning-rainy": "weather-lightning-rainy",
  partlycloudy: "weather-partly-cloudy",
  pouring: "weather-pouring",
  rainy: "weather-rainy",
  snowy: "weather-snowy",
  "snowy-rainy": "weather-snowy-rainy",
  sunny: "weather-sunny",
  windy: "weather-windy",
  "windy-variant": "weather-windy-variant",
};

export const weatherIcon = (condition) => WEATHER_ICONS[condition] ?? "weather-cloudy";

const parseHex = (color) => [1, 3, 5].map((start) => parseInt(color.slice(start, start + 2), 16));

export const mix = (from, to, ratio) =>
  from.map((value, index) => Math.round(value + (to[index] - value) * ratio));

/** Interpolate the colors of `[position, "#hex", ...]` stops; returns `rgb()` values. */
export function colorsAt(stops, position) {
  const upper = stops.findIndex(([stop]) => position <= stop);
  if (upper === 0) return stops[0].slice(1).map(parseHex);
  if (upper === -1) return stops.at(-1).slice(1).map(parseHex);
  const [from, ...fromColors] = stops[upper - 1];
  const [to, ...toColors] = stops[upper];
  return fromColors.map((color, index) =>
    mix(parseHex(color), parseHex(toColors[index]), (position - from) / (to - from)),
  );
}
