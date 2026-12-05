/**
 * BreezeSG — Sensory & Micro-Climate Experience Navigation for Singapore
 * Main Frontend Application Controller (`public/app.js`)
 *
 * Connects the Google Maps M3 UI shell (`index.html` / `styles.css`),
 * `BreezeMapController` (`./map.js`), and the Singapore Gov MCP & Routing backend.
 */

import { BreezeMapController } from './map.js';

// Crisp Google Maps + Material Design 3 semantic environment palette
const ENV_GOOGLEY_COLORS = {
  mrt_transit: '#005EC4',       // Singapore MRT Underground Rail (overridden per official line color)
  aircon_mall: '#1A73E8',       // Google Blue — Air-Con Mall / Underpass
  tree_canopy: '#1E8E3E',       // Google Green — NParks Tree Canopy
  waterfront: '#039BE5',        // Light Blue — Breezy Waterfront View
  five_foot_way: '#F9AB00',     // Google Amber — Shophouse Five-Foot Way
  sheltered_linkway: '#9334E6', // Google Purple — LTA Sheltered Linkway
  urban_street: '#FA7B17',      // Google Orange — Urban Sidewalk
  sun_exposed: '#EA4335',       // Google Red — Sun-Exposed Crossing
};
const GOOGLE_ENV_COLORS = ENV_GOOGLEY_COLORS;

const GOOGLE_ROUTE_ACCENTS = {
  hybrid_mrt: '#005EC4',
  custom_match: '#1A73E8',
  cool_sheltered: '#9334E6',
  scenic_heritage: '#1E8E3E',
};

const PITSTOP_ICONS = {
  kopi: '☕',
  cafe: '☕',
  hawker: '🍜',
  food: '🍜',
  shops: '🛍️',
  retail: '🛍️',
  viewpoint: '📸',
  view: '📸',
};

const SLIDER_KEYS = ['coolness', 'shade', 'views', 'shops', 'quiet'];

const FALLBACK_PRESET = {
  id: 'bugis_raffles_cool',
  label: 'Bugis → Raffles Place (Cool Kopi & Bay View)',
  origin: { name: 'Bugis MRT / Bugis Junction', lat: 1.3006, lng: 103.8558 },
  destination: { name: 'Raffles Place MRT', lat: 1.2839, lng: 103.8515 },
  prompt:
    'Keep me cool in air-con malls and shaded linkways, grab traditional kopi along the way, and catch a waterfront bay view.',
  sliders: { coolness: 88, shade: 90, views: 78, shops: 75, quiet: 45 },
};

const STORAGE_KEYS = {
  onemapToken: 'onemap_token',
  geminiKey: 'gemini_api_key',
  ltaKey: 'lta_account_key',
};

// Application state
const state = {
  basemapStyle: 'Default', // Daylight Google Maps M3 default
  travelMode: 'multimodal', // 'multimodal' | 'walk' | 'transit'
  colorLens: 'env',        // 'env' | 'temp' | 'shade' | 'views'
  timelineMetric: 'temp',  // 'temp' | 'shade' | 'views' | 'shops'
  zonesVisible: true,
  stationsVisible: false,
  baselineVisible: true,
  taxisVisible: false,
  pickMode: null,          // 'origin' | 'destination' | null
  weatherOverride: null,   // null | 'scorcher' | 'downpour' | 'evening'

  presets: [],
  activePresetId: null,
  zones: [],
  tempStations: [],
  taxis: [],
  transportContext: null,
  places: [],

  origin: { ...FALLBACK_PRESET.origin },
  destination: { ...FALLBACK_PRESET.destination },
  prompt: FALLBACK_PRESET.prompt,
  sliders: { ...FALLBACK_PRESET.sliders },

  routePayload: null,
  selectedRouteId: null,
  hoveredSegIndex: null,

  mcpTraces: [],
  mcpApis: [],
  mcpConnected: true,

  onemapToken: '',
  geminiApiKey: '',
  ltaAccountKey: '',
};

let mapCtrl = null;
let routeRequestSeq = 0;
let sliderDebounceTimer = null;
const searchTimers = { origin: null, destination: null };
const searchSeq = { origin: 0, destination: 0 };

// ---------------------------------------------------------------------------
// Safe DOM & Storage Utilities
// ---------------------------------------------------------------------------

function $id(id) {
  return typeof document !== 'undefined' ? document.getElementById(id) : null;
}

function escapeHtml(value) {
  if (value === null || value === undefined) return '';
  return String(value)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

function clamp(num, min, max) {
  return Math.max(min, Math.min(max, num));
}

function readStorage(key) {
  try {
    return window.localStorage.getItem(key) || '';
  } catch {
    return '';
  }
}

function writeStorage(key, value) {
  try {
    if (value) {
      window.localStorage.setItem(key, value);
    } else {
      window.localStorage.removeItem(key);
    }
  } catch {
    // Ignore storage quota / privacy mode restrictions
  }
}

/**
 * Prepends zero-specificity (`:where(...)`) structural defaults so any inner elements
 * rendered dynamically look crisp in Google M3 daylight style while yielding 100%
 * to rules defined in `/styles.css`.
 */
function injectZeroSpecificityFallbacks() {
  if (typeof document === 'undefined' || $id('breeze-app-fallback-styles')) return;
  const style = document.createElement('style');
  style.id = 'breeze-app-fallback-styles';
  style.textContent = `
    :where(.hidden) { display: none !important; }
    :where(.autocomplete-dropdown) { display: none; }
    :where(.autocomplete-dropdown.open) { display: block; }
    :where(.autocomplete-item) {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      width: 100%;
      text-align: left;
      padding: 9px 12px;
      border: none;
      background: transparent;
      cursor: pointer;
      font: inherit;
      color: inherit;
    }
    :where(.autocomplete-item:hover, .autocomplete-item:focus-visible) {
      background: rgba(26, 115, 232, 0.08);
      outline: none;
    }
    :where(.ac-item-main) {
      display: flex;
      flex-direction: column;
      min-width: 0;
      gap: 2px;
    }
    :where(.ac-item-name) {
      font-weight: 600;
      font-size: 13px;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }
    :where(.ac-item-sub) {
      font-size: 11.5px;
      opacity: 0.72;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }
    :where(.ac-item-badge) {
      font-size: 10px;
      font-weight: 600;
      padding: 2px 6px;
      border-radius: 999px;
      background: rgba(26, 115, 232, 0.1);
      color: #1A73E8;
      flex-shrink: 0;
    }
    :where(.route-card) {
      cursor: pointer;
      border-left: 4px solid var(--route-accent, #1A73E8);
      transition: transform 0.15s ease, box-shadow 0.15s ease, border-color 0.15s ease;
    }
    :where(.route-card-header) {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      margin-bottom: 4px;
    }
    :where(.route-card-meta-primary) {
      display: flex;
      align-items: baseline;
      justify-content: space-between;
      gap: 8px;
      margin: 6px 0;
    }
    :where(.route-card-pills, .route-highlights) {
      display: flex;
      flex-wrap: wrap;
      gap: 5px;
      margin-top: 6px;
    }
    :where(.timeline-bars-track) {
      display: flex;
      align-items: flex-end;
      gap: 3px;
      height: 52px;
      width: 100%;
    }
    :where(.timeline-seg-bar) {
      flex: 1 1 0%;
      min-width: 4px;
      border-radius: 4px 4px 2px 2px;
      cursor: pointer;
      transition: height 0.22s ease, transform 0.12s ease, filter 0.12s ease, opacity 0.15s ease;
    }
    :where(.timeline-seg-bar.active, .timeline-seg-bar:hover, .timeline-seg-bar:focus-visible) {
      transform: scaleY(1.06);
      filter: brightness(1.08);
      box-shadow: 0 0 0 2px #1A73E8;
      outline: none;
      z-index: 2;
    }
    :where(.hover-detail-card) {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 6px 10px;
      font-size: 12.5px;
    }
    :where(.pitstop-chip) {
      display: inline-flex;
      align-items: center;
      gap: 5px;
      cursor: pointer;
    }
  `;
  document.head.prepend(style);
}

// ---------------------------------------------------------------------------
// Color & Payload Normalization (Google Maps M3 Daylight Palette)
// ---------------------------------------------------------------------------

function getGoogleEnvColor(envType, fallback = '#1A73E8', segColor = null) {
  if (envType === 'mrt_transit') {
    return segColor || ENV_GOOGLEY_COLORS.mrt_transit || fallback;
  }
  return ENV_GOOGLEY_COLORS[envType] || segColor || fallback;
}

function getLensSegmentColor(seg, lens = state.colorLens) {
  if (!seg) return '#1A73E8';
  switch (lens) {
    case 'temp': {
      const t = Number(seg.feels_like_c ?? 29);
      if (t <= 25) return '#1A73E8';   // Crisp Air-Con / 22°C MRT Blue
      if (t <= 28.8) return '#1E8E3E'; // Comfortable Canopy Green
      if (t <= 31.5) return '#F9AB00'; // Warm Amber
      return '#EA4335';                // Hot Exposed Red
    }
    case 'shade': {
      const s = Number(seg.shade_pct ?? 0);
      if (s >= 85) return '#1A73E8';
      if (s >= 70) return '#1E8E3E';
      if (s >= 50) return '#F9AB00';
      return '#EA4335';
    }
    case 'views': {
      const v = Number(seg.views_score ?? 0);
      if (v >= 85) return '#1E8E3E';
      if (v >= 70) return '#039BE5';
      if (v >= 55) return '#9334E6';
      return '#80868B';
    }
    case 'env':
    default:
      return getGoogleEnvColor(seg.env_type, '#1A73E8', seg.color);
  }
}

function normalizeRoutePayload(payload) {
  if (!payload || typeof payload !== 'object') return payload;
  const routes = Array.isArray(payload.routes)
    ? payload.routes.map((route, idx) => {
        const lineColor = route.transit_leg?.line_color || null;
        const segments = Array.isArray(route.segments)
          ? route.segments.map((seg, sIdx) => {
              const preferredMrtColor =
                seg.env_type === 'mrt_transit' ? seg.color || lineColor : seg.color;
              return {
                ...seg,
                index: Number.isInteger(seg.index) ? seg.index : sIdx,
                color: getGoogleEnvColor(seg.env_type, '#1A73E8', preferredMrtColor),
              };
            })
          : [];

        const fallbackAccents = ['#1A73E8', '#9334E6', '#1E8E3E'];
        const accent =
          (route.id === 'hybrid_mrt' && lineColor) ||
          GOOGLE_ROUTE_ACCENTS[route.id] ||
          fallbackAccents[idx % fallbackAccents.length];

        return {
          ...route,
          accent,
          segments,
        };
      })
    : [];

  return {
    ...payload,
    routes,
  };
}

// ---------------------------------------------------------------------------
// Loading & Modal Helpers
// ---------------------------------------------------------------------------

function setLoading(isLoading, customMessage = null) {
  const overlay = $id('loading-overlay');
  if (!overlay) return;
  if (customMessage) {
    const labelEl = overlay.querySelector('.gm-loading-text, .loading-label');
    if (labelEl) {
      labelEl.textContent = customMessage;
    }
  }
  overlay.classList.toggle('hidden', !isLoading);
  overlay.classList.toggle('active', Boolean(isLoading));
}

function setModalOpen(modalId, isOpen) {
  const modal = $id(modalId);
  if (!modal) return;
  modal.classList.toggle('hidden', !isOpen);
  modal.classList.toggle('open', Boolean(isOpen));
  modal.classList.toggle('active', Boolean(isOpen));
  modal.setAttribute('aria-hidden', isOpen ? 'false' : 'true');
}

function getToggleChecked(el, defaultVal = false) {
  if (!el) return defaultVal;
  if (el.tagName === 'INPUT' && el.type === 'checkbox') {
    return Boolean(el.checked);
  }
  return el.classList.contains('active');
}

function setToggleChecked(el, checked) {
  if (!el) return;
  if (el.tagName === 'INPUT' && el.type === 'checkbox') {
    el.checked = Boolean(checked);
  }
  el.classList.toggle('active', Boolean(checked));
  el.setAttribute('aria-pressed', checked ? 'true' : 'false');
  const parentChip = el.closest('.gm-filter-chip, .layer-chip');
  if (parentChip) {
    parentChip.classList.toggle('active', Boolean(checked));
  }
}

// ---------------------------------------------------------------------------
// Telemetry & MCP Header Updates
// ---------------------------------------------------------------------------

function formatUvText(uvVal) {
  const uv = Number(uvVal ?? 6);
  const rounded = Number.isFinite(uv) ? Math.round(uv) : 6;
  if (rounded <= 2) return `${rounded} Low`;
  if (rounded <= 5) return `${rounded} Mod`;
  if (rounded <= 7) return `${rounded} High`;
  if (rounded <= 10) return `${rounded} V.High`;
  return `${rounded} Extreme`;
}

function updateTopTelemetry({ climate, weatherSummary, mcpStatus } = {}) {
  const tempEl = $id('nea-temp');
  const rhEl = $id('nea-rh');
  const uvEl = $id('nea-uv');
  const forecastEl = $id('nea-forecast');
  const stationEl = $id('nea-station');

  const tempVal = climate?.air_temp_c ?? weatherSummary?.island_avg_temp_c;
  const rhVal = climate?.humidity_pct ?? weatherSummary?.island_avg_rh_pct;
  const uvVal = climate?.uv_index ?? weatherSummary?.uv_index;

  if (tempEl && tempVal !== undefined && tempVal !== null) {
    tempEl.textContent = `${Number(tempVal).toFixed(1)}°C`;
  }
  if (rhEl && rhVal !== undefined && rhVal !== null) {
    rhEl.textContent = `${Math.round(Number(rhVal))}%`;
  }
  if (uvEl && uvVal !== undefined && uvVal !== null) {
    uvEl.textContent = formatUvText(uvVal);
  }
  if (forecastEl && climate?.forecast_2hr) {
    forecastEl.textContent = climate.forecast_2hr;
  }
  if (stationEl) {
    if (state.weatherOverride) {
      const simNames = {
        scorcher: 'Sim · 1:30 PM UV 11',
        downpour: 'Sim · Monsoon Squall',
        evening: 'Sim · 8:00 PM Breeze',
      };
      stationEl.textContent = simNames[state.weatherOverride] || 'Simulated Scenario';
    } else if (climate?.temp_station) {
      stationEl.textContent = climate.temp_station;
    }
  }

  const pillEl = $id('mcp-status-pill');
  if (pillEl && mcpStatus) {
    const isOnline = Boolean(mcpStatus.singaporeapi_mcp ?? mcpStatus.connected ?? true);
    state.mcpConnected = isOnline;
    pillEl.classList.toggle('mcp-live-pill', isOnline);
    pillEl.classList.toggle('online', isOnline);
    pillEl.classList.toggle('offline', !isOnline);
    const textSpan =
      pillEl.querySelector('.mcp-pill-text') ||
      pillEl.querySelector('span:not(.live-green-dot):not(.status-pulse)');
    const feedCount = mcpStatus.official_gov_feeds ?? mcpStatus.official_free_apis_count;
    const label = isOnline
      ? feedCount
        ? `SLA OneMap · NEA MCP (${feedCount})`
        : 'SLA OneMap · NEA Live MCP'
      : 'Local NEA Fallback';
    if (textSpan) {
      textSpan.textContent = label;
    } else if (pillEl.children.length === 0) {
      pillEl.textContent = label;
    }
  }
}

function setTaxisLayerVisible(visible) {
  const next = Boolean(visible);
  state.taxisVisible = next;

  const toggleEl = $id('toggle-taxis');
  if (toggleEl) {
    setToggleChecked(toggleEl, next);
  }

  const taxiPill = $id('lta-taxi-pill');
  if (taxiPill) {
    taxiPill.classList.toggle('active', next);
    taxiPill.setAttribute('aria-pressed', next ? 'true' : 'false');
  }

  if (mapCtrl) {
    mapCtrl.setTaxis(state.taxis, next);
  }
}

function updateTransportTelemetry(transportContext) {
  if (!transportContext || typeof transportContext !== 'object') return;
  state.transportContext = transportContext;

  if (Array.isArray(transportContext.taxis)) {
    state.taxis = transportContext.taxis;
  }

  const countEl = $id('lta-taxi-count');
  const waitEl = $id('lta-taxi-wait');
  const taxiPill = $id('lta-taxi-pill');

  const corridorCount =
    transportContext.corridor_taxis_350m ??
    (Array.isArray(transportContext.taxis) ? transportContext.taxis.length : null);

  if (countEl && corridorCount !== null && corridorCount !== undefined) {
    countEl.textContent = String(Math.round(Number(corridorCount)));
  }

  const waitMin = Number(transportContext.rain_bailout_wait_min);
  if (waitEl) {
    if (Number.isFinite(waitMin) && waitMin > 0) {
      waitEl.textContent = `~${Math.round(waitMin)}m bail-out`;
    } else {
      waitEl.textContent = 'Rain bail-out';
    }
  }

  if (taxiPill) {
    const islandTotal = Number(transportContext.total_sg_taxis);
    const totalStr = Number.isFinite(islandTotal) && islandTotal > 0
      ? `${islandTotal.toLocaleString()} SG taxis live · `
      : '';
    const alertStr =
      Array.isArray(transportContext.train_alerts) && transportContext.train_alerts.length > 0
        ? ` · Rail alert active`
        : ' · MRT Normal';
    taxiPill.title = `${totalStr}${corridorCount ?? '--'} within 350m corridor${alertStr} (Click to toggle on map)`;
  }

  if (mapCtrl) {
    mapCtrl.setTaxis(state.taxis, state.taxisVisible);
  }
}

// ---------------------------------------------------------------------------
// Presets, Sliders & Vibe Composer
// ---------------------------------------------------------------------------

function syncSlidersToDOM(slidersObj) {
  for (const key of SLIDER_KEYS) {
    const val = clamp(Math.round(Number(slidersObj?.[key] ?? state.sliders[key] ?? 70)), 0, 100);
    state.sliders[key] = val;
    const sliderEl = $id(`slider-${key}`);
    const valEl = $id(`val-${key}`);
    if (sliderEl) sliderEl.value = String(val);
    if (valEl) valEl.textContent = `${val}%`;
  }
}

function renderPresetChips() {
  const container = $id('preset-chips');
  if (!container) return;

  if (!Array.isArray(state.presets) || state.presets.length === 0) {
    container.innerHTML = '';
    return;
  }

  container.innerHTML = state.presets
    .map((p) => {
      const isActive = p.id === state.activePresetId;
      return `
        <button
          type="button"
          class="preset-chip chip ${isActive ? 'active' : ''}"
          data-preset-id="${escapeHtml(p.id)}"
          aria-pressed="${isActive ? 'true' : 'false'}"
          title="${escapeHtml(p.prompt || p.label)}"
        >
          ${escapeHtml(p.label)}
        </button>
      `;
    })
    .join('');

  container.querySelectorAll('[data-preset-id]').forEach((btn) => {
    btn.addEventListener('click', () => {
      const preset = state.presets.find((item) => item.id === btn.dataset.presetId);
      if (preset) {
        applyPreset(preset, true);
      }
    });
  });
}

function applyPreset(preset, shouldCompute = true) {
  if (!preset) return;
  state.activePresetId = preset.id;
  state.origin = { ...preset.origin };
  state.destination = { ...preset.destination };
  state.prompt = preset.prompt || '';

  const originInput = $id('origin-input');
  const destInput = $id('dest-input');
  const promptInput = $id('experience-prompt');

  if (originInput) originInput.value = state.origin.name || '';
  if (destInput) destInput.value = state.destination.name || '';
  if (promptInput) promptInput.value = state.prompt;

  // Clear active quick-vibe chips when loading a fresh preset
  const vibeWrap = $id('quick-vibe-chips');
  if (vibeWrap) {
    vibeWrap.querySelectorAll('[data-vibe]').forEach((b) => b.classList.remove('active'));
  }

  syncSlidersToDOM(preset.sliders || FALLBACK_PRESET.sliders);
  renderPresetChips();

  if (shouldCompute) {
    computeRoutes();
  }
}

function inferVibeBehavior(rawVibe, chipLabel = '') {
  const combined = `${rawVibe} ${chipLabel}`.toLowerCase();
  const rules = [
    {
      test: /(air[- ]?con|beat the heat|underground|mall|23°c|ac\b|cool)/,
      phrase: 'Keep me in 23°C underground air-con malls to beat the heat',
      nudges: { coolness: 95, shade: 92 },
    },
    {
      test: /(rain|shelter|linkway|umbrella|covered|wet)/,
      phrase: 'Prioritize sheltered rain-proof LTA linkways and covered walkways',
      nudges: { shade: 96, coolness: 84 },
    },
    {
      test: /(kopi|coffee|cafe|shophouse|five[- ]foot|hawker)/,
      phrase: 'Walk through heritage shophouse five-foot ways with a traditional kopi stop',
      nudges: { shops: 92, views: 86, shade: 78 },
    },
    {
      test: /(waterfront|skyline|bay|river|scenic|view|sunset)/,
      phrase: 'Maximize breezy waterfront promenade and panoramic skyline views',
      nudges: { views: 96, coolness: 72 },
    },
    {
      test: /(tree|canopy|quiet|green|park|nparks|lush)/,
      phrase: 'Quiet green walk under dense NParks heritage tree canopy',
      nudges: { quiet: 92, shade: 88, views: 88 },
    },
  ];

  for (const rule of rules) {
    if (rule.test.test(combined)) {
      const phrase = rawVibe && rawVibe.length > 18 ? rawVibe.trim() : rule.phrase;
      return { phrase, nudges: rule.nudges };
    }
  }

  return {
    phrase: rawVibe && rawVibe.length > 3 ? rawVibe.trim() : chipLabel.trim(),
    nudges: { views: 82 },
  };
}

function renderDetectedIntentTags(intent) {
  const wrap = $id('detected-intent-tags');
  if (!wrap) return;

  const tags = Array.isArray(intent?.detected_tags) ? intent.detected_tags : [];
  if (tags.length === 0) {
    wrap.innerHTML = '';
    return;
  }

  const parserBadge =
    intent?.parser?.startsWith('gemini') ? '✨ Gemini Flash' : '🧭 SG Sensory NLP';

  wrap.innerHTML = [
    `<span class="intent-tag intent-parser-tag">${escapeHtml(parserBadge)}</span>`,
    ...tags.map((t) => `<span class="intent-tag">${escapeHtml(t)}</span>`),
  ].join('');
}

// ---------------------------------------------------------------------------
// Autocomplete & Map Coordinate Pin-Pick
// ---------------------------------------------------------------------------

function closeAutocomplete(kind = null) {
  const targets = kind
    ? [kind === 'origin' ? $id('origin-results') : $id('dest-results')]
    : [$id('origin-results'), $id('dest-results')];

  for (const box of targets) {
    if (box) {
      box.classList.remove('open', 'active');
      box.innerHTML = '';
    }
  }
}

function formatSourceBadge(source) {
  if (source === 'sla_onemap') return 'SLA OneMap';
  if (source === 'sg_curated') return 'SG Hub';
  if (source === 'osm_sg') return 'OSM SG';
  return 'Singapore';
}

function renderAutocompleteResults(kind, items) {
  const box = kind === 'origin' ? $id('origin-results') : $id('dest-results');
  if (!box) return;

  if (!Array.isArray(items) || items.length === 0) {
    closeAutocomplete(kind);
    return;
  }

  box.innerHTML = items
    .map(
      (item, idx) => `
      <button
        type="button"
        class="autocomplete-item"
        role="option"
        data-ac-index="${idx}"
      >
        <strong class="ac-title">${escapeHtml(item.name)}</strong>
        <span class="ac-sub">${escapeHtml(
          item.subtitle || item.area || 'Singapore'
        )} · ${escapeHtml(formatSourceBadge(item.source))}</span>
      </button>
    `
    )
    .join('');

  box.classList.add('open', 'active');

  box.querySelectorAll('.autocomplete-item').forEach((row) => {
    row.addEventListener('mousedown', (evt) => {
      // Prevent input blur before click selection commits
      evt.preventDefault();
    });
    row.addEventListener('click', () => {
      const idx = Number(row.dataset.acIndex);
      const chosen = items[idx];
      if (!chosen) return;
      selectWaypointPlace(kind, {
        name: chosen.name,
        lat: Number(chosen.lat),
        lng: Number(chosen.lng),
      });
    });
  });
}

function selectWaypointPlace(kind, place) {
  if (!place || !Number.isFinite(place.lat) || !Number.isFinite(place.lng)) return;

  state.activePresetId = null;
  renderPresetChips();

  if (kind === 'origin') {
    state.origin = place;
    const input = $id('origin-input');
    if (input) input.value = place.name;
  } else {
    state.destination = place;
    const input = $id('dest-input');
    if (input) input.value = place.name;
  }

  closeAutocomplete();
  setPickModeUI(null);
  computeRoutes();
}

async function runPlaceSearch(kind, queryText) {
  const seq = ++searchSeq[kind];
  const q = (queryText || '').trim();

  try {
    const headers = {};
    if (state.onemapToken) {
      headers['X-OneMap-Token'] = state.onemapToken;
    }
    const resp = await fetch(`/api/search?q=${encodeURIComponent(q)}`, { headers });
    if (!resp.ok) throw new Error(`Search HTTP ${resp.status}`);
    const data = await resp.json();
    if (seq !== searchSeq[kind]) return;

    if (Array.isArray(data.traces)) {
      state.mcpTraces = data.traces;
      renderMcpTraces();
    }
    renderAutocompleteResults(kind, data.results || []);
  } catch {
    if (seq !== searchSeq[kind]) return;
    // Graceful local fallback against cached SG_PLACES
    const ql = q.toLowerCase();
    const localMatches = state.places
      .filter(
        (p) =>
          !ql ||
          p.name.toLowerCase().includes(ql) ||
          (p.subtitle || '').toLowerCase().includes(ql)
      )
      .slice(0, 6);
    renderAutocompleteResults(kind, localMatches);
  }
}

function setPickModeUI(nextMode) {
  const resolved = nextMode === 'origin' || nextMode === 'destination' ? nextMode : null;
  state.pickMode = resolved;

  const btnOrigin = $id('btn-pick-origin');
  const btnDest = $id('btn-pick-dest');
  if (btnOrigin) {
    btnOrigin.classList.toggle('active', resolved === 'origin');
    btnOrigin.setAttribute('aria-pressed', resolved === 'origin' ? 'true' : 'false');
  }
  if (btnDest) {
    btnDest.classList.toggle('active', resolved === 'destination');
    btnDest.setAttribute('aria-pressed', resolved === 'destination' ? 'true' : 'false');
  }

  if (mapCtrl) {
    mapCtrl.setPickMode(resolved);
  }
}

function handleMapPickPoint(arg1, arg2, arg3) {
  let lat;
  let lng;
  let mode;

  if (typeof arg1 === 'object' && arg1 !== null) {
    lat = Number(arg1.lat);
    lng = Number(arg1.lng);
    mode = arg1.mode || state.pickMode;
  } else {
    lat = Number(arg1);
    lng = Number(arg2);
    mode = arg3 || state.pickMode;
  }

  if (!Number.isFinite(lat) || !Number.isFinite(lng)) return;
  const targetMode = mode === 'destination' ? 'destination' : 'origin';
  const pinnedName = `Singapore Pin (${lat.toFixed(4)}, ${lng.toFixed(4)})`;

  selectWaypointPlace(targetMode, {
    name: pinnedName,
    lat,
    lng,
  });
}

// ---------------------------------------------------------------------------
// 3 Vibe-Comparison Route Cards & Selection
// ---------------------------------------------------------------------------

function getSelectedRoute() {
  const routes = state.routePayload?.routes;
  if (!Array.isArray(routes) || routes.length === 0) return null;
  return routes.find((r) => r.id === state.selectedRouteId) || routes[0];
}

function renderRouteCards() {
  const listEl = $id('route-cards-list');
  if (!listEl) return;

  const routes = state.routePayload?.routes || [];
  if (routes.length === 0) {
    listEl.innerHTML = '';
    return;
  }

  const tc = state.routePayload?.transport_context || state.transportContext || null;
  const corridorTaxis =
    tc?.corridor_taxis_350m !== undefined && tc?.corridor_taxis_350m !== null
      ? Math.round(Number(tc.corridor_taxis_350m))
      : null;
  const bailoutWaitMin = Math.max(1, Math.round(Number(tc?.rain_bailout_wait_min || 3)));

  listEl.innerHTML = routes
    .map((route) => {
      const isActive = route.id === state.selectedRouteId;
      const stats = route.stats || {};
      const accent = route.accent || '#1A73E8';
      const matchPct = Math.round(Number(stats.experience_match_pct ?? 85));
      const feelsC = Number(stats.avg_feels_like_c ?? 28).toFixed(1);
      const savedNum = Number(route.cooling_saved_c ?? 0);
      const coolingLabel =
        savedNum >= 0.1
          ? `-${savedNum.toFixed(1)}°C vs exposed`
          : `${feelsC}°C comfort`;
      const shadePct = Math.round(Number(stats.shade_pct ?? 0));
      const airconPct = Math.round(Number(stats.aircon_pct ?? 0));
      const stepFreePct = Math.round(Number(stats.step_free_pct || 94));
      const highlights = Array.isArray(route.highlights) ? route.highlights.slice(0, 3) : [];

      const tl = route.transit_leg || null;
      let transitStripHtml = '';
      if (tl) {
        const lineCode = tl.line || 'MRT';
        const lineColor = tl.line_color || '#005EC4';
        const stopsCount = Math.max(1, Math.round(Number(tl.stops_count ?? 1)));
        const rideMin = Math.max(1, Math.round(Number(tl.ride_min ?? 3)));
        const crowdRaw = String(tl.crowd_level || 'Low');
        const crowdLower = crowdRaw.toLowerCase();
        const crowdClass = crowdLower.includes('high')
          ? 'crowd-high'
          : crowdLower.includes('mod')
          ? 'crowd-mod'
          : 'crowd-low';

        transitStripHtml = `
          <div class="gm-mrt-transit-strip" aria-label="MRT Transit Leg">
            <span class="mrt-line-badge" style="background: ${escapeHtml(lineColor)};">
              🚇 ${escapeHtml(lineCode)}
            </span>
            <span class="mrt-route-leg-text">
              ${escapeHtml(tl.board_code || '')} ${escapeHtml(tl.board_station || '')} → ${escapeHtml(
                tl.alight_code || ''
              )} ${escapeHtml(tl.alight_station || '')}
              <span class="mrt-route-leg-meta">(${stopsCount} ${
                stopsCount === 1 ? 'stop' : 'stops'
              } · ${rideMin}m)</span>
            </span>
            <span class="mrt-crowd-pill ${crowdClass}">${escapeHtml(crowdRaw)} Crowd</span>
          </div>
        `;
      }

      const taxiBailoutHtml =
        corridorTaxis !== null
          ? `<span class="stat-pill taxi-bailout-pill" title="Live LTA available taxis within 350m for instant monsoon rain bail-out">🚕 ${corridorTaxis} Taxis &lt;${bailoutWaitMin}m</span>`
          : '';

      return `
        <article
          class="route-card ${isActive ? 'active' : ''}"
          data-route-id="${escapeHtml(route.id)}"
          style="--route-accent: ${escapeHtml(accent)}; border-left: 4px solid ${escapeHtml(accent)};"
          role="button"
          tabindex="0"
          aria-pressed="${isActive ? 'true' : 'false'}"
        >
          <div class="route-card-header">
            <span class="route-badge" style="color: ${escapeHtml(accent)}; font-weight: 700; font-size: 11.5px;">
              ${escapeHtml(route.badge || 'Experience Route')}
            </span>
            <span class="match-badge mono">${matchPct}% Match</span>
          </div>

          <h3 class="route-title">${escapeHtml(route.title)}</h3>
          ${
            route.tagline
              ? `<p class="route-tagline">${escapeHtml(route.tagline)}</p>`
              : ''
          }

          ${transitStripHtml}

          <div class="route-pills">
            <span class="stat-pill"><strong>${Math.round(Number(route.duration_min ?? 0))} min</strong> · ${Number(route.distance_km ?? 0).toFixed(2)} km</span>
            <span class="stat-pill cooling-saved" title="Apparent temperature savings vs direct sun-exposed street path">
              ❄️ ${escapeHtml(coolingLabel)}
            </span>
            <span class="stat-pill">🌡️ Feels ${feelsC}°C</span>
            <span class="stat-pill">☂️ ${shadePct}% Shaded</span>
            <span class="stat-pill">❄️ ${airconPct}% Air-Con</span>
            <span class="stat-pill step-free-pill" title="Barrier-free LTA/BCA pedestrian &amp; lift access">♿ ${stepFreePct}% Step-Free</span>
            ${taxiBailoutHtml}
          </div>

          ${
            highlights.length > 0
              ? `<div class="route-pills route-highlights">
                  ${highlights
                    .map(
                      (h) =>
                        `<span class="stat-pill highlight-chip">via ${escapeHtml(h)}</span>`
                    )
                    .join('')}
                </div>`
              : ''
          }
          ${
            route.tradeoff_reason
              ? `<p class="route-tradeoff-note">${escapeHtml(route.tradeoff_reason)}</p>`
              : ''
          }
        </article>
      `;
    })
    .join('');

  listEl.querySelectorAll('.route-card').forEach((card) => {
    const activate = () => {
      const id = card.dataset.routeId;
      if (id) selectRoute(id);
    };
    card.addEventListener('click', activate);
    card.addEventListener('keydown', (evt) => {
      if (evt.key === 'Enter' || evt.key === ' ') {
        evt.preventDefault();
        activate();
      }
    });
  });
}

function selectRoute(routeId) {
  if (!state.routePayload?.routes?.length) return;
  const routeObj =
    typeof routeId === 'object' && routeId !== null
      ? routeId
      : state.routePayload.routes.find((r) => r.id === routeId);
  if (!routeObj) return;

  state.selectedRouteId = routeObj.id;
  state.hoveredSegIndex = null;

  if (mapCtrl) {
    mapCtrl.selectRoute(routeObj.id, state.colorLens);
  }

  renderRouteCards();
  renderSensoryTimeline();
}

// ---------------------------------------------------------------------------
// Interactive Sensory Timeline Bar & Pitstops
// ---------------------------------------------------------------------------

function computeSegmentBarHeightPct(seg, metric = state.timelineMetric) {
  if (!seg) return 30;
  switch (metric) {
    case 'shade':
      return clamp(Math.round(Number(seg.shade_pct ?? 50)), 18, 100);
    case 'views':
      return clamp(Math.round(Number(seg.views_score ?? 50)), 18, 100);
    case 'shops':
      return clamp(Math.round(Number(seg.shops_score ?? 50)), 18, 100);
    case 'temp':
    default: {
      // Thermal comfort height: cooler 23°C air-con stands tall, exposed 36°C sun dips low
      const feels = Number(seg.feels_like_c ?? 29);
      const comfortRatio = (37.5 - feels) / 14.5;
      return Math.round(clamp(comfortRatio, 0.22, 1.0) * 100);
    }
  }
}

function buildSegmentTooltipText(seg) {
  if (!seg) return '';
  return `${seg.env_icon || ''} ${seg.title || seg.env_label} · Feels like ${Number(
    seg.feels_like_c ?? 0
  ).toFixed(1)}°C · ${Math.round(Number(seg.shade_pct ?? 0))}% Shade`;
}

function renderHoverDetail(seg) {
  const detailEl = $id('timeline-hover-detail');
  if (!detailEl) return;

  if (!seg) {
    const activeRoute = getSelectedRoute();
    if (activeRoute) {
      detailEl.innerHTML = `
        <span class="gm-hover-placeholder">
          Hover or tap any bar segment above to inspect street-level Feels-Like °C, shade coverage, and Singapore corridor notes along <strong>${escapeHtml(
            activeRoute.title
          )}</strong>.
        </span>
      `;
    } else {
      detailEl.innerHTML = `
        <span class="gm-hover-placeholder">
          Hover any bar segment above to inspect street-level Feels-Like °C, shade coverage, and Singapore corridor notes.
        </span>
      `;
    }
    return;
  }

  const badgeColor = getGoogleEnvColor(seg.env_type, '#1A73E8', seg.color);
  const feels = Number(seg.feels_like_c ?? 0).toFixed(1);
  const shade = Math.round(Number(seg.shade_pct ?? 0));

  detailEl.innerHTML = `
    <div class="hover-detail-card">
      <span class="hover-env-pill" style="color: ${escapeHtml(
        badgeColor
      )}; font-weight: 700;">
        ${escapeHtml(seg.env_icon || '🚶')} ${escapeHtml(seg.env_label || 'Walkway')}
      </span>
      <strong class="hover-seg-title">${escapeHtml(seg.title || seg.street || '')}</strong>
      <span class="hover-seg-metric mono">Feels like ${feels}°C</span>
      <span class="hover-seg-metric mono">${shade}% Shade</span>
      ${
        seg.note
          ? `<span class="hover-seg-note">${escapeHtml(seg.note)}</span>`
          : ''
      }
    </div>
  `;
}

function syncTimelineBarHighlight(segIndexOrNull) {
  state.hoveredSegIndex = Number.isInteger(segIndexOrNull) ? segIndexOrNull : null;
  const barsContainer = $id('timeline-bars');
  if (!barsContainer) return;

  barsContainer.querySelectorAll('.timeline-seg-bar').forEach((bar) => {
    const idx = Number(bar.dataset.segIndex);
    const isMatch = state.hoveredSegIndex !== null && idx === state.hoveredSegIndex;
    bar.classList.toggle('active', isMatch);
    bar.classList.toggle('hovered', isMatch);
  });
}

function updateTimelineBarsMetricsAndColors() {
  const route = getSelectedRoute();
  const barsContainer = $id('timeline-bars');
  if (!route || !barsContainer) return;

  const segments = Array.isArray(route.segments) ? route.segments : [];
  barsContainer.querySelectorAll('.timeline-seg-bar').forEach((bar) => {
    const idx = Number(bar.dataset.segIndex);
    const seg = segments.find((s) => s.index === idx) || segments[idx];
    if (!seg) return;
    const heightPct = computeSegmentBarHeightPct(seg, state.timelineMetric);
    const segColor = getLensSegmentColor(seg, state.colorLens);
    bar.style.height = `${heightPct}%`;
    bar.style.setProperty('--bar-h', `${heightPct}%`);
    bar.style.backgroundColor = segColor;
    bar.style.setProperty('--seg-color', segColor);
    bar.title = buildSegmentTooltipText(seg);
  });
}

function renderSensoryTimeline() {
  const route = getSelectedRoute();
  const titleEl = $id('timeline-route-title');
  const pillsEl = $id('timeline-summary-pills');
  const barsEl = $id('timeline-bars');
  const pitstopsEl = $id('timeline-pitstops');

  if (!route) return;

  const stats = route.stats || {};
  const savedC = Math.max(0, Number(route.cooling_saved_c ?? 0)).toFixed(1);
  const stepFreePct = Math.round(Number(stats.step_free_pct || 94));

  const walkIconEl = document.querySelector('.timeline-walk-icon');
  if (walkIconEl) {
    walkIconEl.textContent = route.is_multimodal || route.transit_leg ? 'directions_subway' : 'directions_walk';
  }

  if (titleEl) {
    titleEl.textContent = `${route.title} · ${Math.round(
      Number(route.duration_min ?? 0)
    )} min (${Number(route.distance_km ?? 0).toFixed(2)} km)`;
  }

  if (pillsEl) {
    const mrtSummaryPill = route.transit_leg
      ? `<span class="summary-pill timeline-pill" style="color:${escapeHtml(
          route.transit_leg.line_color || '#005EC4'
        )};">🚇 ${escapeHtml(route.transit_leg.line || 'MRT')} · ${Math.round(
          Number(route.transit_leg.ride_min ?? 3)
        )}m (22°C)</span>`
      : '';

    pillsEl.innerHTML = `
      ${mrtSummaryPill}
      <span class="summary-pill timeline-pill">🌡️ Avg Feels ${Number(
        stats.avg_feels_like_c ?? 0
      ).toFixed(1)}°C (-${savedC}°C vs exposed)</span>
      <span class="summary-pill timeline-pill">☂️ ${Math.round(
        Number(stats.shade_pct ?? 0)
      )}% Shaded</span>
      <span class="summary-pill timeline-pill">❄️ ${Math.round(
        Number(stats.aircon_pct ?? 0)
      )}% Air-Con</span>
      <span class="summary-pill timeline-pill">♿ ${stepFreePct}% Step-Free</span>
      <span class="summary-pill timeline-pill">✨ ${Math.round(
        Number(stats.experience_match_pct ?? 0)
      )}% Vibe Match</span>
    `;
  }

  if (barsEl) {
    const segments = Array.isArray(route.segments) ? route.segments : [];
    barsEl.innerHTML = segments
      .map((seg, i) => {
        const segIdx = Number.isInteger(seg.index) ? seg.index : i;
        const heightPct = computeSegmentBarHeightPct(seg, state.timelineMetric);
        const segColor = getLensSegmentColor(seg, state.colorLens);
        const flexWeight = Math.max(1, Math.round(Number(seg.length_m ?? 80)));
        const tooltip = buildSegmentTooltipText(seg);

        return `
          <div
            class="timeline-seg-bar"
            role="button"
            tabindex="0"
            data-seg-index="${segIdx}"
            data-env="${escapeHtml(seg.env_type || '')}"
            title="${escapeHtml(tooltip)}"
            aria-label="${escapeHtml(tooltip)}"
            style="height: ${heightPct}%; --bar-h: ${heightPct}%; background-color: ${escapeHtml(
              segColor
            )}; --seg-color: ${escapeHtml(segColor)}; flex-grow: ${flexWeight};"
          ></div>
        `;
      })
      .join('');

    barsEl.querySelectorAll('.timeline-seg-bar').forEach((bar) => {
      const idx = Number(bar.dataset.segIndex);
      const seg = segments.find((s) => s.index === idx) || segments[idx];

      const onEnter = () => {
        if (!seg) return;
        syncTimelineBarHighlight(seg.index);
        renderHoverDetail(seg);
        if (mapCtrl) {
          mapCtrl.highlightSegment(seg.index);
        }
      };

      const onLeave = () => {
        syncTimelineBarHighlight(null);
        renderHoverDetail(null);
        if (mapCtrl) {
          mapCtrl.highlightSegment(null);
        }
      };

      bar.addEventListener('mouseenter', onEnter);
      bar.addEventListener('focus', onEnter);
      bar.addEventListener('mouseleave', onLeave);
      bar.addEventListener('blur', onLeave);
      bar.addEventListener('click', () => {
        if (!seg) return;
        onEnter();
        if (mapCtrl && Number.isFinite(seg.mid_lat) && Number.isFinite(seg.mid_lng)) {
          mapCtrl.flyToLocation(seg.mid_lat, seg.mid_lng, 16);
        }
      });
    });
  }

  renderHoverDetail(null);

  if (pitstopsEl) {
    const pitstops = Array.isArray(route.pitstops) ? route.pitstops : [];
    if (pitstops.length === 0) {
      pitstopsEl.innerHTML = '';
    } else {
      pitstopsEl.innerHTML = pitstops
        .map((p, idx) => {
          const icon = PITSTOP_ICONS[p.type] || '📍';
          const detourMin = Math.max(1, Math.round(Number(p.detour_min ?? 1)));
          return `
            <button
              type="button"
              class="pitstop-chip"
              data-pitstop-index="${idx}"
              title="${escapeHtml(p.tag || p.name)} (+${detourMin} min detour)"
            >
              <span class="pitstop-icon">${icon}</span>
              <span class="pitstop-name">${escapeHtml(p.name)}</span>
              <span class="pitstop-detour mono">+${detourMin}m</span>
            </button>
          `;
        })
        .join('');

      pitstopsEl.querySelectorAll('.pitstop-chip').forEach((chip) => {
        chip.addEventListener('click', () => {
          const p = pitstops[Number(chip.dataset.pitstopIndex)];
          if (p && mapCtrl) {
            mapCtrl.flyToLocation(p.lat, p.lng, 17);
          }
        });
      });
    }
  }
}

function handleMapHoverSegment(segOrIndex) {
  if (segOrIndex === null || segOrIndex === undefined) {
    syncTimelineBarHighlight(null);
    renderHoverDetail(null);
    return;
  }

  const route = getSelectedRoute();
  const segments = route?.segments || [];
  const seg =
    typeof segOrIndex === 'number'
      ? segments.find((s) => s.index === segOrIndex) || segments[segOrIndex]
      : segOrIndex;

  if (!seg) return;
  syncTimelineBarHighlight(seg.index);
  renderHoverDetail(seg);
}

// ---------------------------------------------------------------------------
// Core Route Computation (`POST /api/route`)
// ---------------------------------------------------------------------------

function applyRoutePayload(rawPayload) {
  const payload = normalizeRoutePayload(rawPayload);
  state.routePayload = payload;

  const routes = payload.routes || [];
  const keepSelected = routes.some((r) => r.id === state.selectedRouteId);
  state.selectedRouteId = keepSelected
    ? state.selectedRouteId
    : routes[0]?.id || null;

  updateTopTelemetry({
    climate: payload.climate,
    weatherSummary: payload.weather_summary,
    mcpStatus: payload.mcp_status,
  });
  if (payload.transport_context) {
    updateTransportTelemetry(payload.transport_context);
  }

  if (Array.isArray(payload.mcp_status?.recent_traces)) {
    state.mcpTraces = payload.mcp_status.recent_traces;
    renderMcpTraces();
  }

  renderDetectedIntentTags(payload.intent);
  const tb = $id('tradeoff-badge');
  const ts = $id('tradeoff-summary');
  if (tb && payload.tradeoff_overview?.badge) tb.textContent = payload.tradeoff_overview.badge.replace(/^✦\s*/, '');
  if (ts && payload.tradeoff_overview?.summary) ts.textContent = payload.tradeoff_overview.summary;
  renderRouteCards();
  renderSensoryTimeline();

  if (mapCtrl) {
    mapCtrl.renderRoutes(
      payload,
      state.selectedRouteId,
      state.colorLens,
      state.baselineVisible
    );
  }
}

async function computeRoutes() {
  if (sliderDebounceTimer) {
    clearTimeout(sliderDebounceTimer);
    sliderDebounceTimer = null;
  }

  const reqId = ++routeRequestSeq;
  const promptEl = $id('experience-prompt');
  if (promptEl) {
    state.prompt = promptEl.value.trim();
  }

  setLoading(true, 'Finding 3 routes…');

  try {
    const headers = { 'Content-Type': 'application/json' };
    if (state.geminiApiKey) {
      headers['X-Gemini-Key'] = state.geminiApiKey;
    }
    if (state.onemapToken) {
      headers['X-OneMap-Token'] = state.onemapToken;
    }
    if (state.ltaAccountKey) {
      headers['X-LTA-AccountKey'] = state.ltaAccountKey;
    }

    const reqBody = JSON.stringify({
      origin: state.origin,
      destination: state.destination,
      prompt: state.prompt,
      sliders: state.sliders,
      travel_mode: state.travelMode || 'multimodal',
      gemini_api_key: state.geminiApiKey || undefined,
      lta_account_key: state.ltaAccountKey || undefined,
      weather_override: state.weatherOverride || null,
    });

    const resp = await fetch('/api/route-stream', {
      method: 'POST',
      headers,
      body: reqBody,
    });

    if (!resp.ok || !resp.body) {
      throw new Error(`Route Stream HTTP ${resp.status}`);
    }

    const reader = resp.body.getReader();
    const decoder = new TextDecoder();
    let buffer = '';

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      if (reqId !== routeRequestSeq) {
        reader.cancel();
        return;
      }
      buffer += decoder.decode(value, { stream: true });
      const blocks = buffer.split('\n\n');
      buffer = blocks.pop() || '';
      for (const blk of blocks) {
        const dataLine = blk.split('\n').find((l) => l.startsWith('data: '));
        if (!dataLine) continue;
        try {
          const parsed = JSON.parse(dataLine.slice(6));
          if (parsed && Array.isArray(parsed.routes)) {
            applyRoutePayload(parsed);
            setLoading(false);
          }
        } catch {
          // ignore malformed SSE chunk
        }
      }
    }
  } catch (err) {
    console.error('[BreezeSG] Route stream error:', err);
  } finally {
    if (reqId === routeRequestSeq) {
      setLoading(false);
    }
  }
}

function scheduleDebouncedRouteCompute(delayMs = 350) {
  if (sliderDebounceTimer) {
    clearTimeout(sliderDebounceTimer);
  }
  sliderDebounceTimer = setTimeout(() => {
    sliderDebounceTimer = null;
    computeRoutes();
  }, delayMs);
}

// ---------------------------------------------------------------------------
// Singapore Gov MCP Inspector & Settings Modals
// ---------------------------------------------------------------------------

function renderMcpTraces() {
  const listEl = $id('mcp-trace-list');
  if (!listEl) return;

  if (!Array.isArray(state.mcpTraces) || state.mcpTraces.length === 0) {
    listEl.innerHTML = `<div class="trace-empty">No JSON-RPC MCP traces recorded yet.</div>`;
    return;
  }

  listEl.innerHTML = state.mcpTraces
    .map((tr) => {
      const ok = Boolean(tr.ok);
      return `
        <div class="trace-row ${ok ? 'trace-ok' : 'trace-err'}">
          <div class="trace-row-top">
            <span class="trace-status-dot ${ok ? 'ok' : 'err'}">${ok ? '●' : '✕'}</span>
            <strong class="trace-server mono">${escapeHtml(tr.server || 'mcp')}</strong>
            <span class="trace-tool mono">${escapeHtml(tr.tool || tr.method || '')}</span>
            <span class="trace-latency mono">${Math.round(Number(tr.latency_ms ?? 0))}ms</span>
          </div>
          <div class="trace-row-sub">
            <span class="trace-ts mono">${escapeHtml(tr.ts || '')}</span>
            <span class="trace-summary">${escapeHtml(tr.summary || '')}</span>
          </div>
        </div>
      `;
    })
    .join('');
}

function renderMcpApis(apis) {
  const resultsEl = $id('mcp-api-results');
  if (!resultsEl) return;

  if (!Array.isArray(apis) || apis.length === 0) {
    resultsEl.innerHTML = `<div class="mcp-empty">No matching official Singapore APIs returned. Try "weather", "uv", "onemap", or "traffic".</div>`;
    return;
  }

  resultsEl.innerHTML = apis
    .map((api) => {
      const name = api.name || api.title || api.id || 'Singapore Official API';
      const agency = api.provider || api.agency || api.category || 'GovTech / SG Gov';
      const desc = api.description || api.summary || '';
      const url = api.documentation_url || api.url || api.endpoint || '';
      return `
        <div class="mcp-api-card">
          <div class="mcp-api-header">
            <strong class="mcp-api-title">${escapeHtml(name)}</strong>
            <span class="mcp-api-agency mono">${escapeHtml(agency)}</span>
          </div>
          ${desc ? `<p class="mcp-api-desc">${escapeHtml(desc)}</p>` : ''}
          ${
            url
              ? `<a class="mcp-api-link mono" href="${escapeHtml(
                  url
                )}" target="_blank" rel="noopener noreferrer">${escapeHtml(url)}</a>`
              : ''
          }
        </div>
      `;
    })
    .join('');
}

async function runMcpCatalogSearch() {
  const inputEl = $id('mcp-search-input');
  const btnEl = $id('btn-mcp-search');
  const query = (inputEl?.value || '').trim();

  const origBtnLabel = btnEl?.textContent || 'Search MCP';
  if (btnEl) {
    btnEl.disabled = true;
    btnEl.textContent = 'Searching…';
  }

  try {
    const resp = await fetch('/api/mcp-query', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ query }),
    });
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    const data = await resp.json();
    if (Array.isArray(data.traces)) {
      state.mcpTraces = data.traces;
      renderMcpTraces();
    }
    state.mcpApis = data.apis || [];
    renderMcpApis(state.mcpApis);
  } catch (err) {
    const resultsEl = $id('mcp-api-results');
    if (resultsEl) {
      resultsEl.innerHTML = `<div class="mcp-empty">MCP query error: ${escapeHtml(
        err.message
      )}</div>`;
    }
  } finally {
    if (btnEl) {
      btnEl.disabled = false;
      btnEl.textContent = origBtnLabel;
    }
  }
}

async function testOneMapMcpConnection() {
  const tokenInput = $id('input-onemap-token');
  const emailInput = $id('input-onemap-email');
  const passInput = $id('input-onemap-password');
  const statusEl = $id('onemap-test-status');
  const btnEl = $id('btn-test-onemap');

  const onemap_token = (tokenInput?.value || '').trim();
  const email = (emailInput?.value || '').trim();
  const password = (passInput?.value || '').trim();

  if (statusEl) {
    statusEl.textContent = 'Connecting to SLA OneMap MCP…';
  }
  if (btnEl) {
    btnEl.disabled = true;
  }

  try {
    const resp = await fetch('/api/test-onemap-mcp', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ onemap_token, email, password }),
    });
    const data = await resp.json();

    if (Array.isArray(data.traces)) {
      state.mcpTraces = data.traces;
      renderMcpTraces();
    }

    if (resp.ok && data.ok) {
      if (data.token && tokenInput) {
        tokenInput.value = data.token;
        state.onemapToken = data.token;
        writeStorage(STORAGE_KEYS.onemapToken, data.token);
      }
      if (statusEl) {
        statusEl.textContent = `✓ Connected (${data.sample_results ?? 0} SLA addresses verified)`;
      }
    } else {
      if (statusEl) {
        statusEl.textContent = `✕ ${data.error || 'Verification failed'}`;
      }
    }
  } catch (err) {
    if (statusEl) {
      statusEl.textContent = `✕ Network error: ${err.message}`;
    }
  } finally {
    if (btnEl) {
      btnEl.disabled = false;
    }
  }
}

function saveSettingsAndRefresh() {
  const tokenInput = $id('input-onemap-token');
  const geminiInput = $id('input-gemini-key');
  const ltaInput = $id('input-lta-key');

  state.onemapToken = (tokenInput?.value || '').trim();
  state.geminiApiKey = (geminiInput?.value || '').trim();
  state.ltaAccountKey = (ltaInput?.value || '').trim();

  writeStorage(STORAGE_KEYS.onemapToken, state.onemapToken);
  writeStorage(STORAGE_KEYS.geminiKey, state.geminiApiKey);
  writeStorage(STORAGE_KEYS.ltaKey, state.ltaAccountKey);

  setModalOpen('settings-modal', false);
  computeRoutes();
}

// ---------------------------------------------------------------------------
// Event Wiring
// ---------------------------------------------------------------------------

function wireUIControls() {
  // 1. Basemap style group ('Default' | 'Night' | 'Grey')
  const basemapGroup = $id('basemap-group');
  if (basemapGroup) {
    const syncBasemapButtons = () => {
      basemapGroup.querySelectorAll('[data-style]').forEach((btn) => {
        const isMatch =
          (btn.dataset.style || '').toLowerCase() === state.basemapStyle.toLowerCase();
        btn.classList.toggle('active', isMatch);
        btn.setAttribute('aria-pressed', isMatch ? 'true' : 'false');
      });
    };
    syncBasemapButtons();

    basemapGroup.querySelectorAll('[data-style]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const styleName = btn.dataset.style || 'Default';
        state.basemapStyle = styleName;
        syncBasemapButtons();
        if (mapCtrl) {
          mapCtrl.setBasemap(styleName);
        }
      });
    });
  }

  // 2. Color Lens group ('env' | 'temp' | 'shade' | 'views')
  const lensGroup = $id('lens-group');
  if (lensGroup) {
    lensGroup.querySelectorAll('[data-lens]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const nextLens = btn.dataset.lens || 'env';
        state.colorLens = nextLens;
        lensGroup.querySelectorAll('[data-lens]').forEach((b) => {
          const active = b === btn;
          b.classList.toggle('active', active);
          b.setAttribute('aria-pressed', active ? 'true' : 'false');
        });
        if (mapCtrl) {
          mapCtrl.setColorLens(nextLens);
        }
        updateTimelineBarsMetricsAndColors();
      });
    });
  }

  // 3. Spatial layer toggles (Zones, Weather Stations, Shortest Baseline)
  const bindLayerToggle = (id, initialVal, onChange) => {
    const el = $id(id);
    if (!el) return initialVal;
    const current = getToggleChecked(el, initialVal);
    setToggleChecked(el, current);

    if (el.tagName === 'INPUT' && el.type === 'checkbox') {
      el.addEventListener('change', () => {
        const next = Boolean(el.checked);
        setToggleChecked(el, next);
        onChange(next);
      });
    } else {
      el.addEventListener('click', () => {
        const next = !el.classList.contains('active');
        setToggleChecked(el, next);
        onChange(next);
      });
    }
    return current;
  };

  state.zonesVisible = bindLayerToggle('toggle-zones', true, (visible) => {
    state.zonesVisible = visible;
    if (mapCtrl) mapCtrl.setZones(state.zones, visible);
  });

  state.stationsVisible = bindLayerToggle('toggle-stations', false, (visible) => {
    state.stationsVisible = visible;
    if (mapCtrl) mapCtrl.setWeatherStations(state.tempStations, visible);
  });

  state.baselineVisible = bindLayerToggle('toggle-baseline', true, (visible) => {
    state.baselineVisible = visible;
    if (mapCtrl) mapCtrl.setBaselineVisible(visible);
  });

  state.taxisVisible = bindLayerToggle('toggle-taxis', false, (visible) => {
    setTaxisLayerVisible(visible);
  });

  const ltaTaxiPill = $id('lta-taxi-pill');
  if (ltaTaxiPill) {
    ltaTaxiPill.addEventListener('click', () => {
      setTaxisLayerVisible(!state.taxisVisible);
    });
  }

  // 3B. Google Maps Travel Mode Pill Bar ('multimodal' | 'walk' | 'transit')
  const travelModeGroup = $id('travel-mode-group');
  if (travelModeGroup) {
    const syncTravelModeTabs = () => {
      travelModeGroup.querySelectorAll('[data-mode]').forEach((tab) => {
        const isActive = (tab.dataset.mode || 'multimodal') === state.travelMode;
        tab.classList.toggle('active', isActive);
        tab.setAttribute('aria-selected', isActive ? 'true' : 'false');
      });
    };
    syncTravelModeTabs();

    travelModeGroup.querySelectorAll('[data-mode]').forEach((tab) => {
      tab.addEventListener('click', () => {
        const nextMode = tab.dataset.mode || 'multimodal';
        if (nextMode === state.travelMode) return;
        state.travelMode = nextMode;
        // Let backend's primary recommended route for the chosen mode take focus
        state.selectedRouteId = null;
        syncTravelModeTabs();
        computeRoutes();
      });
    });
  }

  // 4. Weather Scenario Simulator ('', 'scorcher', 'downpour', 'evening')
  const simGroup = $id('weather-sim-group');
  if (simGroup) {
    simGroup.querySelectorAll('[data-sim]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const rawSim = (btn.dataset.sim || '').trim();
        state.weatherOverride =
          !rawSim || rawSim === 'live' || rawSim === 'nea' ? null : rawSim;

        simGroup.querySelectorAll('[data-sim]').forEach((b) => {
          const active = b === btn;
          b.classList.toggle('active', active);
          b.setAttribute('aria-pressed', active ? 'true' : 'false');
        });
        computeRoutes();
      });
    });
  }

  // 5. Origin & Destination Autocomplete + Map Pick + Swap
  const bindWaypointInput = (kind, inputId) => {
    const inputEl = $id(inputId);
    if (!inputEl) return;

    inputEl.addEventListener('input', () => {
      if (searchTimers[kind]) clearTimeout(searchTimers[kind]);
      searchTimers[kind] = setTimeout(() => {
        runPlaceSearch(kind, inputEl.value);
      }, 220);
    });

    inputEl.addEventListener('focus', () => {
      const otherKind = kind === 'origin' ? 'destination' : 'origin';
      closeAutocomplete(otherKind);
      runPlaceSearch(kind, inputEl.value);
    });

    inputEl.addEventListener('keydown', (evt) => {
      if (evt.key === 'Escape') {
        closeAutocomplete(kind);
      } else if (evt.key === 'Enter') {
        evt.preventDefault();
        const box = kind === 'origin' ? $id('origin-results') : $id('dest-results');
        const firstBtn = box?.querySelector('.autocomplete-item');
        if (firstBtn) {
          firstBtn.click();
        }
      }
    });
  };

  bindWaypointInput('origin', 'origin-input');
  bindWaypointInput('destination', 'dest-input');

  document.addEventListener('click', (evt) => {
    const target = evt.target;
    if (
      target instanceof Element &&
      !target.closest('#origin-input, #origin-results, #dest-input, #dest-results')
    ) {
      closeAutocomplete();
    }
  });

  const btnPickOrigin = $id('btn-pick-origin');
  if (btnPickOrigin) {
    btnPickOrigin.addEventListener('click', () => {
      setPickModeUI(state.pickMode === 'origin' ? null : 'origin');
    });
  }

  const btnPickDest = $id('btn-pick-dest');
  if (btnPickDest) {
    btnPickDest.addEventListener('click', () => {
      setPickModeUI(state.pickMode === 'destination' ? null : 'destination');
    });
  }

  const btnSwap = $id('btn-swap-points');
  if (btnSwap) {
    btnSwap.addEventListener('click', () => {
      const prevOrigin = state.origin;
      state.origin = state.destination;
      state.destination = prevOrigin;
      state.activePresetId = null;

      const originInput = $id('origin-input');
      const destInput = $id('dest-input');
      if (originInput) originInput.value = state.origin?.name || '';
      if (destInput) destInput.value = state.destination?.name || '';

      renderPresetChips();
      computeRoutes();
    });
  }

  // 6. Hybrid Experience Prompt, Quick Vibe Chips & Sliders
  const promptEl = $id('experience-prompt');
  if (promptEl) {
    promptEl.addEventListener('keydown', (evt) => {
      if ((evt.metaKey || evt.ctrlKey) && evt.key === 'Enter') {
        evt.preventDefault();
        computeRoutes();
      }
    });
  }

  const vibeWrap = $id('quick-vibe-chips');
  if (vibeWrap) {
    vibeWrap.querySelectorAll('[data-vibe]').forEach((chip) => {
      chip.addEventListener('click', () => {
        const isNowActive = !chip.classList.contains('active');
        chip.classList.toggle('active', isNowActive);

        const { phrase, nudges } = inferVibeBehavior(
          chip.dataset.vibe || '',
          chip.textContent || ''
        );

        const textarea = $id('experience-prompt');
        if (textarea && phrase) {
          const current = textarea.value.trim();
          if (isNowActive) {
            if (!current.toLowerCase().includes(phrase.toLowerCase())) {
              textarea.value = current
                ? `${current.replace(/[.\s]+$/, '')}. ${phrase}.`
                : `${phrase}.`;
            }
            const nextSliders = { ...state.sliders };
            for (const [k, targetVal] of Object.entries(nudges)) {
              if (k in nextSliders) {
                nextSliders[k] = Math.max(nextSliders[k], targetVal);
              }
            }
            syncSlidersToDOM(nextSliders);
          } else {
            const escaped = phrase.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
            textarea.value = current
              .replace(new RegExp(`\\s*${escaped}\\.?`, 'ig'), '')
              .replace(/^\.\s*/, '')
              .trim();
          }
          state.prompt = textarea.value.trim();
        }

        state.activePresetId = null;
        renderPresetChips();
        computeRoutes();
      });
    });
  }

  for (const key of SLIDER_KEYS) {
    const sliderEl = $id(`slider-${key}`);
    if (!sliderEl) continue;
    sliderEl.addEventListener('input', () => {
      const val = clamp(Math.round(Number(sliderEl.value)), 0, 100);
      state.sliders[key] = val;
      const valEl = $id(`val-${key}`);
      if (valEl) valEl.textContent = `${val}%`;
      state.activePresetId = null;
      renderPresetChips();
      scheduleDebouncedRouteCompute(350);
    });
  }

  const btnPlan = $id('btn-plan-route');
  if (btnPlan) {
    btnPlan.addEventListener('click', () => {
      computeRoutes();
    });
  }

  // 7. Sensory Timeline Metric Tabs ('temp' | 'shade' | 'views' | 'shops')
  const metricTabs = $id('timeline-metric-tabs');
  if (metricTabs) {
    metricTabs.querySelectorAll('[data-metric]').forEach((tab) => {
      tab.addEventListener('click', () => {
        state.timelineMetric = tab.dataset.metric || 'temp';
        metricTabs.querySelectorAll('[data-metric]').forEach((t) => {
          const active = t === tab;
          t.classList.toggle('active', active);
          t.setAttribute('aria-selected', active ? 'true' : 'false');
        });
        updateTimelineBarsMetricsAndColors();
      });
    });
  }

  // 8. MCP Inspector & Settings Modals
  const openMcpModal = () => {
    setModalOpen('mcp-modal', true);
    renderMcpTraces();
    if (!state.mcpApis || state.mcpApis.length === 0) {
      runMcpCatalogSearch();
    }
  };

  $id('mcp-status-pill')?.addEventListener('click', openMcpModal);
  $id('btn-open-mcp')?.addEventListener('click', openMcpModal);
  $id('btn-close-mcp')?.addEventListener('click', () => setModalOpen('mcp-modal', false));

  $id('btn-mcp-search')?.addEventListener('click', runMcpCatalogSearch);
  $id('mcp-search-input')?.addEventListener('keydown', (evt) => {
    if (evt.key === 'Enter') {
      evt.preventDefault();
      runMcpCatalogSearch();
    }
  });

  $id('btn-open-settings')?.addEventListener('click', () => {
    const tokenInput = $id('input-onemap-token');
    const geminiInput = $id('input-gemini-key');
    const ltaInput = $id('input-lta-key');
    if (tokenInput) tokenInput.value = state.onemapToken;
    if (geminiInput) geminiInput.value = state.geminiApiKey;
    if (ltaInput) ltaInput.value = state.ltaAccountKey;
    setModalOpen('settings-modal', true);
  });
  $id('btn-close-settings')?.addEventListener('click', () =>
    setModalOpen('settings-modal', false)
  );
  $id('btn-test-onemap')?.addEventListener('click', testOneMapMcpConnection);
  $id('btn-save-settings')?.addEventListener('click', saveSettingsAndRefresh);

  // Close modals on backdrop click or Escape key
  ['mcp-modal', 'settings-modal'].forEach((modalId) => {
    const modalEl = $id(modalId);
    if (!modalEl) return;
    modalEl.addEventListener('click', (evt) => {
      if (evt.target === modalEl) {
        setModalOpen(modalId, false);
      }
    });
  });

  document.addEventListener('keydown', (evt) => {
    if (evt.key === 'Escape') {
      setModalOpen('mcp-modal', false);
      setModalOpen('settings-modal', false);
      if (state.pickMode) {
        setPickModeUI(null);
      }
    }
  });
}

// ---------------------------------------------------------------------------
// Application Bootstrap (`init`)
// ---------------------------------------------------------------------------

async function init() {
  injectZeroSpecificityFallbacks();

  // Load saved optional credentials from localStorage
  state.onemapToken = readStorage(STORAGE_KEYS.onemapToken);
  state.geminiApiKey = readStorage(STORAGE_KEYS.geminiKey);
  state.ltaAccountKey = readStorage(STORAGE_KEYS.ltaKey);

  const tokenInput = $id('input-onemap-token');
  const geminiInput = $id('input-gemini-key');
  const ltaInput = $id('input-lta-key');
  if (tokenInput && state.onemapToken) tokenInput.value = state.onemapToken;
  if (geminiInput && state.geminiApiKey) geminiInput.value = state.geminiApiKey;
  if (ltaInput && state.ltaAccountKey) ltaInput.value = state.ltaAccountKey;

  // Initialize Leaflet + SLA OneMap controller in daylight 'Default' style
  if ($id('map-canvas')) {
    try {
      mapCtrl = new BreezeMapController('map-canvas', {
        onSelectRoute: (routeId) => selectRoute(routeId),
        onHoverSegment: (seg) => handleMapHoverSegment(seg),
        onMapPickPoint: (lat, lng, mode) => handleMapPickPoint(lat, lng, mode),
      });
      mapCtrl.setBasemap(state.basemapStyle);
    } catch (err) {
      console.error('[BreezeSG] Failed to initialize BreezeMapController:', err);
    }
  }

  wireUIControls();
  syncSlidersToDOM(state.sliders);

  // Bootstrap Singapore spatial graph, NEA live telemetry & MCP catalog
  setLoading(true, 'Connecting to Singapore NEA & SLA OneMap MCPs…');

  try {
    const resp = await fetch('/api/bootstrap');
    if (!resp.ok) throw new Error(`Bootstrap HTTP ${resp.status}`);
    const data = await resp.json();

    state.presets =
      Array.isArray(data.presets) && data.presets.length > 0
        ? data.presets
        : [FALLBACK_PRESET];
    state.places = Array.isArray(data.places) ? data.places : [];
    state.zones = Array.isArray(data.zones) ? data.zones : [];
    state.tempStations = Array.isArray(data.weather?.stations?.temperature)
      ? data.weather.stations.temperature
      : [];
    state.mcpTraces = Array.isArray(data.traces) ? data.traces : [];
    state.mcpApis = Array.isArray(data.mcp?.official_apis)
      ? data.mcp.official_apis
      : [];

    if (mapCtrl) {
      mapCtrl.setZones(state.zones, state.zonesVisible);
      mapCtrl.setWeatherStations(state.tempStations, state.stationsVisible);
    }

    updateTopTelemetry({
      weatherSummary: data.weather?.summary,
      mcpStatus: data.mcp,
    });
    if (data.transport_context) {
      updateTransportTelemetry(data.transport_context);
    }
    renderMcpTraces();
    renderMcpApis(state.mcpApis);

    // Automatically activate and compute the first preset (Bugis -> Raffles Place)
    applyPreset(state.presets[0], true);
  } catch (err) {
    console.warn('[BreezeSG] Bootstrap fallback activated:', err);
    state.presets = [FALLBACK_PRESET];
    applyPreset(FALLBACK_PRESET, true);
  }
}

if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', init);
} else {
  init();
}
