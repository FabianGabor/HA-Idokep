/** Card with the current weather of several locations. */

import { configForm, IdokepCard, TITLE_FIELDS } from "./card.js";
import { degrees, escapeHtml, icon, isNumber, opens, weatherIcon } from "./html.js";
import { pageText } from "./i18n.js";
import { idokepWeatherEntities } from "./location.js";

export function renderPlace(location) {
  const { weather } = location;
  const condition = location.state(weather);
  const temperature = location.attribute(weather, "temperature");
  const alert = location.alert;
  const text = alert?.active ? alert.text : (location.formatted(weather) ?? "");
  const measured = location.formatted(location.sensor("measured_temperature"));
  return `<div class="place"${opens(weather)}>${icon(weatherIcon(condition))}
<b>${isNumber(temperature) ? degrees(temperature) : "–"}</b>
<div><strong>${escapeHtml(location.name)}</strong><span${alert?.active ? ` class="alert ${alert.level ?? ""}"` : ""}>${escapeHtml(text)}</span>${measured === null ? "" : `<span>${escapeHtml(location.t("station.at", { value: measured }))}</span>`}</div></div>`;
}

export class IdokepLocationsCard extends IdokepCard {
  static key = "locations";
  static cardSize = 3;

  static getStubConfig(hass) {
    return { entities: idokepWeatherEntities(hass) };
  }

  static getConfigForm() {
    return configForm(
      [
        {
          name: "entities",
          required: true,
          selector: {
            entity: {
              multiple: true,
              reorder: true,
              filter: { integration: "idokep", domain: "weather" },
            },
          },
        },
        ...TITLE_FIELDS,
      ],
      ["title"],
    );
  }

  checkConfig({ entities }) {
    const valid =
      Array.isArray(entities) &&
      entities.length > 0 &&
      entities.every((id) => typeof id === "string" && id.startsWith("weather."));
    if (!valid) throw new Error(pageText("error.entities"));
  }

  weatherEntities() {
    return this._config.entities;
  }

  content() {
    const places = this._locations.filter((location) => location.stateObj(location.weather));
    return `<div class="body">${this._title()}<div class="places">${places.map(renderPlace).join("")}</div></div>`;
  }

  static styles = `
.places { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 20px; }
.place { display: flex; align-items: center; gap: 12px; }
.place ha-icon { color: var(--accent); --mdc-icon-size: 38px; }
.place b { font-size: 40px; font-weight: 300; line-height: 1; }
.place strong { display: block; font-size: 17px; line-height: 1.3; }
.place span { display: block; font-size: 14px; line-height: 1.35; color: var(--soft); }
.place .alert { width: fit-content; padding: 1px 8px; border-radius: 4px; background: var(--level); color: var(--on-level); }
`;
}
