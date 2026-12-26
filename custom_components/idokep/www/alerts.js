/** Card with the alerts of Időkép: by level and by type. */

import { configForm, ENTITY_FIELD, IdokepCard, TITLE_FIELDS } from "./card.js";
import { escapeHtml, icon, opens } from "./html.js";

const LEVELS = ["yellow", "orange", "red"];
const TYPE_ICONS = {
  thunderstorm: "weather-lightning",
  wind: "weather-windy",
  rain: "weather-pouring",
  freezing_rain: "weather-snowy-rainy",
  blowing_snow: "weather-snowy-heavy",
  snow: "weather-snowy",
  fog: "weather-fog",
  frost: "snowflake-alert",
  heat: "thermometer-high",
};
const MISSING = "–";

function level(location, name) {
  const entity = location.binarySensor(`alert_${name}`);
  const state = location.state(entity);
  const active = state === "on";
  const alerts = active ? (location.attribute(entity, "alerts") ?? []) : [];
  const texts = [...new Set(alerts.map((alert) => alert?.description).filter(Boolean))];
  const value = active
    ? location.t("alert.count", { count: alerts.length || 1 })
    : state && location.t("alert.no");
  return {
    active,
    unknown: state === null,
    html: `<div class="alert ${name}${active ? " active" : ""}"${opens(entity)}>${icon("alert")}<div><strong>${escapeHtml(value ?? MISSING)}</strong><span>${escapeHtml(texts.join(", ") || location.t(`alert.${name}`))}</span></div></div>`,
  };
}

function type(location, name) {
  const entity = location.sensor(`alert_${name}`);
  const state = location.state(entity);
  const active = LEVELS.includes(state);
  const now = LEVELS.includes(location.attribute(entity, "now"));
  const label = location.t(`type.${name}`);
  const text = active ? location.t(now ? "alert.now" : "alert.today", { name: label }) : label;
  return {
    active,
    unknown: state === null,
    html: `<div class="type${active ? ` active ${state}` : ""}"${opens(entity)}>${icon(TYPE_ICONS[name])}<strong>${escapeHtml(location.formatted(entity) ?? MISSING)}</strong><span>${escapeHtml(text)}</span></div>`,
  };
}

export function renderAlerts(location, config) {
  const levels = config.hide_levels ? [] : LEVELS.map((name) => level(location, name));
  const types = config.hide_types
    ? []
    : Object.keys(TYPE_ICONS)
        .filter((name) => location.sensor(`alert_${name}`))
        .map((name) => type(location, name));
  const all = [...levels, ...types];
  const visible = (items) => (config.only_active ? items.filter((item) => item.active) : items);
  const group = (items, className) =>
    visible(items).length
      ? `<div class="${className}">${visible(items)
          .map((item) => item.html)
          .join("")}</div>`
      : "";
  const content = group(levels, "levels") + group(types, "types");
  if (content || !all.length) return content;
  // Never claim that there are no alerts while some of them are unknown.
  const text = location.t(all.some((item) => item.unknown) ? "alert.unknown" : "alert.none");
  return `<div class="empty">${escapeHtml(text)}</div>`;
}

export class IdokepAlertsCard extends IdokepCard {
  static key = "alerts";
  static cardSize = 5;

  static getConfigForm() {
    const toggles = ["hide_levels", "hide_types", "only_active"];
    return configForm(
      [
        ENTITY_FIELD,
        ...TITLE_FIELDS,
        ...toggles.map((name) => ({ name, selector: { boolean: {} } })),
      ],
      ["entity", "title"],
    );
  }

  content() {
    return `<div class="body">${this._title()}${renderAlerts(this.location, this._config)}</div>`;
  }

  static styles = `
.levels { display: grid; grid-template-columns: repeat(auto-fit, minmax(110px, 1fr)); gap: 16px; }
.alert { display: flex; gap: 10px; align-items: flex-start; }
.alert ha-icon { opacity: .4; }
.alert.active ha-icon { color: var(--level); opacity: 1; }
.alert strong, .type strong { display: block; font-size: 18px; line-height: 1.25; }
.alert span, .type span { display: block; margin-top: 2px; font-size: 14px; line-height: 1.35; color: var(--soft); }
.types { display: grid; grid-template-columns: repeat(auto-fill, minmax(100px, 1fr)); gap: 8px; margin: 0 -10px; }
.levels + .types { margin-top: 16px; }
.type { padding: 10px; border-radius: 8px; }
.type ha-icon { color: var(--accent); }
.type strong { margin-top: 6px; }
.type.active { background: var(--level); color: var(--on-level); }
.type.active ha-icon, .type.active span { color: inherit; }
`;
}
