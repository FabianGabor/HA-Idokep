/** Dashboard cards of the Időkép integration; Home Assistant loads this module. */

import { IdokepAlertsCard } from "./alerts.js";
import { IdokepDailyCard } from "./daily.js";
import { pageText } from "./i18n.js";
import { IdokepLocationsCard } from "./locations.js";
import { weatherOf } from "./location.js";
import { IdokepPanoramaCard } from "./panorama.js";
import { IdokepStationsCard } from "./stations.js";
import { IdokepSummaryCard } from "./summary.js";

const DOCUMENTATION = "https://github.com/FabianGabor/HA-Idokep#kártyák";

const isWeather = (entry) => entry.entity_id.startsWith("weather.");
const hasKey = (pattern) => (entry) => pattern.test(entry.translation_key ?? "");
const isForecast = hasKey(/^(short_forecast|(next_)?phenomenon.*)$/);
const isSummary = hasKey(/^(phenomenon_.*|nearest_observation|storm_expected_1h)$/);

/** Configuration for a location when one of the matching entities is picked. */
const locationOf = (matches) => (hass, entry, entity) => (matches(entry) ? { entity } : null);

function stationConfig(hass, entry, entity) {
  // Stations have their own devices.
  if (hass.entities[entity].device_id !== entry.device_id) {
    return { entity, station: entry.device_id };
  }
  return hasKey(/^measured_/)(entry) ? { entity } : null;
}

/** Every card with the configuration that the card picker suggests for an entity. */
const CARDS = [
  [IdokepPanoramaCard, locationOf(isWeather)],
  [IdokepDailyCard, locationOf((entry) => isWeather(entry) || isForecast(entry))],
  [IdokepSummaryCard, locationOf((entry) => isWeather(entry) || isSummary(entry))],
  [IdokepAlertsCard, locationOf(hasKey(/^(alert_.*|weather_alert)$/))],
  [IdokepStationsCard, stationConfig],
  [IdokepLocationsCard, () => null],
];

globalThis.customCards ??= [];
for (const [card, suggest] of CARDS) {
  const type = `idokep-${card.key}-card`;
  // The module can be loaded twice, e.g. after an update without a page reload.
  if (customElements.get(type)) continue;
  customElements.define(type, card);
  globalThis.customCards.push({
    type,
    // Getters, because the language is not known yet when the module loads.
    get name() {
      return pageText(`${card.key}.name`);
    },
    get description() {
      return pageText(`${card.key}.description`);
    },
    preview: true,
    documentationURL: DOCUMENTATION,
    getEntitySuggestion(hass, entityId) {
      const entry = hass.entities?.[entityId];
      if (entry?.platform !== "idokep") return null;
      const weather = weatherOf(hass, entityId);
      const config = weather && suggest(hass, entry, weather);
      return config ? { config: { type: `custom:${type}`, ...config } } : null;
    },
  });
}
