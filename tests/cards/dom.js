/** The little of the browser that the cards use, so the tests need no packages. */

class FakeElement extends EventTarget {
  attributes = new Set();
  dataset = {};
  scrollLeft = 0;
  isConnected = false;
  markup = "";

  get innerHTML() {
    return this.markup;
  }

  set innerHTML(html) {
    this.markup = html;
    this.writes = (this.writes ?? 0) + 1;
    this.scroller = html.includes('class="scroll"') ? new FakeElement() : null;
    this.focusable = Array.from({ length: html.split("tabindex=").length - 1 }, () => {
      const element = new FakeElement();
      element.focus = () => {
        element.focused = true;
      };
      return element;
    });
  }

  querySelector(selector) {
    if (selector === "ha-card") return (this.card ??= new FakeElement());
    return this.scroller ?? null;
  }

  querySelectorAll() {
    return this.focusable ?? [];
  }

  toggleAttribute(name, on) {
    if (on) this.attributes.add(name);
    else this.attributes.delete(name);
  }

  attachShadow() {
    this.shadowRoot = new FakeElement();
    return this.shadowRoot;
  }
}

const registry = new Map();
globalThis.HTMLElement = FakeElement;
globalThis.document = { documentElement: { lang: "hu" } };
globalThis.customElements = {
  get: (name) => registry.get(name),
  define: (name, element) => registry.set(name, element),
};

/** Attach a card to the page like Home Assistant does. */
export function connect(card) {
  card.isConnected = true;
  card.connectedCallback();
}

export function disconnect(card) {
  card.isConnected = false;
  card.disconnectedCallback();
}

/** The current markup of a card. */
export const markup = (card) => card.shadowRoot?.querySelector("ha-card").innerHTML;

/** Dispatch an event whose path contains the given nodes. */
export function dispatchFrom(root, type, path, properties = {}) {
  const event = new Event(type, { cancelable: true });
  Object.defineProperty(event, "composedPath", { value: () => path });
  Object.defineProperty(event, "target", { value: path[0] });
  Object.assign(event, properties);
  root.dispatchEvent(event);
  return event;
}
