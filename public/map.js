/**
 * BreezeSG Interactive Map Controller (`BreezeMapController`)
 * Google Maps + Material Design 3 visual language over Official Singapore
 * Land Authority (SLA) OneMap tiles, rendering cased sensory polylines,
 * micro-climate experience halos, NEA live weather station chips,
 * and Google Maps origin/destination & pitstop markers.
 *
 * Relies on global `L` (Leaflet 1.9.4 loaded via CDN in `index.html`).
 */

const CENTRAL_SG_CENTER = [1.2925, 103.8525];
const DEFAULT_ZOOM = 14;
const SG_MAX_BOUNDS = [
  [1.14, 103.55],
  [1.50, 104.12],
];

const ONEMAP_STYLES = {
  default: 'Default',
  grey: 'Grey',
  night: 'Night',
  original: 'Original',
};

// Googley Semantic Palette (Google Maps & Material 3)
const GOOGLEY_ENV_COLORS = {
  mrt_transit: '#005EC4',       // Singapore MRT Rail Default (DTL Blue; overridden per line)
  aircon_mall: '#1A73E8',       // Google Blue
  tree_canopy: '#1E8E3E',       // Google Green
  waterfront: '#039BE5',        // Cyan-Blue
  five_foot_way: '#F9AB00',     // Google Yellow / Amber
  sheltered_linkway: '#9334E6', // Indigo / Purple
  urban_street: '#FA7B17',      // Google Orange
  sun_exposed: '#EA4335',       // Google Red
};

const PITSTOP_META = {
  kopi: { icon: '☕', label: 'Kopi & Cafe', color: '#E37400', tint: '#FEF7E0' },
  cafe: { icon: '☕', label: 'Specialty Cafe', color: '#E37400', tint: '#FEF7E0' },
  hawker: { icon: '🍜', label: 'Hawker Stop', color: '#D93025', tint: '#FCE8E6' },
  food: { icon: '🍜', label: 'Local Food', color: '#D93025', tint: '#FCE8E6' },
  shops: { icon: '🛍️', label: 'Indie Shops', color: '#8430CE', tint: '#F3E8FD' },
  retail: { icon: '🛍️', label: 'Boutique & Retail', color: '#8430CE', tint: '#F3E8FD' },
  viewpoint: { icon: '📸', label: 'Scenic Lookout', color: '#1E8E3E', tint: '#E6F4EA' },
  view: { icon: '📸', label: 'Photo Spot', color: '#1E8E3E', tint: '#E6F4EA' },
};

let stylesInjected = false;

function escapeHtml(value) {
  if (value === null || value === undefined) return '';
  return String(value)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

/**
 * Converts GeoJSON `[lng, lat]` pairs into Leaflet `[lat, lng]` pairs.
 */
function toLeafletLatLngs(coords) {
  if (!Array.isArray(coords)) return [];
  const out = [];
  for (let i = 0; i < coords.length; i += 1) {
    const pt = coords[i];
    if (Array.isArray(pt) && pt.length >= 2) {
      const lng = Number(pt[0]);
      const lat = Number(pt[1]);
      if (Number.isFinite(lat) && Number.isFinite(lng)) {
        out.push([lat, lng]);
      }
    }
  }
  return out;
}

/**
 * Injects scoped Material Design 3 / Google Maps styling for markers,
 * floating white pill chips, callout tooltips, popups, and zoom controls.
 */
function ensureMapStylesInjected() {
  if (stylesInjected || typeof document === 'undefined') return;
  stylesInjected = true;

  const styleEl = document.createElement('style');
  styleEl.id = 'breeze-google-maps-styles';
  styleEl.textContent = `
    .breeze-pick-mode,
    .breeze-pick-mode .leaflet-interactive,
    .breeze-pick-mode .leaflet-grab {
      cursor: crosshair !important;
    }

    /* Crisp Google Maps Daylight & Night Tile Tuning */
    .breeze-map-daylight-tiles .leaflet-tile-pane {
      filter: saturate(1.03) contrast(1.01);
    }

    .breeze-map-night-tiles .leaflet-tile-pane {
      filter: saturate(1.06) contrast(1.04);
    }

    /* Google Maps Style Floating Zoom Control */
    .leaflet-control-zoom {
      border: none !important;
      border-radius: 8px !important;
      overflow: hidden;
      box-shadow: 0 1px 4px rgba(60, 64, 67, 0.3), 0 2px 6px 2px rgba(60, 64, 67, 0.15) !important;
    }

    .leaflet-control-zoom a {
      background-color: #FFFFFF !important;
      color: #5F6368 !important;
      border-bottom: 1px solid #E8EAED !important;
      width: 36px !important;
      height: 36px !important;
      line-height: 36px !important;
      font-weight: 500 !important;
      transition: background-color 0.15s ease, color 0.15s ease;
    }

    .leaflet-control-zoom a:hover {
      background-color: #F8F9FA !important;
      color: #202124 !important;
    }

    .leaflet-control-zoom a:last-child {
      border-bottom: none !important;
    }

    /* Material Design 3 Callout Tooltips */
    .leaflet-tooltip.breeze-gm-tooltip {
      background: #FFFFFF;
      border: 1px solid #DADCE0;
      border-radius: 12px;
      color: #202124;
      padding: 10px 12px;
      box-shadow: 0 4px 12px rgba(60, 64, 67, 0.22), 0 1px 3px rgba(60, 64, 67, 0.14);
      font-family: "Google Sans", Roboto, Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      font-size: 12px;
      line-height: 1.42;
      max-width: 276px;
      white-space: normal;
      pointer-events: none;
    }

    .leaflet-tooltip.breeze-gm-tooltip::before {
      display: none;
    }

    .breeze-gm-tt-header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      margin-bottom: 4px;
    }

    .breeze-gm-badge {
      display: inline-flex;
      align-items: center;
      gap: 4px;
      font-size: 11px;
      font-weight: 600;
      letter-spacing: 0.01em;
      padding: 2px 8px;
      border-radius: 999px;
      background: #F1F3F4;
      color: #1A73E8;
    }

    .breeze-gm-title {
      font-weight: 600;
      font-size: 13px;
      color: #202124;
      margin-bottom: 2px;
      letter-spacing: -0.01em;
    }

    .breeze-gm-note {
      font-size: 11.5px;
      color: #5F6368;
      line-height: 1.4;
    }

    .breeze-gm-metrics {
      display: flex;
      flex-wrap: wrap;
      gap: 5px;
      margin-top: 7px;
      padding-top: 7px;
      border-top: 1px solid #E8EAED;
      font-size: 11px;
      color: #3C4043;
    }

    .breeze-gm-metric {
      background: #F8F9FA;
      border: 1px solid #E8EAED;
      color: #3C4043;
      font-weight: 500;
      padding: 2px 7px;
      border-radius: 6px;
      font-variant-numeric: tabular-nums;
    }

    /* Material Design 3 Popups */
    .breeze-gm-popup .leaflet-popup-content-wrapper {
      background: #FFFFFF;
      color: #202124;
      border: 1px solid #DADCE0;
      border-radius: 14px;
      box-shadow: 0 6px 20px rgba(60, 64, 67, 0.26), 0 2px 6px rgba(60, 64, 67, 0.14);
      padding: 2px;
      font-family: "Google Sans", Roboto, Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    }

    .breeze-gm-popup .leaflet-popup-content {
      margin: 12px 14px;
      line-height: 1.45;
      min-width: 215px;
    }

    .breeze-gm-popup .leaflet-popup-tip {
      background: #FFFFFF;
      border: 1px solid #DADCE0;
    }

    .breeze-gm-popup .leaflet-popup-close-button {
      color: #5F6368 !important;
      top: 8px !important;
      right: 9px !important;
      font-size: 18px !important;
    }

    .breeze-gm-popup .leaflet-popup-close-button:hover {
      color: #202124 !important;
    }

    /* Origin (A) — Crisp Google Maps Origin Circle */
    .breeze-gm-origin-icon {
      background: transparent !important;
      border: none !important;
    }

    .breeze-gm-origin-wrap {
      position: relative;
      width: 32px;
      height: 32px;
      display: flex;
      align-items: center;
      justify-content: center;
    }

    .breeze-gm-origin-halo {
      position: absolute;
      inset: 1px;
      border-radius: 50%;
      background: rgba(26, 115, 232, 0.18);
      animation: breezeGmOriginPulse 2.4s ease-in-out infinite;
      pointer-events: none;
    }

    .breeze-gm-origin-ring {
      position: relative;
      width: 20px;
      height: 20px;
      border-radius: 50%;
      background: #FFFFFF;
      border: 4.5px solid #1A73E8;
      box-shadow: 0 2px 6px rgba(60, 64, 67, 0.38), 0 0 0 1.5px #FFFFFF;
      box-sizing: border-box;
      transition: transform 0.15s ease;
    }

    .breeze-gm-origin-wrap:hover .breeze-gm-origin-ring {
      transform: scale(1.12);
    }

    /* Destination (B) — Iconic Google Red Teardrop SVG Pin */
    .breeze-gm-dest-icon {
      background: transparent !important;
      border: none !important;
    }

    .breeze-gm-dest-pin {
      width: 30px;
      height: 42px;
      display: block;
      filter: drop-shadow(0 3px 5px rgba(60, 64, 67, 0.38));
      transition: transform 0.16s cubic-bezier(0.2, 0, 0, 1);
      transform-origin: 50% 95%;
    }

    .breeze-gm-dest-pin:hover {
      transform: translateY(-2px) scale(1.06);
    }

    /* Material 3 White Floating Pill Chips (Pitstops & NEA Stations) */
    .breeze-gm-pill-icon {
      background: transparent !important;
      border: none !important;
    }

    .breeze-gm-pill {
      display: inline-flex;
      align-items: center;
      gap: 5px;
      padding: 4px 10px 4px 6px;
      border-radius: 999px;
      background: #FFFFFF;
      color: #202124;
      border: 1px solid #DADCE0;
      box-shadow: 0 2px 6px rgba(60, 64, 67, 0.28), 0 1px 2px rgba(60, 64, 67, 0.15);
      font-family: "Google Sans", Roboto, Inter, -apple-system, BlinkMacSystemFont, sans-serif;
      font-size: 11.5px;
      font-weight: 600;
      letter-spacing: -0.005em;
      white-space: nowrap;
      transform: translate(-50%, -50%);
      transition: transform 0.15s ease, box-shadow 0.15s ease, border-color 0.15s ease;
    }

    .breeze-gm-pill:hover {
      transform: translate(-50%, -56%) scale(1.04);
      border-color: #1A73E8;
      box-shadow: 0 4px 10px rgba(60, 64, 67, 0.34);
    }

    .breeze-gm-pill-emoji-badge {
      width: 20px;
      height: 20px;
      border-radius: 50%;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      font-size: 12px;
      line-height: 1;
      flex-shrink: 0;
    }

    .breeze-gm-pill-label {
      max-width: 120px;
      overflow: hidden;
      text-overflow: ellipsis;
      color: #202124;
    }

    /* NEA Weather Station Compact Material Pill */
    .breeze-gm-weather-pill {
      display: inline-flex;
      align-items: center;
      gap: 5px;
      padding: 3.5px 9px;
      border-radius: 999px;
      background: #FFFFFF;
      color: #202124;
      border: 1px solid #DADCE0;
      box-shadow: 0 2px 6px rgba(60, 64, 67, 0.28);
      font-family: "Google Sans", Roboto, Inter, -apple-system, BlinkMacSystemFont, sans-serif;
      font-size: 11px;
      font-weight: 600;
      font-variant-numeric: tabular-nums;
      white-space: nowrap;
      transform: translate(-50%, -50%);
      transition: transform 0.15s ease, box-shadow 0.15s ease, border-color 0.15s ease;
    }

    .breeze-gm-weather-pill:hover {
      transform: translate(-50%, -55%) scale(1.06);
      border-color: #1A73E8;
      box-shadow: 0 4px 10px rgba(60, 64, 67, 0.32);
    }

    .breeze-gm-weather-dot {
      width: 8px;
      height: 8px;
      border-radius: 50%;
      flex-shrink: 0;
    }

    /* Live LTA Taxi Mini Pill / Dot (#FBBC04 with crisp white Material 3 border) */
    .breeze-gm-taxi-dot {
      width: 20px;
      height: 20px;
      border-radius: 50%;
      background: #FBBC04;
      border: 2.2px solid #FFFFFF;
      box-shadow: 0 1px 4px rgba(60, 64, 67, 0.38), 0 0 0 1px rgba(227, 116, 0, 0.28);
      display: inline-flex;
      align-items: center;
      justify-content: center;
      font-size: 10.5px;
      line-height: 1;
      transform: translate(-50%, -50%);
      transition: transform 0.14s ease, box-shadow 0.14s ease;
    }

    .breeze-gm-taxi-dot:hover {
      transform: translate(-50%, -56%) scale(1.22);
      box-shadow: 0 3px 8px rgba(60, 64, 67, 0.44), 0 0 0 2px #FFFFFF;
      z-index: 20;
    }

    /* Google Maps MRT Station Boarding & Alighting Pills */
    .breeze-gm-mrt-pill {
      display: inline-flex;
      align-items: center;
      gap: 5px;
      padding: 4px 10px 4px 6px;
      border-radius: 999px;
      background: #FFFFFF;
      color: #202124;
      border: 1.5px solid var(--mrt-line-color, #005EC4);
      box-shadow: 0 2px 8px rgba(60, 64, 67, 0.32), 0 1px 2px rgba(60, 64, 67, 0.18);
      font-family: "Google Sans", Roboto, Inter, -apple-system, BlinkMacSystemFont, sans-serif;
      font-size: 11.5px;
      font-weight: 700;
      letter-spacing: -0.005em;
      white-space: nowrap;
      transform: translate(-50%, -50%);
      transition: transform 0.15s ease, box-shadow 0.15s ease;
    }

    .breeze-gm-mrt-pill:hover {
      transform: translate(-50%, -56%) scale(1.05);
      box-shadow: 0 4px 12px rgba(60, 64, 67, 0.38);
    }

    .breeze-gm-mrt-code {
      display: inline-flex;
      align-items: center;
      gap: 2px;
      padding: 1.5px 6px;
      border-radius: 999px;
      background: var(--mrt-line-color, #005EC4);
      color: #FFFFFF;
      font-size: 10px;
      font-weight: 800;
      letter-spacing: 0.02em;
    }

    .breeze-gm-mrt-crowd {
      padding: 1px 6px;
      border-radius: 999px;
      background: #E6F4EA;
      color: #137333;
      font-size: 10px;
      font-weight: 700;
    }

    /* Highlighted Micro-Segment Pulsing Google Maps Puck (non-interactive to prevent hover flicker) */
    .breeze-seg-pulse-icon {
      background: transparent !important;
      border: none !important;
      pointer-events: none !important;
    }

    .breeze-seg-pulse-wrap {
      position: relative;
      width: 34px;
      height: 34px;
      display: flex;
      align-items: center;
      justify-content: center;
      pointer-events: none !important;
    }

    .breeze-seg-pulse-ring {
      position: absolute;
      inset: 0;
      border-radius: 50%;
      border: 2.5px solid var(--seg-pulse-color, #1A73E8);
      background: rgba(26, 115, 232, 0.14);
      opacity: 0.9;
      animation: breezeSegPing 1.35s cubic-bezier(0, 0, 0.2, 1) infinite;
      pointer-events: none !important;
    }

    .breeze-seg-pulse-dot {
      width: 13px;
      height: 13px;
      border-radius: 50%;
      background: var(--seg-pulse-color, #1A73E8);
      border: 2.5px solid #FFFFFF;
      box-shadow: 0 2px 6px rgba(60, 64, 67, 0.42);
      pointer-events: none !important;
    }

    @keyframes breezeSegPing {
      0% {
        transform: scale(0.45);
        opacity: 0.95;
      }
      100% {
        transform: scale(1.45);
        opacity: 0;
      }
    }

    @keyframes breezeGmOriginPulse {
      0%, 100% {
        transform: scale(0.88);
        opacity: 0.65;
      }
      50% {
        transform: scale(1.18);
        opacity: 1;
      }
    }
  `;
  document.head.appendChild(styleEl);
}

export class BreezeMapController {
  /**
   * @param {string | HTMLElement} containerId
   * @param {object} callbacks
   * @param {(routeId: string) => void} [callbacks.onSelectRoute]
   * @param {(segmentOrNull: object | null) => void} [callbacks.onHoverSegment]
   * @param {(lat: number, lng: number, mode: 'origin' | 'destination') => void} [callbacks.onMapPickPoint]
   */
  constructor(containerId, callbacks = {}) {
    if (typeof L === 'undefined') {
      throw new Error('Leaflet (`L`) must be loaded before initializing BreezeMapController.');
    }

    ensureMapStylesInjected();

    this.callbacks = callbacks || {};
    this.container =
      typeof containerId === 'string'
        ? document.getElementById(containerId.replace(/^#/, ''))
        : containerId;

    if (!this.container) {
      throw new Error(`Map container "${containerId}" not found in DOM.`);
    }

    // Internal controller state — defaults to bright daylight Google Maps aesthetic ('Default')
    this.basemapStyle = 'Default';
    this.tileLayer = null;
    this.zonesData = [];
    this.zonesVisible = true;
    this.weatherStationsData = [];
    this.weatherStationsVisible = false;
    this.taxisData = [];
    this.taxisVisible = false;

    this.routePayload = null;
    this.selectedRouteId = null;
    this.colorLens = 'env';
    this.showBaseline = true;
    this.highlightedSegmentIndex = null;
    this.pickMode = null;

    // Cache of rendered active segment polylines for instant `setColorLens` recoloring
    this._activeSegmentItems = [];

    // Initialize Leaflet centered on Central Singapore
    this.map = L.map(this.container, {
      center: CENTRAL_SG_CENTER,
      zoom: DEFAULT_ZOOM,
      minZoom: 11,
      maxZoom: 19,
      zoomControl: false,
      maxBounds: SG_MAX_BOUNDS,
      maxBoundsViscosity: 0.75,
      preferCanvas: false,
    });

    L.control.zoom({ position: 'bottomright' }).addTo(this.map);

    // Dedicated panes for clean Google Maps z-ordering
    this._createMapPanes();

    this.zonesGroup = L.layerGroup().addTo(this.map);
    this.baselineGroup = L.layerGroup().addTo(this.map);
    this.inactiveRoutesGroup = L.layerGroup().addTo(this.map);
    this.activeRouteGroup = L.layerGroup().addTo(this.map);
    this.highlightGroup = L.layerGroup().addTo(this.map);
    this.taxisGroup = L.layerGroup();
    this.weatherGroup = L.layerGroup();
    this.pitstopsGroup = L.layerGroup().addTo(this.map);
    this.transitStationsGroup = L.layerGroup().addTo(this.map);
    this.endpointsGroup = L.layerGroup().addTo(this.map);

    // Default bright daylight SLA OneMap basemap
    this.setBasemap('Default');

    // Map-wide click listener for origin/destination coordinate picking
    this.map.on('click', (evt) => {
      if (this.pickMode === 'origin' || this.pickMode === 'destination') {
        this._emitMapPick(evt.latlng.lat, evt.latlng.lng);
      }
    });

    // Keep map tiles crisp when layout panels resize
    if (typeof ResizeObserver !== 'undefined') {
      this._resizeObserver = new ResizeObserver(() => {
        if (this.map) {
          this.map.invalidateSize({ pan: false });
        }
      });
      this._resizeObserver.observe(this.container);
    }
  }

  _createMapPanes() {
    const paneSpecs = [
      ['breezeZonesPane', 360],
      ['breezeBaselinePane', 410],
      ['breezeInactiveRoutesPane', 430],
      ['breezeActiveRoutePane', 460],
      ['breezeHighlightPane', 485],
      ['breezeTaxisPane', 605],
      ['breezeWeatherPane', 610],
      ['breezePitstopsPane', 630],
      ['breezeTransitStationsPane', 640],
      ['breezeEndpointsPane', 650],
    ];

    for (const [name, zIndex] of paneSpecs) {
      const pane = this.map.createPane(name);
      pane.style.zIndex = String(zIndex);
      if (name === 'breezeHighlightPane') {
        pane.style.pointerEvents = 'none';
      }
    }
  }

  _emitMapPick(lat, lng) {
    if (
      (this.pickMode === 'origin' || this.pickMode === 'destination') &&
      typeof this.callbacks.onMapPickPoint === 'function'
    ) {
      this.callbacks.onMapPickPoint(
        Number(lat.toFixed(6)),
        Number(lng.toFixed(6)),
        this.pickMode
      );
    }
  }

  /**
   * Switches Official SLA OneMap basemap style (`'Default'`, `'Grey'`, or `'Night'`).
   * @param {'Default' | 'Grey' | 'Night'} [styleName='Default']
   */
  setBasemap(styleName = 'Default') {
    const key = String(styleName || 'Default').trim().toLowerCase();
    const resolvedStyle = ONEMAP_STYLES[key] || 'Default';
    this.basemapStyle = resolvedStyle;

    const tileUrl = `https://www.onemap.gov.sg/maps/tiles/${resolvedStyle}/{z}/{x}/{y}.png`;

    if (this.tileLayer) {
      this.map.removeLayer(this.tileLayer);
    }

    this.tileLayer = L.tileLayer(tileUrl, {
      maxZoom: 19,
      minZoom: 11,
      crossOrigin: true,
      attribution: 'SLA OneMap &middot; OpenStreetMap',
    });
    this.tileLayer.addTo(this.map);

    const isNight = resolvedStyle === 'Night';
    this.container.classList.toggle('breeze-map-night-tiles', isNight);
    this.container.classList.toggle('breeze-map-daylight-tiles', !isNight);

    // Refresh zones & route casings for optimal contrast on daylight vs night tiles
    if (this.zonesData.length > 0 && this.zonesVisible) {
      this.setZones(this.zonesData, true);
    }
    if (this.routePayload) {
      this._drawBaselineLayer();
      this._drawRouteLayers();
    }
  }

  /**
   * Renders subtle circular micro-environment halos color-coded by `zone.env_type`.
   * @param {Array<object> | boolean} zones
   * @param {boolean} [visible=true]
   */
  setZones(zones, visible = true) {
    if (typeof zones === 'boolean') {
      this.zonesVisible = zones;
    } else {
      if (Array.isArray(zones)) {
        this.zonesData = zones;
      }
      this.zonesVisible = Boolean(visible);
    }

    this.zonesGroup.clearLayers();

    if (!this.zonesVisible) {
      if (this.map.hasLayer(this.zonesGroup)) {
        this.map.removeLayer(this.zonesGroup);
      }
      return;
    }

    if (!this.map.hasLayer(this.zonesGroup)) {
      this.zonesGroup.addTo(this.map);
    }

    const isNight = this.basemapStyle === 'Night';
    const baseFillOpacity = isNight ? 0.11 : 0.085;
    const baseStrokeOpacity = isNight ? 0.52 : 0.46;

    for (const zone of this.zonesData) {
      if (!zone || !Number.isFinite(Number(zone.lat)) || !Number.isFinite(Number(zone.lng))) {
        continue;
      }

      const color = GOOGLEY_ENV_COLORS[zone.env_type] || '#1A73E8';
      const radius = Number(zone.radius_m) > 0 ? Number(zone.radius_m) : 280;

      const circle = L.circle([Number(zone.lat), Number(zone.lng)], {
        pane: 'breezeZonesPane',
        radius,
        color,
        weight: 1.4,
        opacity: baseStrokeOpacity,
        dashArray: '5 5',
        fillColor: color,
        fillOpacity: baseFillOpacity,
        interactive: true,
      });

      const tooltipHtml = `
        <div class="breeze-gm-tt-header">
          <span class="breeze-gm-badge" style="color:${color}; background:${color}18;">
            ${escapeHtml(zone.badge || zone.env_type)}
          </span>
        </div>
        <div class="breeze-gm-title">${escapeHtml(zone.name)}</div>
        <div class="breeze-gm-note">${escapeHtml(zone.note || '')}</div>
      `;

      circle.bindTooltip(tooltipHtml, {
        className: 'breeze-gm-tooltip',
        sticky: true,
        direction: 'top',
        offset: [0, -8],
      });

      circle.on('mouseover', () => {
        if (this.pickMode) return;
        circle.setStyle({
          weight: 2.2,
          opacity: 0.85,
          fillOpacity: baseFillOpacity + 0.07,
        });
      });

      circle.on('mouseout', () => {
        circle.setStyle({
          weight: 1.4,
          opacity: baseStrokeOpacity,
          fillOpacity: baseFillOpacity,
        });
      });

      circle.on('click', (evt) => {
        if (this.pickMode) {
          L.DomEvent.stopPropagation(evt);
          this._emitMapPick(evt.latlng.lat, evt.latlng.lng);
        }
      });

      circle.addTo(this.zonesGroup);
    }
  }

  /**
   * Renders NEA live weather station white Material 3 pill chips (`station.value.toFixed(1) + '°C'`).
   * @param {Array<object> | boolean} tempStations
   * @param {boolean} [visible=false]
   */
  setWeatherStations(tempStations, visible = false) {
    if (typeof tempStations === 'boolean') {
      this.weatherStationsVisible = tempStations;
    } else {
      if (Array.isArray(tempStations)) {
        this.weatherStationsData = tempStations;
      }
      this.weatherStationsVisible = Boolean(visible);
    }

    this.weatherGroup.clearLayers();

    if (!this.weatherStationsVisible) {
      if (this.map.hasLayer(this.weatherGroup)) {
        this.map.removeLayer(this.weatherGroup);
      }
      return;
    }

    if (!this.map.hasLayer(this.weatherGroup)) {
      this.weatherGroup.addTo(this.map);
    }

    for (const station of this.weatherStationsData) {
      const lat = Number(station?.lat);
      const lng = Number(station?.lng);
      const val = Number(station?.value);
      if (!Number.isFinite(lat) || !Number.isFinite(lng) || !Number.isFinite(val)) {
        continue;
      }

      const dotColor = this._colorForTemperature(val);
      const tempText = `${val.toFixed(1)}°C`;

      const icon = L.divIcon({
        className: 'breeze-gm-pill-icon',
        iconSize: [0, 0],
        html: `
          <div class="breeze-gm-weather-pill">
            <span class="breeze-gm-weather-dot" style="background:${dotColor};"></span>
            <span>${escapeHtml(tempText)}</span>
          </div>
        `,
      });

      const marker = L.marker([lat, lng], {
        pane: 'breezeWeatherPane',
        icon,
        keyboard: false,
      });

      marker.bindTooltip(
        `
          <div class="breeze-gm-tt-header">
            <span class="breeze-gm-badge" style="color:${dotColor}; background:${dotColor}18;">NEA Weather Station</span>
          </div>
          <div class="breeze-gm-title">${escapeHtml(station.name || station.id || 'Singapore')}</div>
          <div class="breeze-gm-note">Live air temperature: <strong>${escapeHtml(tempText)}</strong></div>
        `,
        {
          className: 'breeze-gm-tooltip',
          direction: 'top',
          offset: [0, -14],
        }
      );

      marker.on('click', (evt) => {
        if (this.pickMode) {
          L.DomEvent.stopPropagation(evt);
          this._emitMapPick(evt.latlng.lat, evt.latlng.lng);
        }
      });

      marker.addTo(this.weatherGroup);
    }
  }

  /**
   * Renders live available LTA taxis (`#FBBC04` Material 3 mini taxi pills with white border)
   * on a dedicated layer for instant rain bail-out awareness.
   * @param {Array<{lat: number, lng: number}> | boolean} [taxis=[]]
   * @param {boolean} [visible=false]
   */
  setTaxis(taxis = [], visible = false) {
    if (typeof taxis === 'boolean') {
      this.taxisVisible = taxis;
    } else {
      if (Array.isArray(taxis)) {
        this.taxisData = taxis;
      }
      this.taxisVisible = Boolean(visible);
    }

    this.taxisGroup.clearLayers();

    if (!this.taxisVisible) {
      if (this.map.hasLayer(this.taxisGroup)) {
        this.map.removeLayer(this.taxisGroup);
      }
      return;
    }

    if (!this.map.hasLayer(this.taxisGroup)) {
      this.taxisGroup.addTo(this.map);
    }

    const maxRender = Math.min(this.taxisData.length, 250);
    for (let i = 0; i < maxRender; i += 1) {
      const taxi = this.taxisData[i];
      const lat = Number(taxi?.lat ?? (Array.isArray(taxi) ? taxi[1] : NaN));
      const lng = Number(taxi?.lng ?? (Array.isArray(taxi) ? taxi[0] : NaN));
      if (!Number.isFinite(lat) || !Number.isFinite(lng)) {
        continue;
      }

      const icon = L.divIcon({
        className: 'breeze-gm-pill-icon',
        iconSize: [0, 0],
        html: `<div class="breeze-gm-taxi-dot" aria-label="Available LTA Taxi">🚕</div>`,
      });

      const marker = L.marker([lat, lng], {
        pane: 'breezeTaxisPane',
        icon,
        keyboard: false,
      });

      marker.bindTooltip(
        `
          <div class="breeze-gm-tt-header">
            <span class="breeze-gm-badge" style="color:#8C4A00; background:#FEF7E0;">🚕 Live LTA Feed</span>
          </div>
          <div class="breeze-gm-title">Available LTA Taxi &middot; Rain Bail-Out</div>
          <div class="breeze-gm-note">GPS (${lat.toFixed(4)}, ${lng.toFixed(4)}) &middot; Street-hail or app pickup</div>
        `,
        {
          className: 'breeze-gm-tooltip',
          direction: 'top',
          offset: [0, -12],
        }
      );

      marker.on('click', (evt) => {
        if (this.pickMode) {
          L.DomEvent.stopPropagation(evt);
          this._emitMapPick(evt.latlng.lat, evt.latlng.lng);
        }
      });

      marker.addTo(this.taxisGroup);
    }
  }

  /**
   * Renders all candidate experience routes, baseline comparison path, pitstops,
   * and Google Maps origin/destination pins, fitting bounds smoothly.
   *
   * @param {object} routePayload
   * @param {string} selectedRouteId
   * @param {'env' | 'temp' | 'shade' | 'views'} [colorLens='env']
   * @param {boolean} [showBaseline=true]
   */
  renderRoutes(routePayload, selectedRouteId, colorLens = 'env', showBaseline = true) {
    this.routePayload = routePayload || null;
    const routes = Array.isArray(routePayload?.routes) ? routePayload.routes : [];

    const hasRequestedId = routes.some((r) => r.id === selectedRouteId);
    this.selectedRouteId = hasRequestedId
      ? selectedRouteId
      : routes[0]?.id || selectedRouteId || null;

    if (colorLens) {
      this.colorLens = colorLens;
    }
    this.showBaseline = Boolean(showBaseline);
    this.highlightSegment(null);

    this._drawBaselineLayer();
    this._drawRouteLayers();
    this._drawTransitStationsLayer();
    this._drawPitstopsLayer();
    this._drawEndpointsLayer();

    this._fitRoutesBounds();
  }

  /**
   * Redraws active vs inactive routes and pitstops WITHOUT resetting map zoom/pan.
   * @param {string} routeId
   * @param {'env' | 'temp' | 'shade' | 'views' | null} [colorLens=null]
   */
  selectRoute(routeId, colorLens = null) {
    if (!this.routePayload) return;
    this.selectedRouteId = routeId;
    if (colorLens) {
      this.colorLens = colorLens;
    }
    this.highlightSegment(null);
    this._drawRouteLayers();
    this._drawTransitStationsLayer();
    this._drawPitstopsLayer();
  }

  /**
   * Recolors the active route's micro-segments immediately according to the selected lens.
   * @param {'env' | 'temp' | 'shade' | 'views'} colorLens
   */
  setColorLens(colorLens) {
    this.colorLens = colorLens || 'env';

    if (this._activeSegmentItems.length > 0) {
      for (const item of this._activeSegmentItems) {
        const nextColor = this._getSegmentColor(item.segment, this.colorLens);
        item.visibleLine.setStyle({ color: nextColor });
        item.visibleLine.setTooltipContent(this._buildSegmentTooltipHtml(item.segment, nextColor));
      }
    } else if (this.routePayload) {
      this._drawRouteLayers();
    }

    if (Number.isInteger(this.highlightedSegmentIndex)) {
      this.highlightSegment(this.highlightedSegmentIndex);
    }
  }

  /**
   * Shows or hides the dashed grey shortest sun-exposed baseline polyline.
   * @param {boolean} visible
   */
  setBaselineVisible(visible) {
    this.showBaseline = Boolean(visible);
    this._drawBaselineLayer();
  }

  /**
   * Highlights a specific micro-segment on the selected route with a bright outer glow
   * polyline and a pulsing Google Maps location puck at `[seg.mid_lat, seg.mid_lng]`.
   *
   * @param {number | null} segmentIndexOrNull
   */
  highlightSegment(segmentIndexOrNull) {
    this.highlightGroup.clearLayers();

    if (!Number.isInteger(segmentIndexOrNull) || segmentIndexOrNull < 0 || !this.routePayload) {
      this.highlightedSegmentIndex = null;
      return;
    }

    const activeRoute = this._getSelectedRoute();
    if (!activeRoute || !Array.isArray(activeRoute.segments)) {
      this.highlightedSegmentIndex = null;
      return;
    }

    const seg =
      activeRoute.segments.find((s) => s.index === segmentIndexOrNull) ||
      activeRoute.segments[segmentIndexOrNull];

    if (!seg) {
      this.highlightedSegmentIndex = null;
      return;
    }

    this.highlightedSegmentIndex = segmentIndexOrNull;
    const stationCoords = activeRoute.transit_leg?.station_coords;
    const rawCoords =
      seg.env_type === 'mrt_transit' &&
      Array.isArray(stationCoords) &&
      stationCoords.length > (seg.coordinates?.length || 0)
        ? stationCoords
        : seg.coordinates;
    const latLngs = toLeafletLatLngs(rawCoords);
    const segColor = this._getSegmentColor(seg, this.colorLens);

    if (latLngs.length >= 2) {
      // Luminous Google Maps segment aura
      L.polyline(latLngs, {
        pane: 'breezeHighlightPane',
        color: segColor,
        weight: 17,
        opacity: 0.34,
        lineCap: 'round',
        lineJoin: 'round',
        interactive: false,
      }).addTo(this.highlightGroup);

      // Crisp white selection casing
      L.polyline(latLngs, {
        pane: 'breezeHighlightPane',
        color: '#FFFFFF',
        weight: 9.5,
        opacity: 0.98,
        lineCap: 'round',
        lineJoin: 'round',
        interactive: false,
      }).addTo(this.highlightGroup);

      // Saturated segment core
      L.polyline(latLngs, {
        pane: 'breezeHighlightPane',
        color: segColor,
        weight: 6,
        opacity: 1.0,
        lineCap: 'round',
        lineJoin: 'round',
        interactive: false,
      }).addTo(this.highlightGroup);
    }

    const midLat = Number(seg.mid_lat);
    const midLng = Number(seg.mid_lng);
    if (Number.isFinite(midLat) && Number.isFinite(midLng)) {
      const pulseIcon = L.divIcon({
        className: 'breeze-seg-pulse-icon',
        iconSize: [34, 34],
        iconAnchor: [17, 17],
        html: `
          <div class="breeze-seg-pulse-wrap" style="--seg-pulse-color: ${segColor};">
            <span class="breeze-seg-pulse-ring"></span>
            <span class="breeze-seg-pulse-dot"></span>
          </div>
        `,
      });

      L.marker([midLat, midLng], {
        pane: 'breezeHighlightPane',
        icon: pulseIcon,
        interactive: false,
        keyboard: false,
      }).addTo(this.highlightGroup);
    }
  }

  /**
   * Toggles interactive coordinate pick mode (`'origin' | 'destination' | null`).
   * @param {'origin' | 'destination' | null} modeOrNull
   */
  setPickMode(modeOrNull) {
    this.pickMode =
      modeOrNull === 'origin' || modeOrNull === 'destination' ? modeOrNull : null;

    const isActive = Boolean(this.pickMode);
    this.container.style.cursor = isActive ? 'crosshair' : '';
    this.container.classList.toggle('breeze-pick-mode', isActive);
  }

  /**
   * Smoothly flies the map camera to `[lat, lng]` at the target zoom level.
   * @param {number} lat
   * @param {number} lng
   * @param {number} [zoom=16]
   */
  flyToLocation(lat, lng, zoom = 16) {
    const nLat = Number(lat);
    const nLng = Number(lng);
    if (!Number.isFinite(nLat) || !Number.isFinite(nLng)) return;
    this.map.flyTo([nLat, nLng], zoom, {
      animate: true,
      duration: 0.85,
      easeLinearity: 0.25,
    });
  }

  // ---------------------------------------------------------------------------
  // Private Rendering Helpers
  // ---------------------------------------------------------------------------

  _getSelectedRoute() {
    const routes = this.routePayload?.routes;
    if (!Array.isArray(routes) || routes.length === 0) return null;
    return routes.find((r) => r.id === this.selectedRouteId) || routes[0];
  }

  _colorForTemperature(tempC) {
    const t = Number(tempC);
    if (t <= 25) return '#1A73E8';   // Cool Air-Con Google Blue
    if (t <= 29) return '#1E8E3E';   // Pleasant Google Green
    if (t <= 31.5) return '#F9AB00'; // Warm Google Amber
    return '#EA4335';                // Hot Google Red
  }

  _getSegmentColor(seg, lens = this.colorLens) {
    if (!seg) return '#1A73E8';

    switch (lens) {
      case 'temp':
        return this._colorForTemperature(seg.feels_like_c);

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
      default: {
        if (seg.env_type === 'mrt_transit') {
          const activeRoute = this._getSelectedRoute();
          return (
            seg.color ||
            activeRoute?.transit_leg?.line_color ||
            GOOGLEY_ENV_COLORS.mrt_transit
          );
        }
        return GOOGLEY_ENV_COLORS[seg.env_type] || seg.color || '#1A73E8';
      }
    }
  }

  _buildSegmentTooltipHtml(seg, accentColor) {
    const icon = seg.env_icon || '🚶';
    const envLabel = seg.env_label || seg.env_short || 'Walkway';
    const feels = Number(seg.feels_like_c ?? 0).toFixed(1);
    const shade = Math.round(Number(seg.shade_pct ?? 0));
    const views = Math.round(Number(seg.views_score ?? 0));
    const lengthM = Math.round(Number(seg.length_m ?? 0));

    return `
      <div class="breeze-gm-tt-header">
        <span class="breeze-gm-badge" style="color:${accentColor}; background:${accentColor}16;">
          ${escapeHtml(icon)} ${escapeHtml(envLabel)}
        </span>
        <span style="font-size:11px; font-weight:500; color:#5F6368;">${lengthM} m</span>
      </div>
      <div class="breeze-gm-title">${escapeHtml(seg.title || seg.street || 'Pedestrian Segment')}</div>
      <div class="breeze-gm-note">${escapeHtml(seg.note || '')}</div>
      <div class="breeze-gm-metrics">
        <span class="breeze-gm-metric">🌡️ Feels ${feels}°C</span>
        <span class="breeze-gm-metric">☂️ ${shade}% Shade</span>
        <span class="breeze-gm-metric">✨ ${views} Views</span>
      </div>
    `;
  }

  _drawBaselineLayer() {
    this.baselineGroup.clearLayers();
    if (!this.showBaseline || !this.routePayload?.baseline_direct) {
      return;
    }

    const base = this.routePayload.baseline_direct;
    const latLngs = toLeafletLatLngs(base.coordinates);
    if (latLngs.length < 2) return;

    const isNight = this.basemapStyle === 'Night';

    // Subtle backing halo so dashed baseline stays crisp over daylight road labels
    L.polyline(latLngs, {
      pane: 'breezeBaselinePane',
      color: isNight ? '#0F172A' : '#FFFFFF',
      weight: 5.5,
      opacity: isNight ? 0.5 : 0.78,
      lineCap: 'round',
      lineJoin: 'round',
      interactive: false,
    }).addTo(this.baselineGroup);

    const line = L.polyline(latLngs, {
      pane: 'breezeBaselinePane',
      color: isNight ? '#9AA0A6' : '#5F6368',
      weight: 3,
      opacity: 0.78,
      dashArray: '5 7',
      lineCap: 'round',
      lineJoin: 'round',
      interactive: true,
    });

    const distKm = Number(base.distance_km ?? 0).toFixed(2);
    const durMin = Math.round(Number(base.duration_min ?? 0));
    const exposedC = Number(base.exposed_feels_like_c ?? 0).toFixed(1);

    line.bindTooltip(
      `
        <div class="breeze-gm-tt-header">
          <span class="breeze-gm-badge" style="color:#5F6368; background:#F1F3F4;">☀️ Baseline Path</span>
        </div>
        <div class="breeze-gm-title">Shortest Sun-Exposed Baseline</div>
        <div class="breeze-gm-note">
          ${distKm} km &middot; ${durMin} min &middot; Exposed feels like <strong style="color:#D93025;">${exposedC}°C</strong>
        </div>
      `,
      {
        className: 'breeze-gm-tooltip',
        sticky: true,
        direction: 'top',
        offset: [0, -8],
      }
    );

    line.on('click', (evt) => {
      if (this.pickMode) {
        L.DomEvent.stopPropagation(evt);
        this._emitMapPick(evt.latlng.lat, evt.latlng.lng);
      }
    });

    line.addTo(this.baselineGroup);
  }

  _drawRouteLayers() {
    this.inactiveRoutesGroup.clearLayers();
    this.activeRouteGroup.clearLayers();
    this._activeSegmentItems = [];

    const routes = Array.isArray(this.routePayload?.routes) ? this.routePayload.routes : [];
    if (routes.length === 0) return;

    const activeRoute = this._getSelectedRoute();
    const isNight = this.basemapStyle === 'Night';

    // 1. Google Maps Inactive Alternate Routes (#8AB4F8 fill with #4285F4 casing, opacity 0.75)
    for (const route of routes) {
      if (activeRoute && route.id === activeRoute.id) continue;

      const latLngs = toLeafletLatLngs(route.coordinates);
      if (latLngs.length < 2) continue;

      const casingLine = L.polyline(latLngs, {
        pane: 'breezeInactiveRoutesPane',
        color: '#4285F4',
        weight: 8,
        opacity: 0.75,
        lineCap: 'round',
        lineJoin: 'round',
        interactive: false,
      }).addTo(this.inactiveRoutesGroup);

      const fillLine = L.polyline(latLngs, {
        pane: 'breezeInactiveRoutesPane',
        color: '#8AB4F8',
        weight: 5,
        opacity: 0.82,
        lineCap: 'round',
        lineJoin: 'round',
        interactive: true,
      }).addTo(this.inactiveRoutesGroup);

      // Generous invisible hit corridor for effortless route switching
      const hitLine = L.polyline(latLngs, {
        pane: 'breezeInactiveRoutesPane',
        color: '#4285F4',
        weight: 16,
        opacity: 0.001,
        interactive: true,
      }).addTo(this.inactiveRoutesGroup);

      const stats = route.stats || {};
      const tooltipHtml = `
        <div class="breeze-gm-tt-header">
          <span class="breeze-gm-badge" style="color:#1A73E8; background:#E8F0FE;">
            ${escapeHtml(route.badge || 'Alternate Route')}
          </span>
          <span style="font-size:11px; color:#1A73E8; font-weight:500;">Click to select</span>
        </div>
        <div class="breeze-gm-title">${escapeHtml(route.title)}</div>
        <div class="breeze-gm-metrics">
          <span class="breeze-gm-metric">${Math.round(Number(route.duration_min ?? 0))} min (${Number(route.distance_km ?? 0).toFixed(2)} km)</span>
          <span class="breeze-gm-metric">🌡️ ${Number(stats.avg_feels_like_c ?? 0).toFixed(1)}°C</span>
          <span class="breeze-gm-metric">☂️ ${Math.round(Number(stats.shade_pct ?? 0))}% Shade</span>
        </div>
      `;

      hitLine.bindTooltip(tooltipHtml, {
        className: 'breeze-gm-tooltip',
        sticky: true,
        direction: 'top',
        offset: [0, -8],
      });

      hitLine.on('mouseover', () => {
        if (this.pickMode) return;
        casingLine.setStyle({ color: '#1967D2', weight: 9, opacity: 0.92 });
        fillLine.setStyle({ color: '#669DF6', weight: 5.5, opacity: 0.96 });
      });

      hitLine.on('mouseout', () => {
        casingLine.setStyle({ color: '#4285F4', weight: 8, opacity: 0.75 });
        fillLine.setStyle({ color: '#8AB4F8', weight: 5, opacity: 0.82 });
      });

      hitLine.on('click', (evt) => {
        L.DomEvent.stopPropagation(evt);
        if (this.pickMode) {
          this._emitMapPick(evt.latlng.lat, evt.latlng.lng);
          return;
        }
        if (typeof this.callbacks.onSelectRoute === 'function') {
          this.callbacks.onSelectRoute(route.id);
        } else {
          this.selectRoute(route.id);
        }
      });
    }

    // 2. Active Route — Google Maps Double-Cased Ribbon (#FFFFFF outer + #174EA6 border + 6px sensory segments)
    if (!activeRoute) return;

    const fullLatLngs = toLeafletLatLngs(activeRoute.coordinates);
    if (fullLatLngs.length >= 2) {
      // Clean outer white halo so the deep blue casing separates crisply from map streets
      L.polyline(fullLatLngs, {
        pane: 'breezeActiveRoutePane',
        color: isNight ? '#0B1220' : '#FFFFFF',
        weight: 12,
        opacity: isNight ? 0.65 : 0.92,
        lineCap: 'round',
        lineJoin: 'round',
        interactive: false,
      }).addTo(this.activeRouteGroup);

      // Authentic Google Maps deep royal-blue navigation casing (#174EA6, weight 9.5)
      L.polyline(fullLatLngs, {
        pane: 'breezeActiveRoutePane',
        color: '#174EA6',
        weight: 9.5,
        opacity: 0.96,
        lineCap: 'round',
        lineJoin: 'round',
        interactive: false,
      }).addTo(this.activeRouteGroup);
    }

    const segments = Array.isArray(activeRoute.segments) ? activeRoute.segments : [];
    const stationCoords = activeRoute.transit_leg?.station_coords;
    for (const seg of segments) {
      const isMrtSeg = seg.env_type === 'mrt_transit';
      const rawSegCoords =
        isMrtSeg &&
        Array.isArray(stationCoords) &&
        stationCoords.length > (seg.coordinates?.length || 0)
          ? stationCoords
          : seg.coordinates;
      const segLatLngs = toLeafletLatLngs(rawSegCoords);
      if (segLatLngs.length < 2) continue;

      const segColor = this._getSegmentColor(seg, this.colorLens);

      if (isMrtSeg) {
        // Distinctive Google Maps Transit Rail Line: crisp white outer casing + rail color + sleeper ties
        L.polyline(segLatLngs, {
          pane: 'breezeActiveRoutePane',
          color: '#FFFFFF',
          weight: 12.5,
          opacity: 0.98,
          lineCap: 'round',
          lineJoin: 'round',
          interactive: false,
        }).addTo(this.activeRouteGroup);
      }

      const baseWeight = isMrtSeg ? 8 : 6;
      const hoverWeight = isMrtSeg ? 9.5 : 7.5;

      const visibleLine = L.polyline(segLatLngs, {
        pane: 'breezeActiveRoutePane',
        color: segColor,
        weight: baseWeight,
        opacity: 1.0,
        lineCap: 'round',
        lineJoin: 'round',
        interactive: true,
      }).addTo(this.activeRouteGroup);

      if (isMrtSeg) {
        // Inner white dashed rail track sleepers (non-interactive so hover stays smooth)
        L.polyline(segLatLngs, {
          pane: 'breezeActiveRoutePane',
          color: '#FFFFFF',
          weight: 2.8,
          opacity: 0.9,
          dashArray: '6 8',
          lineCap: 'butt',
          lineJoin: 'round',
          interactive: false,
        }).addTo(this.activeRouteGroup);
      }

      visibleLine.bindTooltip(this._buildSegmentTooltipHtml(seg, segColor), {
        className: 'breeze-gm-tooltip',
        sticky: true,
        direction: 'top',
        offset: [0, -10],
      });

      visibleLine.on('mouseover', () => {
        if (this.pickMode) return;
        visibleLine.setStyle({ weight: hoverWeight, opacity: 1.0 });
        if (typeof this.callbacks.onHoverSegment === 'function') {
          this.callbacks.onHoverSegment(seg);
        }
      });

      visibleLine.on('mouseout', () => {
        visibleLine.setStyle({ weight: baseWeight, opacity: 1.0 });
        if (typeof this.callbacks.onHoverSegment === 'function') {
          this.callbacks.onHoverSegment(null);
        }
      });

      visibleLine.on('click', (evt) => {
        if (this.pickMode) {
          L.DomEvent.stopPropagation(evt);
          this._emitMapPick(evt.latlng.lat, evt.latlng.lng);
        }
      });

      this._activeSegmentItems.push({
        segment: seg,
        visibleLine,
      });
    }
  }

  _drawTransitStationsLayer() {
    this.transitStationsGroup.clearLayers();
    const activeRoute = this._getSelectedRoute();
    const tl = activeRoute?.transit_leg;
    if (!tl) return;

    const lineColor = tl.line_color || '#005EC4';
    const lineLabel = tl.line_name || tl.line || 'MRT Line';
    const stopsCount = Math.max(1, Math.round(Number(tl.stops_count ?? 1)));
    const rideMin = Math.max(1, Math.round(Number(tl.ride_min ?? 3)));
    const crowd = tl.crowd_level || 'Low';

    const stationDefs = [
      {
        role: 'Board MRT',
        lat: Number(tl.board_lat),
        lng: Number(tl.board_lng),
        code: tl.board_code || tl.line || 'MRT',
        name: tl.board_station || 'MRT Station',
        showCrowd: false,
      },
      {
        role: 'Alight MRT',
        lat: Number(tl.alight_lat),
        lng: Number(tl.alight_lng),
        code: tl.alight_code || tl.line || 'MRT',
        name: tl.alight_station || 'MRT Station',
        showCrowd: true,
      },
    ];

    for (const st of stationDefs) {
      if (!Number.isFinite(st.lat) || !Number.isFinite(st.lng)) continue;

      const crowdLower = String(crowd).toLowerCase();
      const crowdStyle = crowdLower.includes('high')
        ? 'background:#FCE8E6;color:#D93025;'
        : crowdLower.includes('mod')
        ? 'background:#FEF7E0;color:#E37400;'
        : 'background:#E6F4EA;color:#137333;';

      const crowdSpan = st.showCrowd
        ? `<span class="breeze-gm-mrt-crowd" style="${crowdStyle}">${escapeHtml(crowd)} Crowd</span>`
        : '';

      const icon = L.divIcon({
        className: 'breeze-gm-pill-icon',
        iconSize: [0, 0],
        html: `
          <div class="breeze-gm-mrt-pill" style="--mrt-line-color:${escapeHtml(lineColor)};">
            <span class="breeze-gm-mrt-code">🚇 ${escapeHtml(st.code)}</span>
            <span>${escapeHtml(st.name)}</span>
            ${crowdSpan}
          </div>
        `,
      });

      const marker = L.marker([st.lat, st.lng], {
        pane: 'breezeTransitStationsPane',
        icon,
        zIndexOffset: 160,
      });

      marker.bindTooltip(
        `
          <div class="breeze-gm-tt-header">
            <span class="breeze-gm-badge" style="color:#FFFFFF; background:${escapeHtml(lineColor)};">
              🚇 ${escapeHtml(st.role)} &middot; ${escapeHtml(st.code)}
            </span>
            <span style="font-size:11px; font-weight:600; color:#137333;">${escapeHtml(crowd)} Crowd</span>
          </div>
          <div class="breeze-gm-title">${escapeHtml(st.name)} MRT</div>
          <div class="breeze-gm-note">${escapeHtml(lineLabel)} &middot; ${stopsCount} ${
            stopsCount === 1 ? 'stop' : 'stops'
          } (${rideMin} min in 22.0°C Underground Rail)</div>
        `,
        {
          className: 'breeze-gm-tooltip',
          direction: 'top',
          offset: [0, -16],
        }
      );

      marker.on('click', (evt) => {
        if (this.pickMode) {
          L.DomEvent.stopPropagation(evt);
          this._emitMapPick(evt.latlng.lat, evt.latlng.lng);
        }
      });

      marker.addTo(this.transitStationsGroup);
    }
  }

  _drawPitstopsLayer() {
    this.pitstopsGroup.clearLayers();
    const activeRoute = this._getSelectedRoute();
    const pitstops = Array.isArray(activeRoute?.pitstops) ? activeRoute.pitstops : [];

    for (const stop of pitstops) {
      const lat = Number(stop?.lat);
      const lng = Number(stop?.lng);
      if (!Number.isFinite(lat) || !Number.isFinite(lng)) continue;

      const meta = PITSTOP_META[stop.type] || {
        icon: '☕',
        label: 'Curated Pitstop',
        color: '#1A73E8',
        tint: '#E8F0FE',
      };

      const shortName = String(stop.name || 'Pitstop').split('/')[0].split('(')[0].trim();

      const divIcon = L.divIcon({
        className: 'breeze-gm-pill-icon',
        iconSize: [0, 0],
        html: `
          <div class="breeze-gm-pill">
            <span class="breeze-gm-pill-emoji-badge" style="background:${meta.tint};">${meta.icon}</span>
            <span class="breeze-gm-pill-label">${escapeHtml(shortName)}</span>
          </div>
        `,
      });

      const marker = L.marker([lat, lng], {
        pane: 'breezePitstopsPane',
        icon: divIcon,
      });

      const detourMin = Math.max(1, Math.round(Number(stop.detour_min ?? 1)));
      const detourM = Math.round(Number(stop.detour_m ?? 0));

      marker.bindPopup(
        `
          <div class="breeze-gm-tt-header" style="margin-bottom:6px;">
            <span class="breeze-gm-badge" style="color:${meta.color}; background:${meta.tint};">
              ${meta.icon} ${escapeHtml(meta.label)}
            </span>
            <span style="font-size:11px; font-weight:500; color:#5F6368;">+${detourMin} min (${detourM} m)</span>
          </div>
          <div class="breeze-gm-title" style="font-size:14px; margin-bottom:4px;">
            ${escapeHtml(stop.name)}
          </div>
          <div class="breeze-gm-note">${escapeHtml(stop.tag || '')}</div>
        `,
        {
          className: 'breeze-gm-popup',
          offset: [0, -10],
          closeButton: true,
        }
      );

      marker.on('click', (evt) => {
        if (this.pickMode) {
          L.DomEvent.stopPropagation(evt);
          marker.closePopup();
          this._emitMapPick(evt.latlng.lat, evt.latlng.lng);
        }
      });

      marker.addTo(this.pitstopsGroup);
    }
  }

  _drawEndpointsLayer() {
    this.endpointsGroup.clearLayers();
    if (!this.routePayload) return;

    // 1. Origin (A): Crisp Google Maps Origin Circle (white fill + 4px solid #1A73E8 ring)
    const orig = this.routePayload.origin;
    if (orig && Number.isFinite(Number(orig.lat)) && Number.isFinite(Number(orig.lng))) {
      const oLat = Number(orig.lat);
      const oLng = Number(orig.lng);

      const originIcon = L.divIcon({
        className: 'breeze-gm-origin-icon',
        iconSize: [32, 32],
        iconAnchor: [16, 16],
        popupAnchor: [0, -14],
        html: `
          <div class="breeze-gm-origin-wrap" aria-label="Origin">
            <span class="breeze-gm-origin-halo"></span>
            <span class="breeze-gm-origin-ring"></span>
          </div>
        `,
      });

      const originMarker = L.marker([oLat, oLng], {
        pane: 'breezeEndpointsPane',
        icon: originIcon,
        zIndexOffset: 190,
      });

      const origName = orig.name || `${oLat.toFixed(4)}, ${oLng.toFixed(4)}`;
      originMarker.bindTooltip(
        `
          <div class="breeze-gm-tt-header">
            <span class="breeze-gm-badge" style="color:#1A73E8; background:#E8F0FE;">Start &middot; Origin</span>
          </div>
          <div class="breeze-gm-title">${escapeHtml(origName)}</div>
        `,
        {
          className: 'breeze-gm-tooltip',
          direction: 'top',
          offset: [0, -14],
        }
      );

      originMarker.on('click', (evt) => {
        if (this.pickMode) {
          L.DomEvent.stopPropagation(evt);
          this._emitMapPick(evt.latlng.lat, evt.latlng.lng);
        }
      });

      originMarker.addTo(this.endpointsGroup);
    }

    // 2. Destination (B): Iconic Google Red Teardrop SVG Pin (#EA4335 with #B31412 center dot)
    const dest = this.routePayload.destination;
    if (dest && Number.isFinite(Number(dest.lat)) && Number.isFinite(Number(dest.lng))) {
      const dLat = Number(dest.lat);
      const dLng = Number(dest.lng);

      const destIcon = L.divIcon({
        className: 'breeze-gm-dest-icon',
        iconSize: [30, 42],
        iconAnchor: [15, 40],
        popupAnchor: [0, -38],
        html: `
          <svg class="breeze-gm-dest-pin" viewBox="0 0 30 42" width="30" height="42" xmlns="http://www.w3.org/2000/svg" aria-label="Destination">
            <ellipse cx="15" cy="40" rx="5.5" ry="1.8" fill="rgba(32, 33, 36, 0.26)" />
            <path
              d="M15 1.5C7.82 1.5 2 7.32 2 14.5C2 24.15 13.42 37.82 14.38 38.95C14.71 39.34 15.29 39.34 15.62 38.95C16.58 37.82 28 24.15 28 14.5C28 7.32 22.18 1.5 15 1.5Z"
              fill="#EA4335"
              stroke="#C5221F"
              stroke-width="1"
            />
            <circle cx="15" cy="14.5" r="5.2" fill="#B31412" />
          </svg>
        `,
      });

      const destMarker = L.marker([dLat, dLng], {
        pane: 'breezeEndpointsPane',
        icon: destIcon,
        zIndexOffset: 220,
      });

      const destName = dest.name || `${dLat.toFixed(4)}, ${dLng.toFixed(4)}`;
      destMarker.bindTooltip(
        `
          <div class="breeze-gm-tt-header">
            <span class="breeze-gm-badge" style="color:#D93025; background:#FCE8E6;">Destination</span>
          </div>
          <div class="breeze-gm-title">${escapeHtml(destName)}</div>
        `,
        {
          className: 'breeze-gm-tooltip',
          direction: 'top',
          offset: [0, -38],
        }
      );

      destMarker.on('click', (evt) => {
        if (this.pickMode) {
          L.DomEvent.stopPropagation(evt);
          this._emitMapPick(evt.latlng.lat, evt.latlng.lng);
        }
      });

      destMarker.addTo(this.endpointsGroup);
    }
  }

  _fitRoutesBounds() {
    if (!this.routePayload) return;

    const allPoints = [];

    const orig = this.routePayload.origin;
    if (orig && Number.isFinite(Number(orig.lat)) && Number.isFinite(Number(orig.lng))) {
      allPoints.push([Number(orig.lat), Number(orig.lng)]);
    }

    const dest = this.routePayload.destination;
    if (dest && Number.isFinite(Number(dest.lat)) && Number.isFinite(Number(dest.lng))) {
      allPoints.push([Number(dest.lat), Number(dest.lng)]);
    }

    const routes = Array.isArray(this.routePayload.routes) ? this.routePayload.routes : [];
    for (const r of routes) {
      const pts = toLeafletLatLngs(r.coordinates);
      for (let i = 0; i < pts.length; i += 1) {
        allPoints.push(pts[i]);
      }
    }

    if (this.showBaseline && this.routePayload.baseline_direct?.coordinates) {
      const basePts = toLeafletLatLngs(this.routePayload.baseline_direct.coordinates);
      for (let i = 0; i < basePts.length; i += 1) {
        allPoints.push(basePts[i]);
      }
    }

    if (allPoints.length === 0) return;

    const bounds = L.latLngBounds(allPoints);
    if (!bounds.isValid()) return;

    // Respect desktop sidebar & bottom sensory timeline padding, scaling safely on narrow screens
    const mapSize = this.map.getSize();
    const isDesktop = !mapSize || mapSize.x >= 760;

    const paddingTopLeft = isDesktop ? [420, 80] : [28, 72];
    const paddingBottomRight = isDesktop ? [60, 210] : [28, 160];

    this.map.fitBounds(bounds, {
      paddingTopLeft,
      paddingBottomRight,
      maxZoom: 16,
      animate: true,
      duration: 0.65,
    });
  }
}
