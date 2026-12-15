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
    element.style.color = color;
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
      :host { display: block; }
      ha-card {
        padding: 18px 20px 14px;
        overflow: hidden;
      }
      .heading {
        display: flex;
        align-items: flex-start;
        justify-content: space-between;
        gap: 12px;
        margin-bottom: 15px;
      }
      .title {
        color: var(--primary-text-color);
        font-size: 1.12rem;
        font-weight: 600;
        line-height: 1.35;
      }
      .subtitle {
        color: var(--secondary-text-color);
        font-size: 0.82rem;
        margin-top: 3px;
      }
      .count {
        flex: 0 0 auto;
        color: var(--secondary-text-color);
        background: var(--secondary-background-color);
        border-radius: 999px;
        padding: 5px 9px;
        font-size: 0.75rem;
        white-space: nowrap;
      }
      .date-list { display: grid; gap: 9px; }
      .date-row {
        display: grid;
        grid-template-columns: minmax(88px, 112px) minmax(0, 1fr);
        align-items: center;
        gap: 10px;
        padding: 9px 0;
        border-top: 1px solid var(--divider-color);
      }
      .date-info { min-width: 0; }
      .relative {
        display: block;
        color: var(--primary-text-color);
        font-size: 0.88rem;
        font-weight: 600;
      }
      .calendar-date {
        display: block;
        color: var(--secondary-text-color);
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
        border-radius: 999px;
        padding: 5px 9px 5px 7px;
        background: color-mix(in srgb, var(--waste-color) 12%, var(--card-background-color, var(--ha-card-background, white)));
        color: var(--primary-text-color);
        font-size: 0.78rem;
        line-height: 1.2;
      }
      .badge ha-icon {
        --mdc-icon-size: 17px;
        flex: 0 0 auto;
      }
      .badge-label {
        overflow: hidden;
        text-overflow: ellipsis;
        white-space: nowrap;
      }
      .empty {
        color: var(--secondary-text-color);
        font-size: 0.9rem;
        padding: 12px 0 5px;
      }
      .more {
        border-top: 1px solid var(--divider-color);
        color: var(--secondary-text-color);
        font-size: 0.78rem;
        padding-top: 10px;
        margin-top: 8px;
      }
      @media (max-width: 420px) {
        ha-card { padding: 16px; }
        .date-row { grid-template-columns: 82px minmax(0, 1fr); gap: 7px; }
        .badge { font-size: 0.74rem; padding: 5px 7px; }
      }
    `;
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
          badge.append(this._createIcon(pickup.icon, pickup.color));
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
