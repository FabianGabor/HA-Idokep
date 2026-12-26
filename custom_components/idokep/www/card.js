/** Base class of the cards: configuration, updates, forecasts and interaction. */

import { escapeHtml } from "./html.js";
import { pageText } from "./i18n.js";
import { idokepWeatherEntities, Location } from "./location.js";
import { BASE_STYLES } from "./styles.js";

/** Parts of `hass` that change how everything is shown. */
const GLOBAL_KEYS = ["entities", "devices", "locale", "localize", "formatEntityState", "config"];

const isWeather = (value) => typeof value === "string" && value.startsWith("weather.");

export function checkWholeNumber(config, name, min, max) {
  const value = config[name];
  if (value === undefined) return;
  if (!Number.isInteger(value) || value < min || value > max) {
    throw new Error(pageText("error.number", { name, min, max }));
  }
}

export const ENTITY_FIELD = {
  name: "entity",
  required: true,
  selector: { entity: { filter: { integration: "idokep", domain: "weather" } } },
};

export const TITLE_FIELDS = [
  { name: "title", selector: { text: {} } },
  { name: "hide_title", selector: { boolean: {} } },
];

export const wholeNumberField = (name, min, max) => ({
  name,
  selector: { number: { min, max, step: 1, mode: "box" } },
});

/** Describe the visual editor that Home Assistant builds for a card. */
export function configForm(schema, helpers = []) {
  return {
    schema,
    computeLabel: ({ name }) => pageText(`form.${name}`),
    computeHelper: ({ name }) => (helpers.includes(name) ? pageText(`helper.${name}`) : undefined),
  };
}

/** End a subscription. It may be gone already, for example after a restart. */
async function end(stop) {
  try {
    await stop?.();
  } catch {
    // Nothing is left to end.
  }
}

export class IdokepCard extends HTMLElement {
  /** Key of the card in the translations. */
  static key = "";
  static styles = "";
  /** Forecasts to subscribe to: "hourly" and/or "daily". */
  static forecasts = [];
  static cardSize = 4;
  static gridOptions = { columns: 12, min_columns: 6 };

  static getStubConfig(hass) {
    return { entity: idokepWeatherEntities(hass)[0] ?? "" };
  }

  _locations = [];
  _forecasts = {};
  _subscriptions = new Map();

  /** The content of the card, as HTML. */
  content() {
    return "";
  }

  /** Throw an error for a configuration that can't be shown. */
  checkConfig(config) {
    if (!isWeather(config.entity)) throw new Error(pageText("error.entity"));
  }

  weatherEntities() {
    return [this._config.entity];
  }

  setConfig(config) {
    this.checkConfig(config);
    if (this._config?.entity !== config.entity) this._forecasts = {};
    this._config = config;
    this._locations = [];
    this._update();
  }

  set hass(hass) {
    const old = this._hass;
    this._hass = hass;
    if (!this._config) return;
    if (!old || !this._locations.length || GLOBAL_KEYS.some((key) => old[key] !== hass[key])) {
      this._locations = [];
      this._update();
      return;
    }
    for (const location of this._locations) location.update(hass);
    const changed = this._watched.some((id) => old.states[id] !== hass.states[id]);
    if (changed) this._update();
  }

  get hass() {
    return this._hass;
  }

  /** Home Assistant tells the kind of view here; sections set the height of the card. */
  set layout(layout) {
    this.toggleAttribute("in-grid", layout === "grid");
  }

  get location() {
    return this._locations[0];
  }

  getCardSize() {
    return this.constructor.cardSize;
  }

  getGridOptions() {
    return { ...this.constructor.gridOptions };
  }

  connectedCallback() {
    this._update();
  }

  disconnectedCallback() {
    for (const key of [...this._subscriptions.keys()]) this._unsubscribe(key);
  }

  _update() {
    if (!this._hass || !this._config) return;
    if (!this._locations.length) {
      this._locations = this.weatherEntities().map((id) => new Location(this._hass, id));
      this._watched = this._locations.flatMap((location) => location.entityIds);
    }
    this._subscribe();
    this._render();
  }

  _subscribe() {
    const wanted = new Set();
    if (this.isConnected) {
      for (const type of this.constructor.forecasts) {
        for (const id of this.weatherEntities()) {
          // Reloading the integration ends the subscription without a word, but the
          // entity is unavailable meanwhile. So subscribe again when it is back.
          const state = this._hass.states[id]?.state;
          if (state && state !== "unavailable") wanted.add(`${type} ${id}`);
        }
      }
    }
    for (const key of [...this._subscriptions.keys()]) {
      if (!wanted.has(key)) this._unsubscribe(key);
    }
    for (const key of wanted) {
      const current = this._subscriptions.get(key);
      const [type, id] = key.split(" ");
      // A refused subscription is tried again when the entity changes.
      if (current && !(current.failed && current.stateObj !== this._hass.states[id])) continue;
      this._startSubscription(key, type, id);
    }
  }

  async _startSubscription(key, type, id) {
    const subscription = { failed: false, stateObj: this._hass.states[id] };
    this._subscriptions.set(key, subscription);
    const active = () => this._subscriptions.get(key) === subscription;
    try {
      const stop = await this._hass.connection.subscribeMessage(
        (message) => {
          if (!active()) return;
          this._forecasts[type] = message.forecast ?? [];
          this._render();
        },
        { type: "weather/subscribe_forecast", forecast_type: type, entity_id: id },
      );
      if (active()) subscription.stop = stop;
      else end(stop);
    } catch {
      subscription.failed = true;
    }
  }

  _unsubscribe(key) {
    end(this._subscriptions.get(key)?.stop);
    this._subscriptions.delete(key);
  }

  _title(values) {
    const { title, hide_title: hidden } = this._config;
    if (hidden) return "";
    const text = title || this.location.t(`${this.constructor.key}.title`, values);
    return `<h2>${escapeHtml(text)}</h2>`;
  }

  _html() {
    const missing = this.weatherEntities().filter((id) => !this._hass.states[id]);
    const warnings = missing.map((entity) => {
      const text = this.location.t("error.not_found", { entity });
      return `<ha-alert alert-type="warning">${escapeHtml(text)}</ha-alert>`;
    });
    const nothingLeft = missing.length === this.weatherEntities().length;
    return warnings.join("") + (nothingLeft ? "" : this.content());
  }

  _render() {
    if (!this._hass || !this._locations.length) return;
    if (!this.shadowRoot) this._createRoot();
    const html = this._html();
    if (html === this._rendered) return;
    this._rendered = html;
    this._replaceContent(html);
  }

  _createRoot() {
    const root = this.attachShadow({ mode: "open" });
    root.innerHTML = `<style>${BASE_STYLES}${this.constructor.styles}</style><ha-card></ha-card>`;
    this._card = root.querySelector("ha-card");
    root.addEventListener("click", (event) => this._open(event));
    root.addEventListener("keydown", (event) => {
      if (event.key !== "Enter" && event.key !== " ") return;
      if (this._open(event)) event.preventDefault();
    });
  }

  /** Replace the markup but keep the scroll position and the focus. */
  _replaceContent(html) {
    const scrolled = this._card.querySelector(".scroll")?.scrollLeft ?? 0;
    const focusable = () => [...this._card.querySelectorAll("[tabindex]")];
    const focused = focusable().indexOf(this.shadowRoot.activeElement);
    this._card.innerHTML = html;
    const scroller = this._card.querySelector(".scroll");
    if (scroller) scroller.scrollLeft = scrolled;
    if (focused >= 0) focusable()[focused]?.focus({ preventScroll: true });
  }

  _open(event) {
    const target = event.composedPath().find((node) => node.dataset?.entity);
    if (!target) return false;
    this.dispatchEvent(
      new CustomEvent("hass-more-info", {
        detail: { entityId: target.dataset.entity },
        bubbles: true,
        composed: true,
      }),
    );
    return true;
  }
}
