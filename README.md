# BreezeSG — Sensory & Experience-First Navigation for Singapore

**BreezeSG** reimagines A→B walking navigation in Singapore around **how your journey feels** rather than just shortest distance:
- **Thermal Comfort & Air-Con Corridors:** Routes dynamically bend through 23°C subterranean malls (*CityLink, Raffles Place, Marina Bay Link, Orchard Underpass, Funan, Bugis—DUO*), LTA sheltered linkways, and shophouse five-foot ways.
- **Live Singapore Government MCPs & Telemetry:**
  - **`singaporeapi.com/mcp` (JSON-RPC 2.0 MCP):** Zero-key remote MCP discovery and specification queries across official Singapore government feeds.
  - **Live NEA / `data.gov.sg` v2 Feeds:** Minute-by-minute island-wide Air Temperature, Relative Humidity, Rainfall, Wind Speed, UV Index, and 2-Hour Planning Area Forecasts.
  - **Official SLA OneMap Basemap & Optional OneMap MCP:** Renders official Singapore Land Authority (`onemap.gov.sg`) `Night`, `Default`, and `Grey` tiles out of the box, with optional one-click upgrade to SLA OneMap Search & SLA OneMap MCP (`public-onemap-gateway`) in **API & MCP Keys**.
- **Hybrid Experience Composer:** Combine natural-language requests (*"Keep me in air-con and shade, grab kopi along the way, end with a bay view"*) with 5 tactile sliders (**Coolness**, **Shade**, **Views**, **Shops & Kopi**, **Quietness**).
- **Interactive Sensory Timeline Bar:** Step-by-step micro-segment visualization from Point A → Point B showing exact Feels-Like °C, Shade %, Environment Badges, and inline Smart Pitstops synchronized live with the map.

---

## Quick Start

Requires **Python 3.10+** (zero third-party pip packages needed):

```bash
cd /home/lin/.gemini/antigravity/scratch/breeze-sg
python3 server.py
```

Then open **http://127.0.0.1:8765** in Chrome.
