/** Styles shared by the cards. The colors follow the theme of Home Assistant. */

export const BASE_STYLES = `
:host {
  display: block;
  height: 100%;
  --ground: var(--idokep-ground-color, var(--card-background-color, #fff));
  --ink: var(--primary-text-color, #212121);
  --soft: var(--secondary-text-color, #727272);
  --line: var(--divider-color, #e0e0e0);
  --rain: var(--idokep-rain-color, #3d8fc9);
  --accent: var(--idokep-accent-color, #3a8fa8);
  --flag: var(--idokep-phenomenon-color, #d9752b);
}
ha-card {
  height: 100%;
  box-sizing: border-box;
  overflow: hidden;
  container-type: inline-size;
  color: var(--ink);
}
ha-card * { box-sizing: border-box; }
ha-icon { flex: none; --mdc-icon-size: 24px; }
[data-entity] { cursor: pointer; }
[tabindex]:focus-visible { outline: 2px solid var(--primary-color, #03a9f4); outline-offset: 2px; border-radius: 6px; }
.body { padding: 16px; }
h2 { margin: 0 0 14px; font-size: 20px; font-weight: 500; line-height: 1.25; }
.scroll { overflow-x: auto; overflow-y: hidden; scrollbar-width: thin; scrollbar-color: var(--line) transparent; }
strong { font-weight: 600; }
.empty { color: var(--soft); }
.yellow { --level: #ffd43b; --on-level: #1b1500; }
.orange { --level: #ff9a3d; --on-level: #1b1500; }
.red { --level: #d92d3f; --on-level: #fff; }
`;
