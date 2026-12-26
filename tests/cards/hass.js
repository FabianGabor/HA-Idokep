/** A `hass` object with one location (Budapest), and stations on request. */

export const WEATHER = "weather.sajat_nev";
export const NOW = Date.parse("2026-12-18T16:30:00Z");
const HOUR = 36e5;

const ALERT_TYPES = [
  "thunderstorm",
  "wind",
  "rain",
  "freezing_rain",
  "blowing_snow",
  "snow",
  "fog",
  "frost",
  "heat",
];

export function hourly(count = 36, change = () => ({})) {
  return Array.from({ length: count }, (_, index) => ({
    datetime: new Date(Date.parse("2026-12-18T16:00:00Z") + index * HOUR).toISOString(),
    condition: "cloudy",
    temperature: 3 - (index % 6),
    precipitation_probability: 0,
    wind_speed: 12,
    wind_bearing: 190,
    wind_description: "Gyenge szél",
    ...change(index),
  }));
}

export function daily(count = 30, change = () => ({})) {
  return Array.from({ length: count }, (_, index) => ({
    datetime: new Date(Date.UTC(2026, 11, 18 + index)).toISOString().slice(0, 10),
    condition: "rainy",
    temperature: 5,
    templow: -1,
    precipitation: 0,
    ...change(index),
  }));
}

/** Records subscriptions to forecasts and lets a test send them. */
export class Connection {
  active = [];
  stopped = 0;
  refuse = false;
  refuseStop = false;

  async subscribeMessage(callback, message) {
    if (this.refuse) throw new Error("not found");
    const subscription = { callback, message };
    this.active.push(subscription);
    return async () => {
      this.stopped += 1;
      if (this.refuseStop) throw new Error("not connected");
      this.active = this.active.filter((item) => item !== subscription);
    };
  }

  send(type, forecast) {
    for (const { callback, message } of [...this.active]) {
      if (message.forecast_type === type) callback({ type, forecast });
    }
  }
}

export function createHass({ stations = 0, language = "hu" } = {}) {
  const hass = {
    states: {},
    entities: {},
    devices: {
      place: {
        name: "Időkép Budapest",
        config_entries: ["entry"],
        primary_config_entry: "entry",
      },
      other: { name: "Lámpa", config_entries: ["other"], primary_config_entry: "other" },
    },
    language,
    locale: { language, time_zone: "server", time_format: "24" },
    config: { time_zone: "Europe/Budapest" },
    connection: new Connection(),
    localize: (key) => (key.endsWith(".cloudy") ? "Felhős" : ""),
    formatEntityState: ({ state, attributes }) => {
      const unit = attributes.unit_of_measurement;
      if (unit) return `${state.replace(".", ",")} ${unit}`;
      return { none: "Nincs", yellow: "Sárga", red: "Piros", cloudy: "Felhős" }[state] ?? state;
    },
  };
  const add = (entityId, state, key, attributes = {}, device = "place") => {
    hass.states[entityId] = { entity_id: entityId, state, attributes };
    hass.entities[entityId] = {
      entity_id: entityId,
      device_id: device,
      platform: "idokep",
      translation_key: key,
    };
  };
  add(WEATHER, "cloudy", undefined, {
    temperature: 2,
    precipitation: 1.5,
    temperature_unit: "°C",
    precipitation_unit: "mm",
    wind_speed_unit: "km/h",
  });
  // The IDs differ from the default ones on purpose.
  add("sensor.a1", "2026-12-18T06:26:00+00:00", "sunrise");
  add("sensor.a2", "2026-12-18T14:55:00+00:00", "sunset");
  add("sensor.a3", "Nem várható front", "short_forecast");
  add("sensor.a4", "Köd", "phenomenon_today");
  add("sensor.a5", "none", "phenomenon_tomorrow");
  add("sensor.a6", "Köd", "next_phenomenon", {
    phenomena: [{ date: "2026-12-18", type: "fog", description: "Köd" }],
  });
  add("sensor.a7", "cloudy", "nearest_observation", {
    place: "Zugló",
    distance: 3.2,
    description: "borult",
    temperature: 1.5,
  });
  add("binary_sensor.b1", "off", "storm_expected_1h");
  add("binary_sensor.b2", "off", "weather_alert", { alerts: [] });
  for (const level of ["yellow", "orange", "red"]) {
    add(`binary_sensor.level_${level}`, "off", `alert_${level}`, { alerts: [] });
  }
  for (const type of ALERT_TYPES) {
    add(`sensor.type_${type}`, "none", `alert_${type}`, { now: "none", today: "none" });
  }
  for (let index = 1; index <= stations; index += 1) {
    const device = `station${index}`;
    hass.devices[device] = {
      name: `Időkép Hely ${index} (user${index})`,
      config_entries: ["entry"],
      primary_config_entry: "entry",
    };
    const unit = { unit_of_measurement: "°C" };
    add(`sensor.s${index}_t`, `${index}.5`, "temperature", unit, device);
    add(`sensor.s${index}_m`, "2026-12-18T16:20:00+00:00", "station_measured_at", {}, device);
    add(`sensor.s${index}_h`, "80", "station_humidity", { unit_of_measurement: "%" }, device);
  }
  if (stations > 1) {
    add("sensor.m1", "2.5", "measured_temperature", {
      unit_of_measurement: "°C",
      station: "Hely 2 (user2)",
    });
    add("sensor.m2", "90", "measured_wind_bearing", { unit_of_measurement: "°" });
  }
  hass.states["light.a"] = { entity_id: "light.a", state: "on", attributes: {} };
  hass.entities["light.a"] = { entity_id: "light.a", device_id: "other", platform: "hue" };
  return hass;
}

/** Return a new `hass` object with one changed state, like Home Assistant does. */
export function withState(hass, entityId, state, attributes) {
  const old = hass.states[entityId];
  return {
    ...hass,
    states: {
      ...hass.states,
      [entityId]: { ...old, state, attributes: { ...old?.attributes, ...attributes } },
    },
  };
}
