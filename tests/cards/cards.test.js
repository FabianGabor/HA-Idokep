import assert from "node:assert/strict";
import { beforeEach, test } from "node:test";

import { connect, disconnect, dispatchFrom, markup } from "./dom.js";
import { createHass, daily, hourly, NOW, WEATHER, withState } from "./hass.js";

const WWW = "../../custom_components/idokep/www";
const { colorsAt, degrees, escapeHtml } = await import(`${WWW}/html.js`);
const { STRINGS, translate } = await import(`${WWW}/i18n.js`);
const { Location, weatherOf } = await import(`${WWW}/location.js`);
const { renderAlerts } = await import(`${WWW}/alerts.js`);
const { renderDaily } = await import(`${WWW}/daily.js`);
const { renderPanorama } = await import(`${WWW}/panorama.js`);
const { renderStations } = await import(`${WWW}/stations.js`);
const { renderSummary } = await import(`${WWW}/summary.js`);
await import(`${WWW}/idokep-cards.js`);

const TYPES = ["panorama", "daily", "summary", "alerts", "stations", "locations"].map(
  (key) => `idokep-${key}-card`,
);
const entryOf = (type) => globalThis.customCards.find((card) => card.type === type);
const settle = () => new Promise((resolve) => setImmediate(resolve));
const count = (html, text) => html.split(text).length - 1;

function create(type, config, hass = createHass()) {
  const card = new (customElements.get(type))();
  card.setConfig({ type: `custom:${type}`, ...config });
  card.hass = hass;
  connect(card);
  return card;
}

beforeEach(() => {
  document.documentElement.lang = "hu";
});

// Helpers

test("texts have the same keys and placeholders in both languages", () => {
  const placeholders = (text) => (text.match(/\{\w+\}/g) ?? []).sort();
  assert.deepEqual(Object.keys(STRINGS.hu), Object.keys(STRINGS.en));
  for (const key of Object.keys(STRINGS.hu)) {
    assert.deepEqual(placeholders(STRINGS.hu[key]), placeholders(STRINGS.en[key]), key);
  }
});

test("other languages fall back to English, unknown keys to the key", () => {
  assert.equal(translate("de", "sunrise"), "Sunrise");
  assert.equal(translate(undefined, "sunrise"), "Sunrise");
  assert.equal(translate("hu", "nope"), "nope");
  assert.equal(translate("hu", "daily.title", {}), "A következő {count} nap");
});

test("markup is escaped and negative zero has no sign", () => {
  assert.equal(escapeHtml(`<a href="x">'&`), "&lt;a href=&quot;x&quot;&gt;&#39;&amp;");
  assert.equal(escapeHtml(null), "");
  assert.equal(degrees(-0.4), "0°");
  assert.equal(degrees(-3), "−3°");
});

test("colors stay inside the scale", () => {
  const stops = [
    [0, "#000000"],
    [10, "#0a0a0a"],
  ];
  assert.deepEqual(colorsAt(stops, -5), [[0, 0, 0]]);
  assert.deepEqual(colorsAt(stops, 5), [[5, 5, 5]]);
  assert.deepEqual(colorsAt(stops, 50), [[10, 10, 10]]);
});

// Finding entities

test("entities are found by translation key, whatever their ID is", () => {
  const location = new Location(createHass(), WEATHER);
  assert.equal(location.sensor("sunrise"), "sensor.a1");
  assert.equal(location.binarySensor("weather_alert"), "binary_sensor.b2");
  assert.equal(location.name, "Budapest");
});

test("a renamed device gives the name of the location", () => {
  const hass = createHass();
  hass.devices.place.name_by_user = "Otthon";
  assert.equal(new Location(hass, WEATHER).name, "Otthon");
});

test("an entity without a device still has a name", () => {
  const hass = createHass();
  hass.states["weather.x"] = { state: "sunny", attributes: { friendly_name: "Időkép X" } };
  const location = new Location(hass, "weather.x");
  assert.equal(location.name, "X");
  assert.deepEqual(location.stations, []);
  assert.equal(location.alert, null);
});

test("stations belong to the location of their config entry", () => {
  const hass = createHass({ stations: 2 });
  hass.devices.foreign = { name: "Időkép Pécs (x)", config_entries: ["second"] };
  hass.entities["sensor.f"] = {
    entity_id: "sensor.f",
    device_id: "foreign",
    platform: "idokep",
    translation_key: "station_measured_at",
  };
  const { stations } = new Location(hass, WEATHER);
  assert.deepEqual(
    stations.map(({ name }) => name),
    ["Hely 1", "Hely 2"],
  );
  assert.equal(weatherOf(hass, "sensor.s1_t"), WEATHER);
  assert.equal(weatherOf(hass, "sensor.f"), undefined);
  assert.equal(weatherOf(hass, "sensor.unknown"), undefined);
});

test("times follow the time zone and the format of the profile", () => {
  const hass = createHass();
  const time = "2026-12-18T16:30:00Z";
  assert.equal(new Location(hass, WEATHER).time(time), "17:30");
  assert.equal(new Location(hass, WEATHER).hour(time), 17);
  hass.locale = { language: "en", time_zone: "server", time_format: "12" };
  assert.match(new Location(hass, WEATHER).time(time), /^5:30\sPM$/);
});

test("midnight is hour 0", () => {
  assert.equal(new Location(createHass(), WEATHER).hour("2026-12-18T23:00:00Z"), 0);
});

// Panorama

const panorama = (hass, forecast, config = {}) =>
  renderPanorama(new Location(hass, WEATHER), forecast, config, NOW);

test("panorama has a column for every hour and labels every third", () => {
  const html = panorama(createHass(), hourly());
  assert.equal(count(html, '<div class="hour'), 36 + 1); // and the container
  assert.equal(count(html, "labelled"), 12);
  assert.ok(html.includes("péntek 17:00, 3°"));
  assert.ok(html.includes("Szélsebesség 12 km/h"));
  assert.ok(html.includes("szombat"));
  assert.ok(!/NaN|undefined|null/.test(html));
});

test("panorama labels the sunrise and the sunset of the sensors", () => {
  let hass = createHass();
  assert.ok(!panorama(hass, hourly()).includes("sun-label"), "both are in the past");
  hass = withState(hass, "sensor.a1", "2026-12-19T06:27:00+00:00");
  hass = withState(hass, "sensor.a2", "2026-12-19T14:55:00+00:00");
  const html = panorama(hass, hourly());
  assert.ok(html.includes("Napkelte 7:27") || html.includes("Napkelte 07:27"));
  assert.ok(html.includes("Napnyugta 15:55"));
});

test("panorama shows the moon only in a clear night", () => {
  assert.ok(!panorama(createHass(), hourly()).includes('class="moon"'));
  const clear = hourly(36, () => ({ condition: "clear-night" }));
  assert.equal(count(panorama(createHass(), clear), 'class="moon"'), 2);
});

test("panorama draws a bar for the chance of precipitation", () => {
  const html = panorama(
    createHass(),
    hourly(12, (i) => ({ precipitation_probability: [0, 4, 50][i % 3], precipitation: i })),
  );
  assert.equal(count(html, 'class="chance" style="height:31px"'), 4);
  assert.ok(html.includes("Csapadék esélye 50%"));
  assert.ok(html.includes("11 mm"));
});

test("panorama is the same at every render", () => {
  const snow = hourly(36, () => ({ condition: "snowy" }));
  assert.equal(panorama(createHass(), snow), panorama(createHass(), snow));
});

test("panorama leaves out past hours and respects the number of hours", () => {
  const old = hourly(40).map((hour) => ({
    ...hour,
    datetime: new Date(Date.parse(hour.datetime) - 3 * 36e5).toISOString(),
  }));
  const html = panorama(createHass(), old, { hours: 12 });
  assert.equal(count(html, 'aria-label="péntek') + count(html, 'aria-label="szombat'), 12);
  assert.ok(!html.includes("péntek 16:00"));
  assert.ok(html.includes("péntek 17:00"));
});

for (const forecast of [undefined, [], hourly(1)]) {
  test(`panorama shows the current weather with ${forecast?.length ?? "no"} forecast hours`, () => {
    const html = panorama(createHass(), forecast);
    assert.ok(html.includes("waiting"));
    assert.ok(html.includes("Budapest"));
    assert.ok(html.includes("2<sup>°</sup>"));
  });
}

test("panorama draws rain, snow, fog and lightning only when they are forecast", () => {
  const plain = panorama(createHass(), hourly());
  for (const part of ["rainfall", "bolt", 'class="fog"']) assert.ok(!plain.includes(part), part);
  const wild = panorama(
    createHass(),
    hourly(36, (i) => ({ condition: ["lightning-rainy", "fog", "snowy"][Math.floor(i / 12)] })),
  );
  for (const part of ["rainfall", "bolt", 'class="fog"']) assert.ok(wild.includes(part), part);
  assert.ok(count(wild, "--size") > count(plain, "--size"));
});

test("panorama copes with missing values", () => {
  let hass = createHass();
  for (const id of ["sensor.a1", "sensor.a2", "sensor.a3"]) {
    hass = withState(hass, id, "unavailable");
  }
  hass = withState(hass, WEATHER, "unavailable", { temperature: undefined });
  const bare = hourly(20).map(({ datetime }) => ({ datetime, condition: null }));
  const html = panorama(hass, bare);
  assert.ok(!html.includes('class="land"'));
  assert.ok(!html.includes('class="sun"'));
  assert.ok(!html.includes("wind-unit"));
  assert.ok(!/NaN|undefined|null/.test(html));
});

test("panorama escapes the texts of Időkép", () => {
  const hass = withState(createHass(), "sensor.a3", "<img src=x>");
  const html = panorama(
    hass,
    hourly(36, () => ({ wind_description: "<b>szél</b>" })),
  );
  assert.ok(!html.includes("<img"));
  assert.ok(!html.includes("<b>szél"));
});

test("panorama shows the most severe alert", () => {
  const yellow = { level: "yellow", description: "Köd" };
  let hass = withState(createHass(), "binary_sensor.b2", "on", { alerts: [yellow] });
  assert.match(panorama(hass, hourly()), /class="alert yellow".*Köd/s);
  hass = withState(hass, "binary_sensor.b2", "on", { alerts: [yellow, { level: "red" }] });
  assert.match(panorama(hass, hourly()), /class="alert red".*Piros figyelmeztetés/s);
});

test("an alert without details is still an alert", () => {
  const html = panorama(withState(createHass(), "binary_sensor.b2", "on"), hourly());
  assert.match(html, /class="alert ".*mdi:alert".*Figyelmeztetés érvényben/s);
  assert.ok(!html.includes("Nincs figyelmeztetés"));
});

test("unknown alerts are not shown as no alerts", () => {
  const hass = withState(createHass(), "binary_sensor.b2", "unavailable");
  const html = panorama(hass, hourly());
  assert.ok(html.includes("A figyelmeztetések most nem elérhetők"));
  assert.ok(!html.includes("Nincs figyelmeztetés"));
});

// Daily forecast

const days = (forecast, config = {}, hass = createHass()) =>
  renderDaily(new Location(hass, WEATHER), forecast, config);

test("daily forecast shows temperatures, precipitation and phenomena", () => {
  const html = days(daily(30, (i) => (i === 1 ? { precipitation: 2.5 } : {})));
  assert.equal(count(html, '<li class="day'), 30);
  assert.equal(count(html, "<span>2,5</span>"), 1);
  assert.ok(html.includes("Csapadék, mm"));
  assert.equal(count(html, "mdi:weather-fog"), 2); // the day and the legend
  assert.ok(html.includes("−1°"));
});

test("daily forecast can be shorter and simpler", () => {
  const html = days(daily(), { days: 5, hide_phenomena: true, hide_precipitation: true });
  assert.equal(count(html, '<li class="day'), 5);
  for (const part of ["legend", "phenomenon", 'class="rain"']) assert.ok(!html.includes(part));
});

test("daily forecast copes with missing temperatures", () => {
  assert.ok(!days(daily(3, () => ({ templow: undefined }))).includes("NaN"));
  assert.ok(!days(daily(3, () => ({ temperature: null, templow: null }))).includes("NaN"));
  assert.ok(!days(daily(3, () => ({ temperature: null, templow: null }))).includes("Infinity"));
  assert.ok(days([]).includes("Az előrejelzés most nem elérhető"));
});

test("small amounts in inches are readable", () => {
  const hass = withState(createHass(), WEATHER, "cloudy", { precipitation_unit: "in" });
  const html = days(
    daily(1, () => ({ precipitation: 0.04 })),
    {},
    hass,
  );
  assert.ok(html.includes("<span>0,04</span>"));
  assert.ok(html.includes("height:25%"));
});

test("the color of a temperature does not depend on its unit", () => {
  const fahrenheit = withState(createHass(), WEATHER, "cloudy", { temperature_unit: "°F" });
  const color = (html) => html.match(/linear-gradient\((rgb\([^)]*\))/)[1];
  assert.equal(
    color(
      days(
        daily(1, () => ({ temperature: 50, templow: 50 })),
        {},
        fahrenheit,
      ),
    ),
    color(days(daily(1, () => ({ temperature: 10, templow: 10 })))),
  );
});

// Summary

test("summary shows the chosen facts in the chosen order", () => {
  const location = new Location(createHass(), WEATHER);
  const all = renderSummary(location, {});
  for (const text of ["1,5 mm", "Köd", "Nincs", "Borult", "Zugló, 3,2\u00a0km, 1,5 °C"]) {
    assert.ok(all.includes(text), text);
  }
  assert.ok(all.includes("Nem lesz vihar"));
  assert.equal(renderSummary(location, { items: [] }), all);
  const some = renderSummary(location, { items: ["storm", "precipitation"] });
  assert.equal(count(some, 'class="fact'), 2 + 1); // and the container
  assert.ok(some.indexOf("vihar") < some.indexOf("mm"));
});

test("summary shows a dash for what is not known", () => {
  let hass = withState(createHass(), "binary_sensor.b1", "unavailable");
  hass = withState(hass, WEATHER, "cloudy", { precipitation: null });
  hass = withState(hass, "sensor.a7", "unknown", { place: undefined });
  const html = renderSummary(new Location(hass, WEATHER), {});
  assert.equal(count(html, "<strong>–</strong>"), 3);
  assert.ok(html.includes("nincs közeli észlelés"));
  assert.ok(!html.includes("Nem lesz vihar"));
});

// Alerts

const alerts = (hass, config = {}) => renderAlerts(new Location(hass, WEATHER), config);

test("alerts show every level and type", () => {
  let hass = withState(createHass(), "binary_sensor.level_yellow", "on", {
    alerts: [{ description: "Sűrű köd" }, { description: "Sűrű köd" }],
  });
  hass = withState(hass, "sensor.type_fog", "yellow", { now: "none", today: "yellow" });
  hass = withState(hass, "sensor.type_wind", "red", { now: "red", today: "red" });
  const html = alerts(hass);
  assert.equal(count(html, 'class="alert '), 3);
  assert.equal(count(html, 'class="type'), 9 + 1); // and the container
  assert.equal(count(html, "Sűrű köd"), 1);
  assert.ok(html.includes("2 érvényben"));
  assert.ok(html.includes("köd, a mai napra"));
  assert.ok(html.includes("szél, most"));
  const active = alerts(hass, { only_active: true });
  assert.equal(count(active, 'class="alert '), 1);
  assert.equal(count(active, "type active"), 2);
});

test("only active alerts: a hidden or disabled alert is never reported as none", () => {
  const red = { alerts: [{ level: "red", description: "Piros <szél>" }] };
  let hass = withState(createHass(), "binary_sensor.b2", "on", red);
  hass = withState(hass, "binary_sensor.level_red", "on", red);
  const hiddenLevels = { hide_levels: true, only_active: true };
  assert.equal(alerts(hass, hiddenLevels), '<div class="empty">Piros &lt;szél&gt;</div>');

  // The level is known only from its own sensor.
  hass = withState(createHass(), "binary_sensor.level_red", "on", red);
  assert.match(alerts(hass, hiddenLevels), /Piros &lt;szél&gt;/);

  // The type is known, but the levels are not active yet.
  hass = withState(createHass(), "sensor.type_wind", "red", { now: "red" });
  const html = alerts(hass, { hide_types: true, only_active: true });
  assert.match(html, /^<div class="empty">.+, most<\/div>$/);

  // The sensor of the active level is disabled.
  hass = withState(createHass(), "binary_sensor.b2", "on", red);
  delete hass.entities["binary_sensor.level_red"];
  delete hass.states["binary_sensor.level_red"];
  assert.match(alerts(hass, { only_active: true }), /Piros &lt;szél&gt;/);
});

test("only active alerts: the overall sensor stands in for disabled level sensors", () => {
  const hass = createHass();
  for (const level of ["yellow", "orange", "red"]) {
    delete hass.entities[`binary_sensor.level_${level}`];
    delete hass.states[`binary_sensor.level_${level}`];
  }
  assert.match(alerts(hass, { only_active: true }), /Nincs figyelmeztetés érvényben/);
  const unknown = withState(hass, "binary_sensor.b2", "unavailable");
  assert.match(alerts(unknown, { only_active: true }), /most nem elérhetők/);
});

test("only active alerts: none and unknown are told apart", () => {
  const config = { only_active: true };
  assert.ok(alerts(createHass(), config).includes("Nincs figyelmeztetés érvényben"));
  const unknown = withState(createHass(), "sensor.type_fog", "unavailable");
  assert.ok(alerts(unknown, config).includes("most nem elérhetők"));
});

test("levels and types can be hidden", () => {
  assert.ok(!alerts(createHass(), { hide_levels: true }).includes('class="alert '));
  assert.ok(!alerts(createHass(), { hide_types: true }).includes('class="type'));
  assert.equal(alerts(createHass(), { hide_types: true, hide_levels: true }), "");
});

// Stations

const measured = (stations, config = {}) =>
  renderStations(new Location(createHass({ stations }), WEATHER), config);

test("a location without a station says so", () => {
  assert.ok(measured(0).includes("nincs időjárás-állomás"));
});

test("a single station shows its own sensors", () => {
  const html = measured(1);
  assert.ok(html.includes("1,5<sup>°</sup>"));
  assert.ok(html.includes("80 <small>%</small>"));
  assert.ok(!html.includes("<ul>"));
  assert.ok(!html.includes("needle"));
});

test("several stations show the common sensors and the source", () => {
  const html = measured(2);
  assert.ok(html.includes("2,5<sup>°</sup>"));
  assert.ok(html.includes('transform="rotate(270)"'));
  assert.equal(count(html, "ezt mutatja"), 1);
  assert.match(html, /Hely 2<\/b>.*ezt mutatja/);
  assert.ok(html.includes("Mérve: 17:20"));
  assert.ok(!html.includes("user1"), "user names are private");
  assert.ok(!measured(2, { hide_stations: true }).includes("<ul>"));
});

test("a chosen station is shown even if another one is preferred", () => {
  const html = measured(2, { station: "station1" });
  assert.ok(html.includes("1,5<sup>°</sup>"));
  assert.match(html, /Hely 1<\/b>.*ezt mutatja.*Hely 2/);
});

test("a removed station gives a warning, not the values of another one", () => {
  const html = measured(1, { station: "removed" });
  assert.ok(!html.includes("1,5"));
  assert.match(html, /^<ha-alert.*már törölték/);
});

test("stale stations have no old value", () => {
  let hass = createHass({ stations: 2 });
  for (const id of ["sensor.s1_t", "sensor.s1_m"]) hass = withState(hass, id, "unavailable");
  const html = renderStations(new Location(hass, WEATHER), {});
  assert.match(html, /Hely 1<\/b><span>nincs friss mérés/);
});

// Registration and configuration

test("every card is offered in the card picker, in the language of the page", () => {
  assert.deepEqual(
    globalThis.customCards.map(({ type }) => type),
    TYPES,
  );
  assert.equal(entryOf(TYPES[0]).name, "Időkép panoráma");
  document.documentElement.lang = "en";
  assert.equal(entryOf(TYPES[0]).name, "Időkép panorama");
});

test("loading the module again does not register the cards twice", async () => {
  await import(`${WWW}/idokep-cards.js?again`);
  assert.equal(globalThis.customCards.length, TYPES.length);
});

for (const type of TYPES) {
  test(`${type}: the default configuration is valid and the form is translated`, () => {
    const Card = customElements.get(type);
    const card = new Card();
    card.setConfig(Card.getStubConfig(createHass({ stations: 1 })));
    assert.ok(card.getCardSize() > 0);
    assert.ok(card.getGridOptions().columns);
    const { schema, computeLabel, computeHelper } = Card.getConfigForm();
    for (const field of schema) {
      assert.ok(!computeLabel(field).startsWith("form."), field.name);
      assert.ok(!computeHelper(field)?.startsWith("helper."), field.name);
    }
  });

  test(`${type}: rejects a configuration without a location`, () => {
    const Card = customElements.get(type);
    assert.throws(() => new Card().setConfig({}), /Időkép helyszín/);
    assert.throws(() => new Card().setConfig(Card.getStubConfig({})), /Időkép helyszín/);
    const wrong = { entity: "light.a", entities: ["light.a"] };
    assert.throws(() => new Card().setConfig(wrong), /Időkép helyszín/);
  });
}

test("invalid options are rejected", () => {
  const Panorama = customElements.get(TYPES[0]);
  for (const hours of [5, 37, 12.5, "12", null]) {
    assert.throws(() => new Panorama().setConfig({ entity: WEATHER, hours }), /hours/);
  }
  const Daily = customElements.get(TYPES[1]);
  assert.throws(() => new Daily().setConfig({ entity: WEATHER, days: 31 }), /days/);
  const Summary = customElements.get(TYPES[2]);
  for (const items of ["storm", ["nope"], null]) {
    assert.throws(() => new Summary().setConfig({ entity: WEATHER, items }), /Ismeretlen adat/);
  }
});

test("cards are suggested only for the entities they show", () => {
  const hass = createHass({ stations: 2 });
  const suggested = (id) =>
    globalThis.customCards
      .map((card) => card.getEntitySuggestion(hass, id)?.config)
      .filter(Boolean);
  const types = (id) => suggested(id).map(({ type }) => type.split("-")[1]);
  assert.deepEqual(types(WEATHER), ["panorama", "daily", "summary"]);
  assert.deepEqual(types("sensor.type_fog"), ["alerts"]);
  assert.deepEqual(types("binary_sensor.b1"), ["summary"]);
  assert.deepEqual(suggested("sensor.s2_t"), [
    { type: "custom:idokep-stations-card", entity: WEATHER, station: "station2" },
  ]);
  assert.deepEqual(suggested("sensor.m1"), [
    { type: "custom:idokep-stations-card", entity: WEATHER },
  ]);
  assert.deepEqual(suggested("light.a"), []);
  assert.deepEqual(suggested("sun.sun"), []);
});

// Life of a card

test("the forecast is subscribed once and stopped with the card", async () => {
  const hass = createHass();
  const card = create("idokep-panorama-card", { entity: WEATHER }, hass);
  await settle();
  assert.deepEqual(
    hass.connection.active.map(({ message }) => message),
    [{ type: "weather/subscribe_forecast", forecast_type: "hourly", entity_id: WEATHER }],
  );
  const upcoming = hourly(12).map((hour, index) => ({
    ...hour,
    datetime: new Date(Date.now() + index * 36e5).toISOString(),
  }));
  hass.connection.send("hourly", upcoming);
  assert.ok(markup(card).includes('class="land"'));
  card.hass = withState(hass, WEATHER, "rainy");
  await settle();
  assert.equal(hass.connection.active.length, 1);
  disconnect(card);
  assert.equal(hass.connection.active.length, 0);
  connect(card);
  await settle();
  assert.equal(hass.connection.active.length, 1);
});

test("a subscription that is gone already can be stopped", async () => {
  const hass = createHass();
  const card = create("idokep-daily-card", { entity: WEATHER }, hass);
  await settle();
  hass.connection.refuseStop = true;
  disconnect(card); // an unhandled rejection would fail the test
  await settle();
  assert.equal(hass.connection.stopped, 1);
});

test("a subscription that answers after the card is gone is stopped", async () => {
  const hass = createHass();
  const card = create("idokep-daily-card", { entity: WEATHER }, hass);
  disconnect(card);
  await settle();
  assert.equal(hass.connection.stopped, 1);
  assert.equal(hass.connection.active.length, 0);
});

test("changing the location drops the old forecast", async () => {
  const hass = createHass();
  hass.states["weather.b"] = { state: "sunny", attributes: {} };
  const card = create("idokep-daily-card", { entity: WEATHER }, hass);
  await settle();
  hass.connection.send("daily", daily(4));
  assert.ok(markup(card).includes("A következő 4 nap"));
  card.setConfig({ entity: "weather.b" });
  await settle();
  assert.ok(markup(card).includes("Az előrejelzés betöltése"));
  assert.deepEqual(
    hass.connection.active.map(({ message }) => message.entity_id),
    ["weather.b"],
  );
});

test("a refused subscription is tried again only when the entity changes", async () => {
  const hass = createHass();
  hass.connection.refuse = true;
  const card = create("idokep-daily-card", { entity: WEATHER }, hass);
  await settle();
  hass.connection.refuse = false;
  const unrelated = withState(hass, "sensor.a3", "x");
  card.hass = unrelated;
  await settle();
  assert.equal(hass.connection.active.length, 0);
  card.hass = withState(unrelated, WEATHER, "sunny");
  await settle();
  assert.equal(hass.connection.active.length, 1);
});

test("the forecast is subscribed again after a reload of the integration", async () => {
  const hass = createHass();
  const card = create("idokep-daily-card", { entity: WEATHER }, hass);
  assert.ok(markup(card).includes("Az előrejelzés betöltése"));
  await settle();
  hass.connection.send("daily", daily(4));
  const reloading = withState(hass, WEATHER, "unavailable");
  card.hass = reloading;
  assert.equal(hass.connection.active.length, 0);
  assert.ok(markup(card).includes("A következő 4 nap"), "the old forecast stays meanwhile");
  card.hass = withState(reloading, WEATHER, "sunny");
  await settle();
  assert.equal(hass.connection.active.length, 1);
  hass.connection.send("daily", daily(5));
  assert.ok(markup(card).includes("A következő 5 nap"));
});

test("the forecast stays while the card is moved or its tab is hidden", async () => {
  const hass = createHass();
  const card = create("idokep-daily-card", { entity: WEATHER }, hass);
  await settle();
  hass.connection.send("daily", daily(4));
  disconnect(card);
  connect(card);
  assert.ok(markup(card).includes("A következő 4 nap"));
});

test("a card renders only when something it shows has changed", () => {
  const hass = createHass();
  const card = create("idokep-summary-card", { entity: WEATHER }, hass);
  const root = card.shadowRoot.querySelector("ha-card");
  const { writes } = root;
  const other = withState(hass, "light.a", "off");
  card.hass = other;
  assert.equal(root.writes, writes);
  card.hass = withState(other, "sensor.a4", "Szeles nap");
  assert.equal(root.writes, writes + 1);
  assert.ok(markup(card).includes("Szeles nap"));
});

test("a change of the registry finds new entities", () => {
  const hass = createHass();
  const card = create("idokep-stations-card", { entity: WEATHER }, hass);
  assert.ok(markup(card).includes("nincs időjárás-állomás"));
  card.hass = { ...createHass({ stations: 1 }), connection: hass.connection };
  assert.ok(markup(card).includes("1,5<sup>°</sup>"));
});

test("scroll position and focus survive an update", () => {
  const hass = createHass();
  const card = create("idokep-panorama-card", { entity: WEATHER }, hass);
  const forecast = hourly(12).map((hour, index) => ({
    ...hour,
    datetime: new Date(Date.now() + index * 36e5).toISOString(),
  }));
  card._forecasts.hourly = forecast;
  card._render();
  const root = card.shadowRoot.querySelector("ha-card");
  root.scroller.scrollLeft = 120;
  card.shadowRoot.activeElement = root.focusable[2];
  card.hass = withState(hass, WEATHER, "cloudy", { temperature: 9 });
  assert.equal(root.scroller.scrollLeft, 120);
  assert.equal(root.focusable[2].focused, true);
});

test("a missing entity gives a warning, the other locations stay", () => {
  const single = create("idokep-panorama-card", { entity: "weather.nincs" });
  assert.match(markup(single), /^<ha-alert.*weather\.nincs<\/ha-alert>$/);
  const several = create("idokep-locations-card", { entities: ["weather.nincs", WEATHER] });
  assert.match(markup(several), /ha-alert.*weather\.nincs.*Budapest/s);
});

test("titles can be replaced and hidden", () => {
  const title = (config) => markup(create("idokep-alerts-card", { entity: WEATHER, ...config }));
  assert.ok(title({}).includes("<h2>Riasztások</h2>"));
  assert.ok(title({ title: "<Saját>" }).includes("<h2>&lt;Saját&gt;</h2>"));
  assert.ok(!title({ title: "Saját", hide_title: true }).includes("<h2>"));
});

test("several locations show their alert or their weather", () => {
  let hass = createHass({ stations: 2 });
  const config = { entities: [WEATHER] };
  assert.ok(markup(create("idokep-locations-card", config, hass)).includes("Felhős"));
  assert.ok(markup(create("idokep-locations-card", config, hass)).includes("2,5 °C az állomáson"));
  hass = withState(hass, "binary_sensor.b2", "on", { alerts: [{ level: "orange" }] });
  const html = markup(create("idokep-locations-card", config, hass));
  assert.match(html, /class="alert orange">Narancs figyelmeztetés/);
});

test("a click, Enter and Space open the details, other keys do nothing", () => {
  const card = create("idokep-summary-card", { entity: WEATHER });
  const opened = [];
  card.addEventListener("hass-more-info", (event) => opened.push(event.detail.entityId));
  const target = { dataset: { entity: "sensor.a4" } };
  dispatchFrom(card.shadowRoot, "click", [target]);
  dispatchFrom(card.shadowRoot, "keydown", [target], { key: "Enter" });
  const space = dispatchFrom(card.shadowRoot, "keydown", [target], { key: " " });
  assert.equal(space.defaultPrevented, true, "the page must not scroll");
  dispatchFrom(card.shadowRoot, "keydown", [target], { key: "Tab" });
  dispatchFrom(card.shadowRoot, "click", [{ dataset: {} }, {}]);
  assert.deepEqual(opened, ["sensor.a4", "sensor.a4", "sensor.a4"]);
});

test("arrow keys move between the hours of the panorama", () => {
  const card = create("idokep-panorama-card", { entity: WEATHER });
  let focused = "";
  const neighbour = (name) => ({ focus: () => (focused = name) });
  const hour = {
    nextElementSibling: neighbour("next"),
    previousElementSibling: neighbour("previous"),
  };
  const target = { closest: () => hour };
  dispatchFrom(card.shadowRoot, "keydown", [target], { key: "ArrowRight" });
  assert.equal(focused, "next");
  dispatchFrom(card.shadowRoot, "keydown", [target], { key: "ArrowLeft" });
  assert.equal(focused, "previous");
  hour.nextElementSibling = null;
  dispatchFrom(card.shadowRoot, "keydown", [target], { key: "ArrowRight" });
  dispatchFrom(card.shadowRoot, "keydown", [{ closest: () => null }], { key: "ArrowRight" });
  assert.equal(focused, "previous");
});

test("the panorama fills the rows of a section", () => {
  const card = create("idokep-panorama-card", { entity: WEATHER });
  card.layout = "grid";
  assert.ok(card.attributes.has("in-grid"));
  card.layout = "masonry";
  assert.ok(!card.attributes.has("in-grid"));
});
