/** Card with the most important facts of today. */

import { configForm, ENTITY_FIELD, IdokepCard, TITLE_FIELDS } from "./card.js";
import { escapeHtml, icon, isNumber, opens } from "./html.js";
import { pageText } from "./i18n.js";

const MISSING = "–";
const capitalize = (text) => text && text[0].toUpperCase() + text.slice(1);

const phenomenon = (key) => (location) => {
  const entity = location.sensor(key);
  return { entity, value: location.formatted(entity), label: location.t(`item.${key}`) };
};

const ITEMS = {
  precipitation: (location) => {
    const amount = location.attribute(location.weather, "precipitation");
    return {
      entity: location.weather,
      // The attribute is always in mm, whatever the unit of the forecast is.
      value: isNumber(amount) ? `${location.number(amount)} mm` : null,
      label: location.t("item.precipitation"),
    };
  },
  phenomenon_today: phenomenon("phenomenon_today"),
  phenomenon_tomorrow: phenomenon("phenomenon_tomorrow"),
  observation: (location) => {
    const entity = location.sensor("nearest_observation");
    const attribute = (name) => location.attribute(entity, name);
    const place = attribute("place");
    if (!place) return { entity, value: null, label: location.t("observation.none") };
    const temperature = attribute("temperature");
    return {
      entity,
      value: capitalize(attribute("description")) || location.formatted(entity),
      label: [
        place,
        isNumber(attribute("distance")) && `${location.number(attribute("distance"))}\u00a0km`,
        isNumber(temperature) && `${location.number(temperature)} °C`,
      ]
        .filter(Boolean)
        .join(", "),
    };
  },
  storm: (location) => {
    const entity = location.binarySensor("storm_expected_1h");
    const state = location.state(entity);
    return {
      entity,
      icon: "weather-lightning",
      active: state === "on",
      value: state && location.t(state === "on" ? "storm.on" : "storm.off"),
      label: location.t("item.storm"),
    };
  },
};
export const SUMMARY_ITEMS = Object.keys(ITEMS);

export function renderSummary(location, config) {
  const names = config.items?.length ? config.items : SUMMARY_ITEMS;
  const items = names.map((name) => {
    const item = ITEMS[name](location);
    return `<div class="fact${item.active ? " active" : ""}"${opens(item.entity)}>${item.icon ? icon(item.icon) : ""}<div><strong>${escapeHtml(item.value ?? MISSING)}</strong><span>${escapeHtml(item.label)}</span></div></div>`;
  });
  return `<div class="facts">${items.join("")}</div>`;
}

export class IdokepSummaryCard extends IdokepCard {
  static key = "summary";
  static cardSize = 3;

  static getStubConfig(hass) {
    return { ...super.getStubConfig(hass), items: [...SUMMARY_ITEMS] };
  }

  static getConfigForm() {
    const options = SUMMARY_ITEMS.map((value) => ({
      value,
      label: capitalize(pageText(value === "storm" ? "option.storm" : `item.${value}`)),
    }));
    return configForm(
      [
        ENTITY_FIELD,
        ...TITLE_FIELDS,
        { name: "items", selector: { select: { multiple: true, mode: "list", options } } },
      ],
      ["entity", "title", "items"],
    );
  }

  checkConfig(config) {
    super.checkConfig(config);
    if (config.items === undefined) return;
    const unknown = [config.items].flat().find((name) => !SUMMARY_ITEMS.includes(name));
    if (!Array.isArray(config.items) || unknown !== undefined) {
      throw new Error(pageText("error.items", { value: unknown ?? config.items }));
    }
  }

  content() {
    return `<div class="body">${this._title()}${renderSummary(this.location, this._config)}</div>`;
  }

  static styles = `
.facts { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 20px; }
.fact { display: flex; gap: 10px; align-items: flex-start; }
.fact ha-icon { color: var(--rain); opacity: .5; }
.fact.active ha-icon { opacity: 1; }
.fact strong { display: block; font-size: 20px; line-height: 1.25; }
.fact span { display: block; margin-top: 2px; font-size: 14px; line-height: 1.35; color: var(--soft); }
`;
}
