// Offline test of the Lovelace card's data logic with a minimal DOM stub.
const assert = require("assert");
const fs = require("fs");
const path = require("path");

class El {
  constructor(tag) { this.tag = tag; this.children = []; this.style = { setProperty() {} }; this.attrs = {}; this.className = ""; this.textContent = ""; }
  append(...c) { this.children.push(...c); }
  replaceChildren(...children) { this.children = children; }
  setAttribute(k, v) { this.attrs[k] = v; }
}
global.HTMLElement = class { attachShadow() { this.shadowRoot = new El("shadow"); return this.shadowRoot; } };
global.document = { createElement: (t) => new El(t) };
const defined = {};
global.customElements = { get: (n) => defined[n], define: (n, c) => { defined[n] = c; } };
global.window = {};

eval(fs.readFileSync(path.join(__dirname, "..", "custom_components", "schoenmackers", "www", "schoenmackers-waste-card.js"), "utf8")
  .replace(/^const WASTE_PRESENTATION/m, "var WASTE_PRESENTATION")
  .replace(/^const EDITOR_LABELS/m, "var EDITOR_LABELS"));

const Card = defined["schoenmackers-waste-card"];
assert(Card, "card registered");
assert(defined["schoenmackers-waste-card-editor"], "editor registered");

assert(defined["schoenmackers-status-card"], "status card registered");
assert(defined["schoenmackers-rotation-badge"], "rotation badge registered");
assert(defined["schoenmackers-pickup-badge"], "pickup badge registered");
assert(
  (window.customCards || []).some((card) => card.type === "schoenmackers-status-card"),
  "status card is discoverable in the card picker"
);
assert(
  (window.customBadges || []).some((badge) => badge.type === "schoenmackers-rotation-badge"),
  "rotation badge is discoverable in the badge picker"
);
assert(
  (window.customBadges || []).some((badge) => badge.type === "schoenmackers-pickup-badge"),
  "pickup badge is discoverable in the badge picker"
);

const iso = (offset) => {
  const d = new Date(); d.setDate(d.getDate() + offset);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
};
const w = (key, name) => ({ key, name, icon: "mdi:x", color: "#123456" });
const overview = (id, municipality, upcoming) => ({
  entity_id: id, state: upcoming[0]?.date ?? "unknown",
  attributes: { kind: "overview", municipality, upcoming },
});

const states = {
  "sensor.a_next": overview("sensor.a_next", "Musterstadt", [
    { date: iso(-2), days_until: -2, waste: [w("bio", "Bioabfall")] },            // vergangen -> ausblenden
    { date: iso(1), days_until: 1, waste: [w("restmuell", "Restmüll"), w("papier", "Papier")] },
    { date: iso(8), days_until: 8, waste: [w("sonstige", "Windeltonne")] },
  ]),
  "sensor.b_next": overview("sensor.b_next", "Xanten", [
    { date: iso(3), days_until: 3, waste: [w("gelb", "Gelbe Tonne")] },
  ]),
  "sensor.unrelated": { entity_id: "sensor.unrelated", state: "5", attributes: {} },
};

function make(config) {
  const card = new Card();
  card.setConfig(config);
  card.hass = { states };
  return card;
}

// Alle Übersichtssensoren, vergangene Termine fehlen, Reihenfolge nach Datum
let card = make({});
let pickups = card._getPickups();
assert.deepStrictEqual(pickups.map((p) => p.label), ["Papier", "Restmüll", "Gelbe Tonne", "Windeltonne"]);
assert.deepStrictEqual(pickups.map((p) => p.days), [1, 1, 3, 8]);

// Filter nach Gemeinde bzw. Entität
assert.deepStrictEqual(make({ municipality: "musterstadt" })._getPickups().map((p) => p.label), ["Papier", "Restmüll", "Windeltonne"]);
assert.deepStrictEqual(make({ entity: "sensor.b_next" })._getPickups().map((p) => p.label), ["Gelbe Tonne"]);

// Unbekannte Art behält Titel, Icon und Farbe aus dem Sensor
assert.strictEqual(pickups.find((p) => p.key === "sonstige").color, "#123456");

// Rückfall auf alte Fraktionssensoren (Installation ohne Übersichtssensor)
const legacy = {
  "sensor.bio": { entity_id: "sensor.bio", state: iso(2), attributes: { waste_key: "bio", waste_type: "Bioabfall", municipality: "Musterstadt" } },
  "sensor.alt": { entity_id: "sensor.alt", state: iso(-1), attributes: { waste_key: "papier", waste_type: "Papier", municipality: "Musterstadt" } },
};
const old = new Card(); old.setConfig({}); old.hass = { states: legacy };
assert.deepStrictEqual(old._getPickups().map((p) => p.label), ["Bioabfall"]);

// Neuaufbau nur bei Änderung der Anzeige
card = make({});
const first = card.shadowRoot.children.length;
let rebuilds = 0;
const orig = card.shadowRoot.replaceChildren.bind(card.shadowRoot);
card.shadowRoot.replaceChildren = () => { rebuilds++; orig(); };
card.hass = { states: { ...states, "sensor.other": { entity_id: "sensor.other", state: "1", attributes: {} } } };
card.hass = { states };
assert.strictEqual(rebuilds, 0, "unrelated state changes must not rebuild the DOM");
states["sensor.b_next"] = overview("sensor.b_next", "Xanten", [{ date: iso(4), days_until: 4, waste: [w("gelb", "Gelbe Tonne")] }]);
card.hass = { states };
assert.strictEqual(rebuilds, 1, "relevant change rebuilds once");

// Konfiguration wird geprüft
assert.throws(() => new Card().setConfig({ max_dates: 99 }));
// Styling API: cards and badges expose CSS custom properties for optional card-mod use.
const cardCss = card.shadowRoot.children[0].textContent;
assert(cardCss.includes("--schoenmackers-card-background"), "waste card exposes background variable");
assert(cardCss.includes("--schoenmackers-item-badge-background"), "waste card exposes waste badge variables");

const StatusCard = defined["schoenmackers-status-card"];
const statusCard = new StatusCard();
statusCard.setConfig({});
statusCard.hass = { states };
const statusCss = statusCard.shadowRoot.children[0].textContent;
assert(statusCss.includes("--schoenmackers-status-card-background"), "status card exposes background variable");
assert(statusCss.includes("--schoenmackers-status-icon-color"), "status card exposes icon color variable");

const RotationBadge = defined["schoenmackers-rotation-badge"];
const rotationBadge = new RotationBadge();
rotationBadge.setConfig({ label: "Zuständigkeit" });
const badgeCss = rotationBadge.shadowRoot.children[0].textContent;
assert(badgeCss.includes("--schoenmackers-badge-background"), "dashboard badge exposes background variable");
assert(badgeCss.includes("--schoenmackers-badge-icon-color"), "dashboard badge exposes icon color variable");
assert.strictEqual(rotationBadge.shadowRoot.children[1].className, "badge", "badge renders its own styleable content");

console.log("OK: card overview/legacy data, filters, memoised rendering");
