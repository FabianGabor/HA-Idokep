/**
 * Card that shows the next hours as one panorama of the sky.
 *
 * Every hour is a column of the same width. The columns on the left are empty: the
 * current weather is written over them. The land is the temperature curve.
 */

import {
  checkWholeNumber,
  configForm,
  ENTITY_FIELD,
  IdokepCard,
  wholeNumberField,
} from "./card.js";
import { colorsAt, degrees, escapeHtml, icon, isNumber, mix, opens } from "./html.js";

const MIN_HOURS = 6;
const MAX_HOURS = 36;
const HOUR = 36e5;
const DAY = 24 * HOUR;
/** Columns reserved for the current weather. */
const NOW_COLUMNS = 9;
const COLUMN_WIDTH = 27.5;

/** Colors at the zenith and the horizon by minutes since sunrise or until sunset. */
const SKY_COLORS = [
  [-170, "#0B1B3A", "#1B3A5C"],
  [-75, "#17305E", "#3F5686"],
  [0, "#2F5C92", "#8FA0B8"],
  [75, "#3A79AC", "#A6CADB"],
  [170, "#2F7DB2", "#A9D8EA"],
];
const CLOUD_COLORS = {
  shade: { day: [126, 150, 164], night: [25, 42, 62] },
  light: { day: [236, 243, 246], night: [92, 116, 140] },
};
/** How much of the sky the clouds cover. */
const CLOUDINESS = {
  cloudy: 0.95,
  exceptional: 0.8,
  fog: 0.55,
  hail: 1,
  lightning: 1,
  "lightning-rainy": 1,
  partlycloudy: 0.42,
  pouring: 1,
  rainy: 1,
  snowy: 0.95,
  "snowy-rainy": 1,
  windy: 0.35,
  "windy-variant": 0.6,
};
const RAIN = ["rainy", "pouring", "snowy-rainy", "lightning-rainy", "hail"];
const SNOW = ["snowy", "snowy-rainy"];
const LIGHTNING = ["lightning", "lightning-rainy"];

const clamp = (value, min, max) => Math.min(max, Math.max(min, value));
const cloudiness = (condition) => CLOUDINESS[condition] ?? 0;
const oneOf = (conditions) => (condition) => (conditions.includes(condition) ? 1 : 0);

/** Pseudo-random numbers that are the same at every render, so nothing jumps. */
function randomNumbers() {
  let seed = 7;
  return () => {
    seed = (seed * 16807) % 2147483647;
    return seed / 2147483647;
  };
}

/** Horizontal positions (in %) of hours and times. */
class Timeline {
  constructor(hours) {
    this.hours = hours;
    this.count = hours.length;
    this.columns = this.count + NOW_COLUMNS;
    this.first = Date.parse(hours[0].datetime);
    this.start = this.first - HOUR / 2;
    this.end = this.first + (this.count - 0.5) * HOUR;
  }

  /** Position of the left edge of a column; add 0.5 for its middle. */
  column(index) {
    return ((index + NOW_COLUMNS) / this.columns) * 100;
  }

  position(time) {
    return this.column((time - this.first) / HOUR + 0.5);
  }

  /** Index of the hour at a position, negative over the current weather. */
  indexAt(position) {
    return Math.floor((position / 100) * this.columns - NOW_COLUMNS);
  }

  timeAt(position) {
    return this.start + Math.max(0, (position / 100) * this.columns - NOW_COLUMNS) * HOUR;
  }

  cloudsAt(time) {
    const index = clamp(Math.round((time - this.first) / HOUR), 0, this.count - 1);
    return cloudiness(this.hours[index].condition);
  }
}

/** Sunrise and sunset of the first day, repeated for the days after it. */
class Sun {
  constructor(sunrise, sunset) {
    this.rise = Date.parse(sunrise);
    this.set = Date.parse(sunset);
    this.known = !Number.isNaN(this.rise) && !Number.isNaN(this.set);
  }

  /** Minutes since sunrise or until sunset, whichever is less; negative at night. */
  minutes(time) {
    if (!this.known) return 100;
    return Math.max(
      ...[-1, 0, 1, 2].map(
        (day) => Math.min(time - (this.rise + day * DAY), this.set + day * DAY - time) / 6e4,
      ),
    );
  }

  /** 0 in the daytime, 1 when it is completely dark. */
  darkness(time) {
    return clamp((-this.minutes(time) - 15) / 70, 0, 1);
  }
}

function skyGradients(timeline, sun) {
  const zenith = [];
  const horizon = [];
  const steps = timeline.columns * 3;
  for (let step = 0; step <= steps; step += 1) {
    const position = (step / steps) * 100;
    const [top, bottom] = colorsAt(SKY_COLORS, sun.minutes(timeline.timeAt(position)));
    zenith.push(`rgb(${top}) ${position.toFixed(2)}%`);
    horizon.push(`rgb(${bottom}) ${position.toFixed(2)}%`);
  }
  return `<div style="background:linear-gradient(90deg,${zenith})"></div><div class="horizon" style="background:linear-gradient(90deg,${horizon})"></div>`;
}

/** A layer that is visible only at the hours for which `weight` is not zero. */
function weatherLayer(timeline, current, className, weight, content = "<i></i>") {
  const weights = timeline.hours.map((hour) => weight(hour.condition));
  const at = (index) => weights[clamp(index, 0, weights.length - 1)];
  const now = weight(current);
  if (!now && !weights.some(Boolean)) return "";
  const stops = weights.map((_, i) => {
    const smooth = (at(i - 2) + 2 * at(i - 1) + 3 * at(i) + 2 * at(i + 1) + at(i + 2)) / 9;
    return `rgba(0,0,0,${smooth.toFixed(2)}) ${timeline.column(i + 0.5).toFixed(2)}%`;
  });
  const mask = `linear-gradient(90deg,rgba(0,0,0,${now}) ${timeline.column(-2).toFixed(2)}%,${stops})`;
  return `<div class="${className}" style="-webkit-mask-image:${mask};mask-image:${mask}">${content}</div>`;
}

function cloudGradient(timeline, sun, { day, night }) {
  const stops = timeline.hours.map((hour, index) => {
    const color = mix(day, night, sun.darkness(Date.parse(hour.datetime)));
    return `rgb(${color}) ${timeline.column(index + 0.5).toFixed(2)}%`;
  });
  return `linear-gradient(90deg,${stops})`;
}

const dot = (x, y, opacity, size) =>
  `<b style="left:${x.toFixed(2)}%;top:${y.toFixed(1)}%;opacity:${opacity.toFixed(2)};--size:${size.toFixed(1)}px"></b>`;

function stars(timeline, sun, random) {
  let html = "";
  for (let i = 0; i < 150; i += 1) {
    const x = random() * 100;
    const y = random() ** 1.4 * 62;
    const size = 1 + random() * 1.6;
    const time = timeline.timeAt(x);
    const opacity = sun.darkness(time) * (1 - timeline.cloudsAt(time)) * (0.35 + 0.65 * random());
    if (opacity > 0.08) html += dot(x, y, opacity, size);
  }
  return html;
}

function snowflakes(timeline, random) {
  if (!timeline.hours.some((hour) => SNOW.includes(hour.condition))) return "";
  let html = "";
  for (let i = 0; i < 900; i += 1) {
    const x = random() * 100;
    const y = 18 + random() * 66;
    const depth = random();
    const hour = timeline.hours[timeline.indexAt(x)];
    if (hour && SNOW.includes(hour.condition)) html += dot(x, y, 0.4 + 0.6 * depth, 2 + depth * 3);
  }
  return html;
}

function lightning(timeline, random) {
  return timeline.hours
    .map((hour, index) =>
      LIGHTNING.includes(hour.condition) && index % 2 === 0
        ? `<svg class="bolt" viewBox="0 0 40 120" style="left:${timeline.column(index + 0.5).toFixed(2)}%;top:${(20 + random() * 8).toFixed(0)}%"><path d="M24 0L8 52L20 50L6 120L34 40L21 42Z"/></svg>`
        : "",
    )
    .join("");
}

function moon(timeline, time) {
  const lunation = 29.530588;
  const newMoon = Date.UTC(2000, 0, 6, 18, 14);
  const phase = ((((time - newMoon) / DAY / lunation) % 1) + 1) % 1;
  const cosine = Math.cos(2 * Math.PI * phase);
  const waxing = phase < 0.5;
  const radius = 24;
  const lit = `M0 ${-radius}A${radius} ${radius} 0 0 ${waxing ? 1 : 0} 0 ${radius}A${Math.abs(radius * cosine).toFixed(2)} ${radius} 0 0 ${cosine > 0 === waxing ? 0 : 1} 0 ${-radius}Z`;
  const opacity = 1 - 0.75 * timeline.cloudsAt(time);
  return `<svg class="moon" viewBox="-26 -26 52 52" style="left:${timeline.position(time).toFixed(2)}%;opacity:${opacity.toFixed(2)}"><circle r="${radius}" fill-opacity=".16"/><path d="${lit}"/></svg>`;
}

/** The sun near noon and the moon at the clearest hour of each night. */
function sunAndMoon(timeline, sun) {
  if (!sun.known) return "";
  let html = "";
  const noon = (sun.rise + sun.set) / 2;
  const halfDay = (sun.set - sun.rise) / 2;
  for (const day of [0, 1, 2]) {
    const from = Math.max(sun.rise + day * DAY, timeline.start);
    const to = Math.min(sun.set + day * DAY, timeline.end);
    if (to - from > 1.5 * HOUR) {
      const time = Math.min(to - HOUR, Math.max(from + HOUR, noon + day * DAY));
      const height = Math.max(0, 1 - ((time - noon - day * DAY) / halfDay) ** 2);
      const clouds = timeline.cloudsAt(time);
      html += `<div class="sun${clouds > 0.5 ? " veiled" : ""}" style="left:${timeline.position(time).toFixed(2)}%;top:${(40 - 22 * height).toFixed(1)}%;opacity:${(1 - 0.8 * clouds).toFixed(2)}"></div>`;
    }
    const dusk = Math.max(sun.set + (day - 1) * DAY + HOUR, timeline.start);
    const dawn = Math.min(sun.rise + day * DAY - HOUR, timeline.end);
    if (dawn - dusk > 2.5 * HOUR) {
      let best = { time: dusk, score: Infinity };
      for (let time = dusk; time <= dawn; time += HOUR / 2) {
        const offCenter = Math.abs((time - dusk) / (dawn - dusk) - 0.35);
        const score = timeline.cloudsAt(time) + offCenter * 0.3;
        if (score < best.score) best = { time, score };
      }
      if (timeline.cloudsAt(best.time) <= 0.5) html += moon(timeline, best.time);
    }
  }
  return html;
}

function twilight(timeline, sun) {
  if (!sun.known) return "";
  return [0, 1, 2]
    .flatMap((day) => [sun.rise + day * DAY, sun.set + day * DAY])
    .filter((time) => time > timeline.start - 2 * HOUR && time < timeline.end + 2 * HOUR)
    .map(
      (time) =>
        `<div class="glow" style="left:${timeline.position(time).toFixed(2)}%;opacity:${(1 - 0.6 * timeline.cloudsAt(time)).toFixed(2)}"></div>`,
    )
    .join("");
}

/** Sunrise and sunset are labelled only on the day the sensors are about. */
function sunLabels(location, timeline, sun) {
  return [
    ["sunrise", sun.rise],
    ["sunset", sun.set],
  ]
    .filter(([, time]) => time > timeline.start + HOUR && time < timeline.end - HOUR)
    .map(
      ([key, time]) =>
        `<div class="sun-label" style="left:${timeline.position(time).toFixed(2)}%"><span>${escapeHtml(`${location.t(key)} ${location.time(time)}`)}</span></div>`,
    )
    .join("");
}

/** Vertical position (in %) of temperatures, or null when some are missing. */
function temperatureScale(hours) {
  const values = hours.map((hour) => hour.temperature);
  if (!values.every(isNumber)) return null;
  const low = Math.min(...values);
  const high = Math.max(...values);
  const middle = (low + high) / 2;
  const range = Math.max(high - low, 7);
  const scale = (value) => 64 - ((value - middle) / range) * 24;
  scale.middle = scale(middle);
  return scale;
}

/** A smooth curve through the points, in SVG path syntax. */
function curve(points) {
  const at = (index) => points[clamp(index, 0, points.length - 1)];
  let path = `M${points[0][0].toFixed(1)} ${points[0][1].toFixed(2)}`;
  for (let i = 0; i < points.length - 1; i += 1) {
    const [before, from, to, after] = [at(i - 1), at(i), at(i + 1), at(i + 2)];
    const controls = [
      [from[0] + (to[0] - before[0]) / 6, from[1] + (to[1] - before[1]) / 6],
      [to[0] - (after[0] - from[0]) / 6, to[1] - (after[1] - from[1]) / 6],
      to,
    ];
    path += `C${controls.map(([x, y]) => `${x.toFixed(1)} ${y.toFixed(2)}`).join(" ")}`;
  }
  return path;
}

function land(timeline, scale) {
  if (!scale) return "";
  const ridge = (layer) =>
    timeline.hours.map((hour, index) => [
      timeline.column(index + 0.5) * 10,
      scale.middle + (scale(hour.temperature) - scale.middle) * (1 - layer * 0.22) + layer * 7,
    ]);
  const layers = [0, 1, 2, 3].map((layer) => {
    const points = ridge(layer);
    // The land goes on under the current weather and to the right edge.
    const plain = [
      (NOW_COLUMNS / timeline.columns) * 500,
      Math.max(70 + layer * 6, points[0][1] + 2),
    ];
    const path = curve([[0, 72 + layer * 6], plain, ...points, [1000, points.at(-1)[1]]]);
    return `<path class="layer${layer}" d="${path}L1000 101L0 101Z"/>`;
  });
  const top = ridge(0);
  return `<svg class="land" viewBox="0 0 1000 100" preserveAspectRatio="none" aria-hidden="true">${layers.join("")}<path class="ridge" d="${curve([...top, [1000, top.at(-1)[1]]])}"/></svg>`;
}

/** The words of Időkép for the wind, once for neighbouring hours that share them. */
function windTexts(timeline) {
  const runs = [];
  timeline.hours.forEach((hour, index) => {
    const text = hour.wind_description ?? "";
    const last = runs.at(-1);
    if (last?.text === text) last.count += 1;
    else runs.push({ text, index, count: 1 });
  });
  return runs
    .filter(({ text, count }) => text && count * COLUMN_WIDTH >= text.length * 6.8)
    .map(
      ({ text, index, count }) =>
        `<span style="left:${timeline.column(index).toFixed(2)}%;width:${((count / timeline.columns) * 100).toFixed(2)}%">${escapeHtml(text)}</span>`,
    )
    .join("");
}

/** Height of a precipitation bar in pixels. */
const barHeight = (probability) => Math.round(probability * 0.62);

function hourColumn(location, timeline, scale, hour, index) {
  const { datetime, precipitation_probability: chance, wind_speed: wind } = hour;
  const labelled = location.hour(datetime) % 3 === 0;
  const unit = (name) => location.attribute(location.weather, name) ?? "";
  const temperature = isNumber(hour.temperature) ? degrees(hour.temperature) : "";
  const title = [location.date(datetime, { weekday: "long" }), location.time(datetime)].join(" ");
  const details = [
    location.condition(hour.condition),
    hour.wind_description,
    isNumber(wind) &&
      location.t("wind.speed", { value: Math.round(wind), unit: unit("wind_speed_unit") }),
    chance && location.t("precipitation.chance", { value: chance }),
    hour.precipitation && `${location.number(hour.precipitation)} ${unit("precipitation_unit")}`,
  ].filter(Boolean);
  const heading = [title, temperature].filter(Boolean).join(", ");
  const top = scale && temperature ? scale(hour.temperature) : 60;
  // Low on the card the details open upwards, otherwise they would be cut off.
  const side = top > 55 ? " up" : "";
  const edge = index < 4 ? " first" : index > timeline.count - 5 ? " last" : "";
  const bar =
    chance >= 5
      ? `<div class="chance" style="height:${barHeight(chance)}px">${labelled ? `<span>${chance}%</span>` : ""}</div>`
      : "";
  const arrow = isNumber(hour.wind_bearing)
    ? `<svg viewBox="-8 -8 16 16" style="transform:rotate(${hour.wind_bearing + 180}deg) scale(${isNumber(wind) ? Math.min(1.7, 0.8 + wind / 40).toFixed(2) : 1})"><path d="M0 -6.5L4 5L0 2.6L-4 5Z"/></svg>`
    : "";
  return `<div class="hour${labelled ? " labelled" : ""}${edge}${side}" tabindex="${index ? -1 : 0}" role="img" aria-label="${escapeHtml([heading, ...details].join(", "))}" style="--y:${top.toFixed(1)}%"><div class="degrees">${temperature}</div>
<div class="tip"><strong>${escapeHtml(heading)}</strong>${details.map((text) => `<span>${escapeHtml(text)}</span>`).join("")}</div>${bar}
<div class="axis"><div class="arrow">${arrow}</div><div class="speed">${labelled && isNumber(wind) ? Math.round(wind) : ""}</div><div class="time">${labelled ? escapeHtml(location.date(datetime, { hour: "numeric" })) : ""}</div></div></div>`;
}

/** The name of the day at every midnight, above the precipitation bars. */
function dayLabels(location, timeline) {
  const { hours } = timeline;
  const day = (hour) =>
    location.date(hour.datetime, { year: "numeric", month: "numeric", day: "numeric" });
  return hours
    .map((hour, index) => {
      if (!index || day(hour) === day(hours[index - 1])) return "";
      const chance = Math.max(
        ...hours.slice(index, index + 3).map((item) => item.precipitation_probability ?? 0),
      );
      const bottom = chance >= 5 ? `;bottom:${barHeight(chance) + 121}px` : "";
      return `<div class="day" style="left:${timeline.column(index).toFixed(2)}%${bottom}">${escapeHtml(location.date(hour.datetime, { weekday: "long" }))}</div>`;
    })
    .join("");
}

function currentWeather(location) {
  const { weather, alert } = location;
  const temperature = location.attribute(weather, "temperature");
  const forecast = location.state(location.sensor("short_forecast"));
  const description =
    location.state(location.sensor("condition_hu")) ?? location.condition(location.state(weather));
  const shield = alert?.known ? "shield-check-outline" : "help-circle-outline";
  return `<div class="now"><div class="name">${escapeHtml(location.name)}</div>
<div class="temperature" aria-label="${escapeHtml([location.name, location.formatted(weather), isNumber(temperature) && degrees(temperature), location.t("details")].filter(Boolean).join(", "))}"${opens(weather)}>${isNumber(temperature) ? degrees(temperature).replace("°", "<sup>°</sup>") : "–"}</div>
<div class="condition">${escapeHtml(description)}</div>${forecast ? `<div class="forecast">${escapeHtml(forecast)}</div>` : ""}
${alert ? `<div class="alert ${alert.level ?? ""}"${opens(alert.entity)}>${icon(alert.active ? "alert" : shield)}<span>${escapeHtml(alert.text)}</span></div>` : ""}</div>`;
}

export function renderPanorama(location, forecast, config, now = Date.now()) {
  const hours = (forecast ?? [])
    .filter((hour) => Date.parse(hour.datetime) > now - HOUR)
    .slice(0, config.hours ?? MAX_HOURS);
  const current = currentWeather(location);
  if (hours.length < 2) {
    return `<div class="panorama waiting"><div class="sky"></div>${current}</div>`;
  }
  const timeline = new Timeline(hours);
  const sun = new Sun(
    location.state(location.sensor("sunrise")),
    location.state(location.sensor("sunset")),
  );
  const random = randomNumbers();
  const scale = temperatureScale(hours);
  const condition = location.state(location.weather);
  const layer = (...args) => weatherLayer(timeline, condition, ...args);
  const clouds = `<div class="shade" style="background:${cloudGradient(timeline, sun, CLOUD_COLORS.shade)}"></div><div class="puffs" style="background:${cloudGradient(timeline, sun, CLOUD_COLORS.light)}"></div>`;
  const windUnit = location.attribute(location.weather, "wind_speed_unit") ?? "km/h";
  const wind = hours.some((hour) => isNumber(hour.wind_speed))
    ? `<div class="wind-unit" style="right:${(100 - timeline.column(-0.3)).toFixed(2)}%">${escapeHtml(location.t("wind.unit", { unit: windUnit }))}</div>`
    : "";
  return `<div class="scroll"><div class="panorama" style="min-width:${Math.round(timeline.columns * COLUMN_WIDTH)}px">
<div class="sky">${skyGradients(timeline, sun)}${twilight(timeline, sun)}${stars(timeline, sun, random)}${sunAndMoon(timeline, sun)}
${layer("clouds", cloudiness, clouds)}${layer("rainfall", oneOf(RAIN))}${snowflakes(timeline, random)}${lightning(timeline, random)}</div>
${land(timeline, scale)}${layer("fog", oneOf(["fog"]), "<i></i><i></i><i></i>")}${sunLabels(location, timeline, sun)}
<div class="winds">${windTexts(timeline)}</div>${wind}${dayLabels(location, timeline)}
<div class="hours" style="left:${timeline.column(0).toFixed(2)}%">${hours.map((hour, index) => hourColumn(location, timeline, scale, hour, index)).join("")}</div>
${current}</div></div>`;
}

const CLOUD_TEXTURE = encodeURIComponent(
  "<svg xmlns='http://www.w3.org/2000/svg' width='900' height='420'><filter id='f' x='0' y='0' width='100%' height='100%'><feTurbulence type='fractalNoise' baseFrequency='.0045 .013' numOctaves='5' seed='11' stitchTiles='stitch'/><feColorMatrix values='0 0 0 0 1 0 0 0 0 1 0 0 0 0 1 3.4 0 0 0 -1.55'/></filter><rect width='900' height='420' filter='url(#f)'/></svg>",
).replace(/[()']/g, (character) => `%${character.charCodeAt(0).toString(16)}`);

export class IdokepPanoramaCard extends IdokepCard {
  static key = "panorama";
  static forecasts = ["hourly"];
  static cardSize = 11;
  static gridOptions = { columns: "full", rows: 9, min_rows: 7, min_columns: 6 };

  static getStubConfig(hass) {
    return { ...super.getStubConfig(hass), hours: MAX_HOURS };
  }

  static getConfigForm() {
    return configForm([ENTITY_FIELD, wholeNumberField("hours", MIN_HOURS, MAX_HOURS)], ["entity"]);
  }

  checkConfig(config) {
    super.checkConfig(config);
    checkWholeNumber(config, "hours", MIN_HOURS, MAX_HOURS);
  }

  content() {
    return renderPanorama(this.location, this._forecasts.hourly, this._config);
  }

  _createRoot() {
    super._createRoot();
    // One Tab stop for all hours; the arrow keys move between them.
    this.shadowRoot.addEventListener("keydown", (event) => {
      const step = { ArrowLeft: -1, ArrowRight: 1 }[event.key];
      const hour = event.target.closest?.(".hour");
      if (!step || !hour) return;
      event.preventDefault();
      const next = step > 0 ? hour.nextElementSibling : hour.previousElementSibling;
      next?.focus();
    });
  }

  static styles = `
ha-card { min-height: 440px; --texture: url("data:image/svg+xml,${CLOUD_TEXTURE}"); }
:host([in-grid]) .panorama { min-height: 440px; }
.scroll { height: 100%; }
@media (hover: none) { .scroll { scrollbar-width: none; } }
.panorama { position: relative; height: 100%; min-height: 560px; overflow: hidden; container-type: size; color: #fff; }
.sky, .sky > div, .fog, .fog > i, .clouds > div, .rainfall > i { position: absolute; inset: 0; }
.waiting .sky { background: linear-gradient(#2f7db2, #a9d8ea 80%, var(--ground) 80%); }
.sky .horizon { -webkit-mask-image: linear-gradient(transparent 6%, #000 72%); mask-image: linear-gradient(transparent 6%, #000 72%); }
.sky b { position: absolute; width: var(--size); height: var(--size); border-radius: 50%; background: #fff; }
.sky .glow { inset: auto; top: 62%; width: 26%; height: 84%; transform: translate(-50%, -50%); background: radial-gradient(closest-side, rgba(255,176,106,.95), rgba(240,130,110,.6) 38%, rgba(190,100,140,.22) 70%, transparent); }
.sky .sun { inset: auto; width: 92px; height: 92px; margin: -46px; border-radius: 50%; background: #fff6d8; box-shadow: 0 0 40px 14px rgba(255,241,190,.75), 0 0 150px 70px rgba(255,226,150,.4); }
.sky .sun.veiled { background: rgba(255,250,235,.55); filter: blur(16px); }
.moon { position: absolute; top: 19%; width: 62px; height: 62px; margin: -31px; fill: #f3efdf; filter: drop-shadow(0 0 16px rgba(243,239,223,.55)); }
.bolt { position: absolute; width: 34px; height: 104px; margin-left: -17px; fill: #fff3b8; filter: drop-shadow(0 0 14px rgba(255,236,150,.9)); }
.shade { opacity: .62; }
.clouds .puffs { inset: -4%; opacity: .8; -webkit-mask: var(--texture) 0 0 / 900px 420px; mask: var(--texture) 0 0 / 900px 420px; }
.rainfall > i { background: repeating-linear-gradient(102deg, transparent 0 11px, rgba(225,240,248,.42) 11px 12px, transparent 12px 23px); -webkit-mask-image: linear-gradient(transparent 22%, #000 45%); mask-image: linear-gradient(transparent 22%, #000 45%); }
.land { position: absolute; inset: 0; width: 100%; height: 100%; fill: var(--ground); }
.layer0, .layer1 { fill-opacity: .42; }
.layer2 { fill-opacity: .55; }
.ridge { fill: none; stroke: #fff; stroke-width: 2.5; vector-effect: non-scaling-stroke; }
.fog { pointer-events: none; }
.fog > i { inset: auto -4%; height: 26%; background: linear-gradient(transparent, rgba(235,243,246,.9) 50%, transparent); -webkit-mask: var(--texture) 0 0 / 1300px 260px; mask: var(--texture) 0 0 / 1300px 260px; }
.fog > i:nth-child(1) { top: 40%; opacity: .75; }
.fog > i:nth-child(2) { top: 52%; height: 30%; -webkit-mask: none; mask: none; opacity: .55; }
.fog > i:nth-child(3) { top: 60%; height: 28%; -webkit-mask-position: 500px 0; mask-position: 500px 0; opacity: .9; }
.sun-label { position: absolute; top: 16%; width: 1px; height: 28%; background: linear-gradient(transparent, rgba(255,255,255,.7)); }
.sun-label span { position: absolute; left: 8px; bottom: 0; white-space: nowrap; font-size: 14px; font-weight: 500; text-shadow: 0 1px 8px rgba(10,30,50,.5); }
.hours { position: absolute; inset: 0; display: flex; }
.hour { position: relative; flex: 1; outline-offset: -3px; }
.degrees { position: absolute; left: 50%; top: calc(var(--y) - 34px); transform: translateX(-50%); font-size: 18px; font-weight: 600; opacity: 0; text-shadow: 0 1px 8px rgba(8,28,44,.55); }
.hour::before { content: ""; position: absolute; left: 50%; top: var(--y); width: 9px; height: 9px; margin: -4.5px; border-radius: 50%; background: #fff; opacity: 0; }
.hour:is(.labelled, :hover, :focus) .degrees, .hour:is(.labelled, :hover, :focus)::before { opacity: 1; }
.hour:is(:hover, :focus)::after { content: ""; position: absolute; left: 50%; top: var(--y); bottom: 9%; border-left: 1px solid var(--ink); opacity: .5; }
.tip { position: absolute; z-index: 4; left: 50%; top: calc(var(--y) + 14px); transform: translateX(-50%); display: none; flex-direction: column; gap: 2px; padding: 10px 14px; border-radius: 8px; background: var(--ink); color: var(--ground); font-size: 14px; line-height: 1.35; white-space: nowrap; pointer-events: none; }
.up .tip { top: auto; bottom: calc(100% - var(--y) + 38px); }
.first .tip { left: 0; transform: none; }
.last .tip { left: auto; right: 0; transform: none; }
.hour:is(:hover, :focus) .tip { display: flex; }
.axis { position: absolute; left: 0; right: 0; bottom: 6px; text-align: center; color: var(--ink); }
.arrow { height: 18px; }
.arrow svg { display: block; width: 13px; height: 13px; margin: 0 auto; fill: var(--accent); }
.speed { height: 17px; font-size: 13px; line-height: 15px; color: var(--soft); }
.time { height: 20px; font-size: 15px; font-weight: 500; white-space: nowrap; }
.wind-unit { position: absolute; bottom: 27px; font-size: 13px; line-height: 15px; color: var(--soft); }
.winds { position: absolute; left: 0; right: 0; bottom: 71px; height: 18px; }
.winds span { position: absolute; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; text-align: center; font-size: 13px; color: var(--soft); }
.day { position: absolute; bottom: 97px; padding-left: 10px; border-left: 1px solid var(--soft); font-size: 15px; font-weight: 600; line-height: 1.2; color: var(--ink); }
.chance { position: absolute; left: 50%; bottom: 95px; width: 12px; margin-left: -6px; background: var(--rain); opacity: .9; border-radius: 2px 2px 0 0; }
.chance span { position: absolute; bottom: 100%; left: 50%; transform: translateX(-50%); font-size: 13px; font-weight: 600; line-height: 1.5; color: var(--ink); }
.now { position: absolute; left: 20px; top: 18px; max-width: 230px; pointer-events: none; text-shadow: 0 1px 18px rgba(8,34,54,.45); }
.now [data-entity] { pointer-events: auto; }
.name { font-size: 26px; font-weight: 600; line-height: 1.2; }
.temperature { width: max-content; font-size: clamp(84px, min(22cqh, 9.5cqw), 150px); font-weight: 300; line-height: 1; letter-spacing: -.05em; }
.temperature sup { font-size: .55em; line-height: 0; vertical-align: .52em; }
.now .condition { margin-top: 6px; font-size: 22px; font-weight: 600; line-height: 1.25; }
.now .forecast { margin-top: 3px; font-size: 15px; line-height: 1.35; }
.now .alert { display: flex; align-items: center; gap: 8px; width: fit-content; margin-top: 12px; font-size: 14px; font-weight: 500; line-height: 1.3; }
.now .alert:is(.yellow, .orange, .red) { padding: 8px 12px; border-radius: 8px; background: var(--level); color: var(--on-level); text-shadow: none; }
@media (prefers-reduced-motion: no-preference) {
  .fog > i { animation: drift 48s ease-in-out infinite alternate; }
  .fog > i:nth-child(2) { animation-duration: 70s; animation-direction: alternate-reverse; }
  .puffs { animation: drift 90s ease-in-out infinite alternate; }
  @keyframes drift { from { transform: translateX(-2.5%); } to { transform: translateX(2.5%); } }
}
`;
}
