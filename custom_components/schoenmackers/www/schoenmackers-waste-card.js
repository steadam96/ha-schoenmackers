/* Schönmackers Waste Card
 * Optional Lovelace card for the Schönmackers Home Assistant integration.
 * Served automatically by the integration (since 0.5.1). Reads the overview
 * sensor "Nächste Abholung"; falls back to the per-fraction sensors.
 */

const WASTE_PRESENTATION = {
  restmuell: { label: "Restmüll", icon: "mdi:trash-can-outline", color: "#616161" },
  bio: { label: "Bioabfall", icon: "mdi:leaf", color: "#388E3C" },
  gelb: { label: "Gelbe Tonne", icon: "mdi:recycle", color: "#D6A500" },
  papier: { label: "Papier", icon: "mdi:newspaper-variant-outline", color: "#1976D2" },
  schadstoffe: { label: "Schadstoffe", icon: "mdi:biohazard", color: "#D84315" },
  tannenbaum: { label: "Tannenbaum", icon: "mdi:pine-tree", color: "#2E7D32" },
  gruenschnitt: { label: "Grünschnitt", icon: "mdi:tree", color: "#558B2F" },
  sperrmuell: { label: "Sperrmüll", icon: "mdi:sofa-outline", color: "#7B1FA2" },
};

class SchoenmackersWasteCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._config = { title: "Müllkalender", max_dates: 5 };
  }

  setConfig(config) {
    if (!config || typeof config !== "object") {
      throw new Error("Bitte eine gültige Konfiguration für die Schönmackers-Karte angeben.");
    }
    const maxDates = Number(config.max_dates ?? 5);
    if (!Number.isInteger(maxDates) || maxDates < 1 || maxDates > 14) {
      throw new Error("max_dates muss eine ganze Zahl zwischen 1 und 14 sein.");
    }
    this._config = {
      title: config.title ?? "Müllkalender",
      municipality: config.municipality ?? "",
      entity: typeof config.entity === "string" ? config.entity : "",
      max_dates: maxDates,
      entity_ids: Array.isArray(config.entity_ids) ? config.entity_ids : null,
    };
    this._signature = null;
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
    this._render();
  }

  getCardSize() {
    return 2 + (this._config.max_dates || 5) * 1.15;
  }

  static getStubConfig() {
    return { title: "Müllkalender", max_dates: 5 };
  }

  static getConfigElement() {
    return document.createElement("schoenmackers-waste-card-editor");
  }

  _parseLocalDate(value) {
    if (!/^\d{4}-\d{2}-\d{2}$/.test(value || "")) return null;
    const [year, month, day] = value.split("-").map(Number);
    const parsed = new Date(year, month - 1, day);
    if (
      parsed.getFullYear() !== year ||
      parsed.getMonth() !== month - 1 ||
      parsed.getDate() !== day
    ) return null;
    return parsed;
  }

  _daysUntil(dateValue) {
    const now = new Date();
    const today = new Date(now.getFullYear(), now.getMonth(), now.getDate());
    const target = new Date(dateValue.getFullYear(), dateValue.getMonth(), dateValue.getDate());
    return Math.round((target.getTime() - today.getTime()) / 86400000);
  }

  _relativeLabel(days) {
    if (days === 0) return "Heute";
    if (days === 1) return "Morgen";
    if (days < 0) return "Vergangen";
    return `In ${days} Tagen`;
  }

  _formatDate(value) {
    return new Intl.DateTimeFormat("de-DE", {
      weekday: "short",
      day: "2-digit",
      month: "short",
    }).format(value);
  }

  _createIcon(icon, color) {
    const element = document.createElement("ha-icon");
    element.setAttribute("icon", icon);
    if (color) element.style.color = color;
    element.setAttribute("aria-hidden", "true");
    return element;
  }

  _isOverview(state) {
    return (
      state.entity_id.startsWith("sensor.") &&
      state.attributes?.kind === "overview" &&
      Array.isArray(state.attributes.upcoming)
    );
  }

  _municipalityMatches(attributes) {
    const wanted = this._config.municipality.trim().toLocaleLowerCase("de-DE");
    return !wanted || String(attributes.municipality || "").toLocaleLowerCase("de-DE") === wanted;
  }

  _getPickups() {
    if (!this._hass) return [];
    const states = Object.values(this._hass.states);
    const overviews = states.filter((state) => {
      if (!this._isOverview(state)) return false;
      if (this._config.entity) return state.entity_id === this._config.entity;
      if (this._config.entity_ids && !this._config.entity_ids.includes(state.entity_id)) return false;
      return this._municipalityMatches(state.attributes);
    });
    if (overviews.length) return this._pickupsFromOverviews(overviews);
    return this._pickupsFromFractionSensors(states);
  }

  _pickupsFromOverviews(overviews) {
    const unique = new Map();
    for (const state of overviews) {
      for (const day of state.attributes.upcoming) {
        const date = this._parseLocalDate(day.date);
        if (!date) continue;
        const days = this._daysUntil(date);
        if (days < 0) continue;
        for (const waste of day.waste || []) {
          const presentation = WASTE_PRESENTATION[waste.key] || {};
          const pickup = {
            key: waste.key,
            municipality: state.attributes.municipality || "",
            label: waste.name || presentation.label || waste.key,
            icon: waste.icon || presentation.icon || "mdi:trash-can-outline",
            color: waste.color || presentation.color || "#757575",
            date,
            days,
          };
          unique.set(`${day.date}|${pickup.key}|${pickup.label}`, pickup);
        }
      }
    }
    return [...unique.values()].sort(
      (a, b) => a.date - b.date || a.label.localeCompare(b.label, "de")
    );
  }

  // Fallback für Installationen ohne Übersichtssensor (vor 0.5.1).
  _pickupsFromFractionSensors(states) {
    const configuredIds = this._config.entity_ids ? new Set(this._config.entity_ids) : null;
    const pickupsByType = new Map();

    for (const state of states) {
      if (!state.entity_id.startsWith("sensor.")) continue;
      if (configuredIds && !configuredIds.has(state.entity_id)) continue;

      const attributes = state.attributes || {};
      const key = attributes.waste_key;
      if (!key || !WASTE_PRESENTATION[key]) continue;
      if (!this._municipalityMatches(attributes)) continue;

      const pickupDate = this._parseLocalDate(state.state);
      if (!pickupDate) continue;
      const days = this._daysUntil(pickupDate);
      if (days < 0) continue;

      const presentation = WASTE_PRESENTATION[key];
      const pickup = {
        key,
        municipality: attributes.municipality || "",
        label: attributes.waste_type || presentation.label,
        icon: attributes.icon || presentation.icon,
        color: attributes.color || presentation.color,
        date: pickupDate,
        days,
      };
      const uniqueKey = `${pickup.municipality.toLocaleLowerCase("de-DE")}:${key}`;
      const existing = pickupsByType.get(uniqueKey);
      if (!existing || pickup.date < existing.date) pickupsByType.set(uniqueKey, pickup);
    }
    return [...pickupsByType.values()].sort(
      (a, b) => a.date - b.date || a.label.localeCompare(b.label, "de")
    );
  }

  _appendStyles() {
    const style = document.createElement("style");
    style.textContent = `
      :host {
        display: block;
        --schoenmackers-card-background: var(--ha-card-background, var(--card-background-color));
        --schoenmackers-card-text-color: var(--primary-text-color);
        --schoenmackers-card-border-radius: var(--ha-card-border-radius, 12px);
        --schoenmackers-card-padding: 18px 20px 14px;
        --schoenmackers-title-color: var(--primary-text-color);
        --schoenmackers-secondary-text-color: var(--secondary-text-color);
        --schoenmackers-divider-color: var(--divider-color);
        --schoenmackers-count-background: var(--secondary-background-color);
        --schoenmackers-count-text-color: var(--secondary-text-color);
        --schoenmackers-item-badge-background: color-mix(in srgb, var(--waste-color, #777) 12%, var(--card-background-color, var(--ha-card-background, white)));
        --schoenmackers-item-badge-text-color: var(--primary-text-color);
        --schoenmackers-item-badge-radius: 999px;
        --schoenmackers-item-badge-padding: 5px 9px 5px 7px;
        --schoenmackers-item-badge-font-size: 0.78rem;
        --schoenmackers-item-icon-color: var(--waste-color, #777);
        --schoenmackers-item-icon-size: 17px;
        --schoenmackers-row-gap: 9px;
      }
      ha-card {
        padding: var(--schoenmackers-card-padding);
        overflow: hidden;
        background: var(--schoenmackers-card-background);
        color: var(--schoenmackers-card-text-color);
        border-radius: var(--schoenmackers-card-border-radius);
      }
      .heading {
        display: flex;
        align-items: flex-start;
        justify-content: space-between;
        gap: 12px;
        margin-bottom: 15px;
      }
      .title {
        color: var(--schoenmackers-title-color);
        font-size: 1.12rem;
        font-weight: 600;
        line-height: 1.35;
      }
      .subtitle {
        color: var(--schoenmackers-secondary-text-color);
        font-size: 0.82rem;
        margin-top: 3px;
      }
      .count {
        flex: 0 0 auto;
        color: var(--schoenmackers-count-text-color);
        background: var(--schoenmackers-count-background);
        border-radius: 999px;
        padding: 5px 9px;
        font-size: 0.75rem;
        white-space: nowrap;
      }
      .date-list { display: grid; gap: var(--schoenmackers-row-gap); }
      .date-row {
        display: grid;
        grid-template-columns: minmax(88px, 112px) minmax(0, 1fr);
        align-items: center;
        gap: 10px;
        padding: 9px 0;
        border-top: 1px solid var(--schoenmackers-divider-color);
      }
      .date-info { min-width: 0; }
      .relative {
        display: block;
        color: var(--schoenmackers-title-color);
        font-size: 0.88rem;
        font-weight: 600;
      }
      .calendar-date {
        display: block;
        color: var(--schoenmackers-secondary-text-color);
        font-size: 0.74rem;
        margin-top: 2px;
        text-transform: capitalize;
      }
      .badges {
        display: flex;
        flex-wrap: wrap;
        justify-content: flex-start;
        gap: 6px;
        min-width: 0;
      }
      .badge {
        --waste-color: #777;
        display: inline-flex;
        align-items: center;
        gap: 6px;
        max-width: 100%;
        border-radius: var(--schoenmackers-item-badge-radius);
        padding: var(--schoenmackers-item-badge-padding);
        background: var(--schoenmackers-item-badge-background);
        color: var(--schoenmackers-item-badge-text-color);
        font-size: var(--schoenmackers-item-badge-font-size);
        line-height: 1.2;
      }
      .badge ha-icon {
        --mdc-icon-size: var(--schoenmackers-item-icon-size);
        color: var(--schoenmackers-item-icon-color);
        flex: 0 0 auto;
      }
      .badge-label {
        overflow: hidden;
        text-overflow: ellipsis;
        white-space: nowrap;
      }
      .empty {
        color: var(--schoenmackers-secondary-text-color);
        font-size: 0.9rem;
        padding: 12px 0 5px;
      }
      .more {
        border-top: 1px solid var(--schoenmackers-divider-color);
        color: var(--schoenmackers-secondary-text-color);
        font-size: 0.78rem;
        padding-top: 10px;
        margin-top: 8px;
      }
      @media (max-width: 420px) {
        ha-card { padding: var(--schoenmackers-card-padding-mobile, 16px); }
        .date-row { grid-template-columns: 82px minmax(0, 1fr); gap: 7px; }
        .badge { font-size: var(--schoenmackers-item-badge-font-size-mobile, 0.74rem); padding: var(--schoenmackers-item-badge-padding-mobile, 5px 7px); }
      }
    `
    this.shadowRoot.append(style);
  }

  _render() {
    if (!this.shadowRoot || !this._hass) return;
    const pickups = this._getPickups();
    // `hass` wird bei jeder Zustandsänderung in Home Assistant gesetzt; das DOM
    // wird nur neu aufgebaut, wenn sich etwas an der Anzeige ändert.
    const signature = JSON.stringify([
      this._config,
      new Date().toDateString(),
      pickups.map((p) => [p.date.getTime(), p.key, p.label, p.icon, p.color, p.municipality]),
    ]);
    if (signature === this._signature) return;
    this._signature = signature;

    this.shadowRoot.replaceChildren();
    this._appendStyles();

    const card = document.createElement("ha-card");
    const groups = new Map();

    for (const pickup of pickups) {
      const key = [
        pickup.date.getFullYear(),
        String(pickup.date.getMonth() + 1).padStart(2, "0"),
        String(pickup.date.getDate()).padStart(2, "0"),
      ].join("-");
      if (!groups.has(key)) groups.set(key, []);
      groups.get(key).push(pickup);
    }

    const allDays = [...groups.entries()].sort((a, b) => a[0].localeCompare(b[0]));
    const shownDays = allDays.slice(0, this._config.max_dates);
    const municipality = this._config.municipality ||
      pickups[0]?.municipality ||
      "Deine Abfuhrtermine";

    const heading = document.createElement("div");
    heading.className = "heading";
    const headingText = document.createElement("div");
    const title = document.createElement("div");
    title.className = "title";
    title.textContent = this._config.title;
    const subtitle = document.createElement("div");
    subtitle.className = "subtitle";
    subtitle.textContent = municipality;
    headingText.append(title, subtitle);
    const count = document.createElement("span");
    count.className = "count";
    count.textContent = `${allDays.length} ${allDays.length === 1 ? "Abholtag" : "Abholtage"}`;
    heading.append(headingText, count);
    card.append(heading);

    if (shownDays.length === 0) {
      const empty = document.createElement("div");
      empty.className = "empty";
      empty.textContent = "Aktuell sind keine kommenden Abholtermine vorhanden.";
      card.append(empty);
    } else {
      const dateList = document.createElement("div");
      dateList.className = "date-list";

      for (const [isoDate, dayPickups] of shownDays) {
        const dateValue = this._parseLocalDate(isoDate);
        const days = this._daysUntil(dateValue);
        const row = document.createElement("div");
        row.className = "date-row";

        const dateInfo = document.createElement("div");
        dateInfo.className = "date-info";
        const relative = document.createElement("span");
        relative.className = "relative";
        relative.textContent = this._relativeLabel(days);
        const dateLabel = document.createElement("span");
        dateLabel.className = "calendar-date";
        dateLabel.textContent = this._formatDate(dateValue);
        dateInfo.append(relative, dateLabel);

        const badges = document.createElement("div");
        badges.className = "badges";
        for (const pickup of dayPickups) {
          const badge = document.createElement("span");
          badge.className = "badge";
          badge.style.setProperty("--waste-color", pickup.color);
          badge.append(this._createIcon(pickup.icon));
          const label = document.createElement("span");
          label.className = "badge-label";
          label.textContent = pickup.label;
          badge.append(label);
          badges.append(badge);
        }
        row.append(dateInfo, badges);
        dateList.append(row);
      }
      card.append(dateList);

      if (allDays.length > shownDays.length) {
        const more = document.createElement("div");
        more.className = "more";
        more.textContent = `Weitere ${allDays.length - shownDays.length} Abholtage im Kalender`;
        card.append(more);
      }
    }

    this.shadowRoot.append(card);
  }
}

class SchoenmackersWasteCardEditor extends HTMLElement {
  setConfig(config) {
    this._config = config;
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
    if (this._form) this._form.hass = hass;
  }

  _render() {
    if (!this._form) {
      this._form = document.createElement("ha-form");
      this._form.computeLabel = (schema) => EDITOR_LABELS[schema.name] || schema.name;
      this._form.addEventListener("value-changed", (event) => {
        event.stopPropagation();
        this._config = event.detail.value;
        this.dispatchEvent(
          new CustomEvent("config-changed", {
            detail: { config: this._config },
            bubbles: true,
            composed: true,
          })
        );
      });
      this.append(this._form);
    }
    this._form.hass = this._hass;
    this._form.schema = [
      { name: "title", selector: { text: {} } },
      { name: "entity", selector: { entity: { domain: "sensor" } } },
      { name: "max_dates", selector: { number: { min: 1, max: 14, mode: "box" } } },
    ];
    this._form.data = this._config;
  }
}

const EDITOR_LABELS = {
  title: "Titel",
  entity: "Sensor „Nächste Abholung“ (leer = automatisch)",
  max_dates: "Anzahl Abholtage",
};

if (!customElements.get("schoenmackers-waste-card-editor")) {
  customElements.define("schoenmackers-waste-card-editor", SchoenmackersWasteCardEditor);
}

if (!customElements.get("schoenmackers-waste-card")) {
  customElements.define("schoenmackers-waste-card", SchoenmackersWasteCard);
}

window.customCards = window.customCards || [];
if (!window.customCards.some((card) => card.type === "schoenmackers-waste-card")) {
  window.customCards.push({
    type: "schoenmackers-waste-card",
    name: "Schönmackers Müllkalender",
    description: "Kompakte Übersicht der nächsten Schönmackers-Abholtermine.",
    preview: true,
  });
}


/* ---------------------------------------------------------------------------
 * Compact status card and dashboard badges
 * ------------------------------------------------------------------------- */

function schoenmackersParseDate(value) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value || "")) return null;
  const parts = value.split("-").map(Number);
  const parsed = new Date(parts[0], parts[1] - 1, parts[2]);
  if (
    parsed.getFullYear() !== parts[0] ||
    parsed.getMonth() !== parts[1] - 1 ||
    parsed.getDate() !== parts[2]
  ) return null;
  return parsed;
}

function schoenmackersDaysUntil(value) {
  const now = new Date();
  const today = new Date(now.getFullYear(), now.getMonth(), now.getDate());
  const target = new Date(value.getFullYear(), value.getMonth(), value.getDate());
  return Math.round((target.getTime() - today.getTime()) / 86400000);
}

function schoenmackersRelativeDate(value) {
  const days = schoenmackersDaysUntil(value);
  if (days === 0) return "Heute";
  if (days === 1) return "Morgen";
  if (days < 0) return "Vergangen";
  return "In " + days + " Tagen";
}

function schoenmackersFormatDate(value) {
  return new Intl.DateTimeFormat("de-DE", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
  }).format(value);
}

function schoenmackersGetRotationState(hass, entityId) {
  if (!hass) return null;
  if (entityId) return hass.states[entityId] || null;
  return Object.values(hass.states || {}).find((state) => {
    const attributes = state.attributes || {};
    return (
      state.entity_id.includes("responsibility_rotation") ||
      (attributes.my_party !== undefined && attributes.next_my_turn !== undefined)
    );
  }) || null;
}

function schoenmackersGetNextPickup(hass, config) {
  if (!hass) return { available: false, items: [] };
  const wantedEntity = config.entity || config.pickup_entity || "";
  const wantedMunicipality = String(config.municipality || "").trim().toLocaleLowerCase("de-DE");
  const configuredIds = Array.isArray(config.entity_ids) ? new Set(config.entity_ids) : null;

  const overviews = Object.values(hass.states || {}).filter((state) => {
    if (!state.entity_id.startsWith("sensor.")) return false;
    if (state.attributes?.kind !== "overview" || !Array.isArray(state.attributes.upcoming)) return false;
    if (wantedEntity && state.entity_id !== wantedEntity) return false;
    if (configuredIds && !configuredIds.has(state.entity_id)) return false;
    const municipality = String(state.attributes.municipality || "").toLocaleLowerCase("de-DE");
    return !wantedMunicipality || municipality === wantedMunicipality;
  });

  if (!overviews.length) return { available: false, items: [] };

  let firstDate = null;
  let firstDateString = null;
  const items = [];
  const seen = new Set();
  const municipalities = new Set();

  for (const state of overviews) {
    const municipality = String(state.attributes.municipality || "");
    for (const day of state.attributes.upcoming) {
      const parsed = schoenmackersParseDate(day.date);
      if (!parsed || schoenmackersDaysUntil(parsed) < 0) continue;
      if (firstDateString === null || day.date < firstDateString) {
        firstDate = parsed;
        firstDateString = day.date;
        items.length = 0;
        seen.clear();
        municipalities.clear();
      }
      if (day.date !== firstDateString) continue;
      if (municipality) municipalities.add(municipality);
      for (const waste of day.waste || []) {
        const unique = String(waste.key || waste.name || "") + "|" + String(waste.name || "");
        if (seen.has(unique)) continue;
        seen.add(unique);
        items.push({
          key: waste.key || "",
          name: waste.name || waste.key || "Abfall",
          icon: waste.icon || "mdi:trash-can-outline",
          color: waste.color || "#757575",
        });
      }
    }
  }

  return {
    available: true,
    empty: firstDate === null,
    date: firstDate,
    dateString: firstDateString,
    items,
    municipalities: [...municipalities],
  };
}

function schoenmackersWasteSummary(items, limit) {
  if (!items.length) return "Keine Abholung";
  const names = items.map((item) => item.name);
  const shown = names.slice(0, limit || 2);
  if (names.length > shown.length) shown.push("+" + (names.length - shown.length));
  return shown.join(" + ");
}

function schoenmackersAddBadge(host, label, content, icon, color, title) {
  if (!host.shadowRoot) host.attachShadow({ mode: "open" });
  const style = document.createElement("style");
  style.textContent = `
    :host {
      display: inline-flex;
      max-width: 100%;
      --schoenmackers-badge-background: color-mix(in srgb, var(--schoenmackers-badge-color, var(--schoenmackers-badge-default-color, var(--secondary-text-color))) 14%, var(--card-background-color, var(--ha-card-background, white)));
      --schoenmackers-badge-text-color: var(--primary-text-color);
      --schoenmackers-badge-icon-color: var(--schoenmackers-badge-color, var(--schoenmackers-badge-default-color, var(--secondary-text-color)));
      --schoenmackers-badge-border-radius: 999px;
      --schoenmackers-badge-padding: 5px 10px;
      --schoenmackers-badge-font-size: 0.8rem;
      --schoenmackers-badge-icon-size: 18px;
      --schoenmackers-badge-gap: 6px;
      --schoenmackers-badge-label-color: var(--secondary-text-color);
    }
    .badge {
      display: inline-flex;
      align-items: center;
      gap: var(--schoenmackers-badge-gap);
      max-width: 100%;
      box-sizing: border-box;
      border-radius: var(--schoenmackers-badge-border-radius);
      padding: var(--schoenmackers-badge-padding);
      background: var(--schoenmackers-badge-background);
      color: var(--schoenmackers-badge-text-color);
      font-size: var(--schoenmackers-badge-font-size);
      line-height: 1.25;
    }
    .badge-label {
      color: var(--schoenmackers-badge-label-color);
      white-space: nowrap;
    }
    .badge-content {
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }
    ha-icon {
      color: var(--schoenmackers-badge-icon-color);
      --mdc-icon-size: var(--schoenmackers-badge-icon-size);
      flex: 0 0 auto;
    }
  `;
  const badge = document.createElement("span");
  badge.className = "badge";
  badge.style.setProperty("--schoenmackers-badge-default-color", color || "var(--secondary-text-color)");
  if (title) badge.title = title;
  if (label) {
    const labelElement = document.createElement("span");
    labelElement.className = "badge-label";
    labelElement.textContent = label;
    badge.append(labelElement);
  }
  const iconElement = document.createElement("ha-icon");
  iconElement.setAttribute("icon", icon || "mdi:calendar");
  iconElement.setAttribute("aria-hidden", "true");
  badge.append(iconElement);
  const contentElement = document.createElement("span");
  contentElement.className = "badge-content";
  contentElement.textContent = content || "Nicht verfügbar";
  badge.append(contentElement);
  badge.setAttribute("aria-label", [label, content].filter(Boolean).join(": "));
  host.shadowRoot.replaceChildren(style, badge);
}

class SchoenmackersRotationBadge extends HTMLElement {
  setConfig(config) {
    this._config = config || {};
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
    this._render();
  }

  static getStubConfig() {
    return { label: "Zuständigkeit" };
  }

  _render() {
    const state = schoenmackersGetRotationState(this._hass, this._config?.entity);
    if (!state) {
      schoenmackersAddBadge(this, this._config?.label || "Zuständigkeit",
        this._hass ? "Sensor nicht gefunden" : "Partei", "mdi:account-question-outline",
        "var(--secondary-text-color)");
      return;
    }
    const attributes = state.attributes || {};
    let content = state.state || "Nicht verfügbar";
    let icon = "mdi:account-switch";
    let color = "var(--secondary-text-color)";
    if (attributes.enabled === false || content === "Deaktiviert") {
      content = "Deaktiviert";
      icon = "mdi:account-off-outline";
    } else if (attributes.valid === false) {
      content = "Konfiguration prüfen";
      icon = "mdi:alert-circle-outline";
    } else if (attributes.is_my_turn === true) {
      content = "Du bist dran";
      icon = "mdi:account-check";
      color = "var(--success-color, #2e7d32)";
    } else if (attributes.active_party !== undefined && attributes.active_party !== null) {
      content = "Partei " + attributes.active_party;
      icon = "mdi:account-switch";
    }
    const next = attributes.next_my_turn
      ? "Deine nächste Zuständigkeit: " + attributes.next_my_turn
      : "";
    schoenmackersAddBadge(this, this._config?.label || "Zuständigkeit",
      content, icon, color, next);
  }
}

class SchoenmackersPickupBadge extends HTMLElement {
  setConfig(config) {
    this._config = config || {};
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
    this._render();
  }

  static getStubConfig() {
    return { label: "Nächste Tonne" };
  }

  _render() {
    const pickup = schoenmackersGetNextPickup(this._hass, this._config || {});
    if (!pickup.available) {
      schoenmackersAddBadge(this, this._config?.label || "Nächste Tonne",
        this._hass ? "Sensor nicht gefunden" : "Abholung",
        "mdi:calendar-alert", "var(--secondary-text-color)");
      return;
    }
    if (pickup.empty) {
      schoenmackersAddBadge(this, this._config?.label || "Nächste Tonne",
        "Keine Abholung geplant", "mdi:calendar-check",
        "var(--secondary-text-color)");
      return;
    }
    const summary = schoenmackersWasteSummary(pickup.items, 2);
    const relative = schoenmackersRelativeDate(pickup.date);
    const content = summary + " · " + relative;
    const icon = pickup.items.length === 1
      ? pickup.items[0].icon
      : "mdi:trash-can-multiple-outline";
    const color = pickup.items.length === 1
      ? pickup.items[0].color
      : "var(--secondary-text-color)";
    const places = pickup.municipalities.length
      ? " · " + pickup.municipalities.join(", ")
      : "";
    schoenmackersAddBadge(this, this._config?.label || "Nächste Tonne",
      content, icon, color,
      schoenmackersFormatDate(pickup.date) + places);
  }
}

class SchoenmackersStatusCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._config = { title: "Schönmackers – Status" };
  }

  setConfig(config) {
    this._config = {
      title: config.title ?? "Schönmackers – Status",
      rotation_entity: config.rotation_entity || "",
      pickup_entity: config.pickup_entity || "",
      municipality: config.municipality || "",
      show_rotation: config.show_rotation !== false,
      show_pickup: config.show_pickup !== false,
    };
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
    this._render();
  }

  getCardSize() {
    return 2;
  }

  static getStubConfig() {
    return { title: "Schönmackers – Status" };
  }

  static getConfigElement() {
    return document.createElement("schoenmackers-status-card-editor");
  }

  _appendIcon(parent, icon) {
    const element = document.createElement("ha-icon");
    element.setAttribute("icon", icon);
    parent.append(element);
  }

  _render() {
    if (!this.shadowRoot || !this._hass || !this._config) return;
    const style = document.createElement("style");
    style.textContent = [
      ":host{display:block;--schoenmackers-status-card-background:var(--ha-card-background,var(--card-background-color));--schoenmackers-status-card-text-color:var(--primary-text-color);--schoenmackers-status-card-radius:var(--ha-card-border-radius,12px);--schoenmackers-status-card-padding:14px 16px;--schoenmackers-status-title-color:var(--primary-text-color);--schoenmackers-status-secondary-color:var(--secondary-text-color);--schoenmackers-status-icon-color:var(--secondary-text-color);--schoenmackers-status-row-gap:12px;}",
      "ha-card{padding:var(--schoenmackers-status-card-padding);background:var(--schoenmackers-status-card-background);color:var(--schoenmackers-status-card-text-color);border-radius:var(--schoenmackers-status-card-radius);}",
      ".title{font-weight:600;font-size:1rem;margin-bottom:12px;color:var(--schoenmackers-status-title-color);}",
      ".rows{display:grid;gap:var(--schoenmackers-status-row-gap);}",
      ".row{display:grid;grid-template-columns:30px minmax(0,1fr);gap:10px;align-items:center;}",
      ".icon{display:flex;align-items:center;justify-content:center;color:var(--schoenmackers-status-icon-color);}",
      ".icon ha-icon{--mdc-icon-size:22px;}",
      ".label{font-size:.76rem;color:var(--schoenmackers-status-secondary-color);}",
      ".value{font-size:.94rem;font-weight:600;color:var(--schoenmackers-status-title-color);margin-top:2px;}",
      ".detail{font-size:.78rem;color:var(--schoenmackers-status-secondary-color);margin-top:2px;}",
    ].join("\n");

    const card = document.createElement("ha-card");
    const title = document.createElement("div");
    title.className = "title";
    title.textContent = this._config.title;
    card.append(title);
    const rows = document.createElement("div");
    rows.className = "rows";

    if (this._config.show_rotation) {
      const rotation = schoenmackersGetRotationState(this._hass, this._config.rotation_entity);
      const attributes = rotation?.attributes || {};
      const value = rotation?.state || "Rotation nicht gefunden";
      let detail = "";
      if (attributes.enabled === false || value === "Deaktiviert") {
        detail = "Die Zuständigkeitsrotation ist ausgeschaltet.";
      } else if (attributes.valid === false) {
        detail = "Bitte die Rotationseinstellungen prüfen.";
      } else if (attributes.is_my_turn === true) {
        const since = schoenmackersParseDate(attributes.my_turn_since);
        detail = since
          ? "Du bist seit " + schoenmackersFormatDate(since) + " zuständig."
          : "Deine Partei ist aktuell zuständig.";
      } else if (attributes.next_my_turn) {
        const next = schoenmackersParseDate(attributes.next_my_turn);
        detail = next ? "Deine nächste Runde: " + schoenmackersFormatDate(next) : "";
      }
      rows.append(this._makeRow("mdi:account-switch", "Zuständigkeit", value, detail));
    }

    if (this._config.show_pickup) {
      const pickup = schoenmackersGetNextPickup(this._hass, {
        entity: this._config.pickup_entity,
        municipality: this._config.municipality,
      });
      let value = "Abholsensor nicht gefunden";
      let detail = "";
      let icon = "mdi:calendar-alert";
      if (pickup.available && pickup.empty) {
        value = "Keine Abholung geplant";
        icon = "mdi:calendar-check";
      } else if (pickup.available && pickup.date) {
        value = schoenmackersWasteSummary(pickup.items, 3);
        detail = schoenmackersRelativeDate(pickup.date) + " · " + schoenmackersFormatDate(pickup.date);
        icon = pickup.items.length === 1 ? pickup.items[0].icon : "mdi:trash-can-multiple-outline";
      }
      rows.append(this._makeRow(icon, "Nächste Abholung", value, detail));
    }

    card.append(rows);
    this.shadowRoot.replaceChildren(style, card);
  }

  _makeRow(icon, labelText, valueText, detailText) {
    const row = document.createElement("div");
    row.className = "row";
    const iconWrap = document.createElement("div");
    iconWrap.className = "icon";
    this._appendIcon(iconWrap, icon);
    const content = document.createElement("div");
    const label = document.createElement("div");
    label.className = "label";
    label.textContent = labelText;
    const value = document.createElement("div");
    value.className = "value";
    value.textContent = valueText;
    content.append(label, value);
    if (detailText) {
      const detail = document.createElement("div");
      detail.className = "detail";
      detail.textContent = detailText;
      content.append(detail);
    }
    row.append(iconWrap, content);
    return row;
  }
}

class SchoenmackersStatusCardEditor extends HTMLElement {
  setConfig(config) {
    this._config = config;
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
    if (this._form) this._form.hass = hass;
  }

  _render() {
    if (!this._form) {
      this._form = document.createElement("ha-form");
      this._form.computeLabel = (schema) => ({
        title: "Titel",
        rotation_entity: "Zuständigkeits-Sensor",
        pickup_entity: "Sensor „Nächste Abholung“",
        municipality: "Gemeinde-Filter",
        show_rotation: "Zuständigkeit anzeigen",
        show_pickup: "Nächste Abholung anzeigen",
      })[schema.name] || schema.name;
      this._form.addEventListener("value-changed", (event) => {
        event.stopPropagation();
        this._config = event.detail.value;
        this.dispatchEvent(new CustomEvent("config-changed", {
          detail: { config: this._config },
          bubbles: true,
          composed: true,
        }));
      });
      this.append(this._form);
    }
    this._form.hass = this._hass;
    this._form.schema = [
      { name: "title", selector: { text: {} } },
      { name: "rotation_entity", selector: { entity: { domain: "sensor" } } },
      { name: "pickup_entity", selector: { entity: { domain: "sensor" } } },
      { name: "municipality", selector: { text: {} } },
      { name: "show_rotation", selector: { boolean: {} } },
      { name: "show_pickup", selector: { boolean: {} } },
    ];
    this._form.data = this._config || {};
  }
}

if (!customElements.get("schoenmackers-status-card-editor")) {
  customElements.define("schoenmackers-status-card-editor", SchoenmackersStatusCardEditor);
}
if (!customElements.get("schoenmackers-status-card")) {
  customElements.define("schoenmackers-status-card", SchoenmackersStatusCard);
}
if (!customElements.get("schoenmackers-rotation-badge")) {
  customElements.define("schoenmackers-rotation-badge", SchoenmackersRotationBadge);
}
if (!customElements.get("schoenmackers-pickup-badge")) {
  customElements.define("schoenmackers-pickup-badge", SchoenmackersPickupBadge);
}

window.customCards = window.customCards || [];
if (!window.customCards.some((card) => card.type === "schoenmackers-status-card")) {
  window.customCards.push({
    type: "schoenmackers-status-card",
    name: "Schönmackers Status",
    description: "Kompakte Übersicht der nächsten Abholung und der Haushaltszuständigkeit.",
    preview: true,
  });
}

window.customBadges = window.customBadges || [];
if (!window.customBadges.some((badge) => badge.type === "schoenmackers-rotation-badge")) {
  window.customBadges.push({
    type: "schoenmackers-rotation-badge",
    name: "Schönmackers Zuständigkeit",
    description: "Zeigt die aktuell verantwortliche Partei und deine nächste Runde.",
    preview: true,
    documentationURL: "https://github.com/steadam96/ha-schoenmackers#lovelace-badges",
  });
}
if (!window.customBadges.some((badge) => badge.type === "schoenmackers-pickup-badge")) {
  window.customBadges.push({
    type: "schoenmackers-pickup-badge",
    name: "Schönmackers nächste Tonne",
    description: "Zeigt, welche Müllarten als Nächstes abgeholt werden.",
    preview: true,
    documentationURL: "https://github.com/steadam96/ha-schoenmackers#lovelace-badges",
  });
}
