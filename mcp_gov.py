"""
Singapore Government MCP Client & Live NEA / SLA OneMap Telemetry Bridge.
Speaks JSON-RPC 2.0 Model Context Protocol (MCP) to:
  1. SingaporeAPI Remote MCP (`https://singaporeapi.com/mcp`) — zero-key discovery & specs
  2. Official SLA OneMap MCP (`https://public-onemap-gateway-hoaiixjtvz.gateway.bedrock-agentcore.ap-southeast-1.amazonaws.com/mcp`) — when OneMap token provided
  3. Live NEA / GovTech Data.gov.sg v2 Real-Time Environmental Feeds
"""

import json
import math
import threading
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

SINGAPORE_API_MCP_URL = "https://singaporeapi.com/mcp"
ONEMAP_MCP_URL = "https://public-onemap-gateway-hoaiixjtvz.gateway.bedrock-agentcore.ap-southeast-1.amazonaws.com/mcp"
DATAGOV_BASE = "https://api-open.data.gov.sg/v2/real-time/api"
LTA_TAXI_AVAILABILITY_URL = "https://api.data.gov.sg/v1/transport/taxi-availability"
LTA_DATAMALL_BASE_URL = "https://datamall2.mytransport.sg/ltaodataservice"


def haversine_m(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(min(1.0, math.sqrt(a)))


def compute_feels_like_c(temp_c: float, rh_pct: float, wind_ms: float, uv_index: float, shade_ratio: float) -> float:
    """
    Calibrated Singapore Tropical Apparent Temperature ("Feels-Like" °C):
    Adapts Steadman / BOM apparent temperature to Singapore's equatorial boundary layer,
    accounting for vapour pressure humidity load, convective breeze cooling, and direct/diffuse UV solar load.
    Reference calibration at 30.8°C & 72% RH:
      - Full sun (shade_ratio=0.10, uv=7, wind=2.0 m/s)  -> ~35.2°C
      - Shaded linkway (shade_ratio=0.85, uv=7, wind=2.0) -> ~30.8°C
      - Breezy canopy/waterfront (shade>=0.85, wind~3.8)  -> ~28.8°C
    """
    rh = max(25.0, min(100.0, float(rh_pct)))
    shade = max(0.0, min(1.0, float(shade_ratio)))
    wind_eff = max(0.0, min(5.5, float(wind_ms)))
    uv_eff = max(0.0, float(uv_index))

    e = (rh / 100.0) * 6.105 * math.exp((17.27 * temp_c) / (237.7 + temp_c))
    humidity_term = 0.24 * (e - 25.5)

    solar_exposure = 1.0 - shade
    diffuse_sky = 1.68 * min(1.0, uv_eff / 2.5) if uv_eff > 0.0 else 0.0
    solar_term = solar_exposure * (diffuse_sky + 0.60 * uv_eff)

    at = temp_c + humidity_term - 1.05 * wind_eff - 0.30 + solar_term
    return round(at, 1)


def estimate_wbgt_c(temp_c: float, rh_pct: float, shade_ratio: float, uv_index: float) -> float:
    """Estimates Wet Bulb Globe Temperature (WBGT) used by NEA/SAF heat-stress advisories."""
    rh = max(30.0, min(100.0, rh_pct))
    # Stull (2011) wet-bulb approximation
    tw = (
        temp_c * math.atan(0.151977 * math.sqrt(rh + 8.313659))
        + math.atan(temp_c + rh)
        - math.atan(rh - 1.676331)
        + 0.00391838 * (rh ** 1.5) * math.atan(0.023101 * rh)
        - 4.686035
    )
    solar_globe_boost = (1.0 - shade_ratio) * (2.2 + 0.35 * max(0.0, uv_index))
    tg = temp_c + solar_globe_boost
    wbgt = 0.7 * tw + 0.2 * tg + 0.1 * temp_c
    return round(wbgt, 1)


class SingaporeGovMCPHub:
    def __init__(self):
        self._weather_cache = None
        self._weather_ts = 0.0
        self._mcp_catalog_cache = None
        self._mcp_catalog_ts = 0.0
        self._trace_lock = threading.Lock()
        self.mcp_trace_log = []

    def _record_trace(self, server: str, method: str, tool: str, latency_ms: int, ok: bool, summary: str):
        entry = {
            "ts": time.strftime("%H:%M:%S"),
            "server": server,
            "method": method,
            "tool": tool,
            "latency_ms": latency_ms,
            "ok": ok,
            "summary": summary,
        }
        with self._trace_lock:
            self.mcp_trace_log.insert(0, entry)
            self.mcp_trace_log = self.mcp_trace_log[:30]
        return entry

    def call_jsonrpc_mcp(self, url: str, server_label: str, method: str, params: dict, auth_token: str = None, timeout: float = 4.0):
        t0 = time.time()
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
            "User-Agent": "BreezeSG-MCPClient/1.0",
        }
        if auth_token:
            headers["Authorization"] = auth_token if auth_token.startswith("Bearer ") else f"Bearer {auth_token}"
        payload = json.dumps({
            "jsonrpc": "2.0",
            "id": int(t0 * 1000) % 100000,
            "method": method,
            "params": params,
        }).encode("utf-8")

        tool_name = params.get("name", method)
        try:
            req = urllib.request.Request(url, data=payload, headers=headers, method="POST")
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
                # Handle Streamable HTTP SSE or plain JSON
                if raw.lstrip().startswith("event:") or "data: {" in raw:
                    for line in raw.splitlines():
                        if line.startswith("data: "):
                            raw = line[6:]
                            break
                data = json.loads(raw)
                ms = int((time.time() - t0) * 1000)
                self._record_trace(server_label, method, tool_name, ms, True, "JSON-RPC 200 OK")
                return data
        except Exception as exc:
            ms = int((time.time() - t0) * 1000)
            self._record_trace(server_label, method, tool_name, ms, False, str(exc)[:90])
            return {"error": str(exc)}

    def bootstrap_singapore_mcp(self):
        """Initializes & queries SingaporeAPI MCP server for official free SG Gov feeds."""
        now = time.time()
        if self._mcp_catalog_cache and (now - self._mcp_catalog_ts) < 600:
            return self._mcp_catalog_cache

        with ThreadPoolExecutor(max_workers=2) as pool:
            f_init = pool.submit(
                self.call_jsonrpc_mcp,
                SINGAPORE_API_MCP_URL,
                "singaporeapi.com/mcp",
                "initialize",
                {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {},
                    "clientInfo": {"name": "breeze-sg", "version": "1.0.0"},
                },
                None,
                4.0,
            )
            f_apis = pool.submit(
                self.call_jsonrpc_mcp,
                SINGAPORE_API_MCP_URL,
                "singaporeapi.com/mcp",
                "tools/call",
                {"name": "search_apis", "arguments": {"query": "", "official": True, "pricing": "free"}},
                None,
                4.0,
            )
            init_res = f_init.result()
            apis_res = f_apis.result()

        parsed_apis = []
        try:
            text_blob = apis_res["result"]["content"][0]["text"]
            parsed_apis = json.loads(text_blob).get("apis", [])
        except Exception:
            parsed_apis = []

        self._mcp_catalog_cache = {
            "connected": "result" in init_res,
            "server_info": init_res.get("result", {}).get("serverInfo", {"name": "singaporeapi", "version": "1.0.0"}),
            "protocol_version": init_res.get("result", {}).get("protocolVersion", "2024-11-05"),
            "official_free_apis_count": len(parsed_apis),
            "official_apis": parsed_apis[:18],
        }
        self._mcp_catalog_ts = now
        return self._mcp_catalog_cache

    def _fetch_datagov(self, endpoint: str):
        t0 = time.time()
        url = f"{DATAGOV_BASE}/{endpoint}"
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "BreezeSG-GovBridge/1.0"})
            with urllib.request.urlopen(req, timeout=4.0) as r:
                data = json.loads(r.read().decode("utf-8"))
                ms = int((time.time() - t0) * 1000)
                self._record_trace("data.gov.sg/nea", "MCP-Bridge/GET", endpoint, ms, True, "Live NEA station feed")
                return data
        except Exception as exc:
            ms = int((time.time() - t0) * 1000)
            self._record_trace("data.gov.sg/nea", "MCP-Bridge/GET", endpoint, ms, False, str(exc)[:80])
            return None

    def get_live_weather_matrix(self, force: bool = False) -> dict:
        """Fetches live Singapore NEA Air Temp, Humidity, Rainfall, Wind, UV & 2-Hr Area Forecast."""
        now = time.time()
        if not force and self._weather_cache and (now - self._weather_ts) < 180:
            return self._weather_cache

        endpoints = ["air-temperature", "relative-humidity", "rainfall", "wind-speed", "uv", "two-hr-forecast"]
        with ThreadPoolExecutor(max_workers=6) as pool:
            results = dict(zip(endpoints, pool.map(self._fetch_datagov, endpoints)))

        def parse_station_readings(payload):
            if not payload or payload.get("code") != 0:
                return [], None
            d = payload.get("data", {})
            stations = {
                s["id"]: {
                    "id": s["id"],
                    "name": s.get("name", s["id"]),
                    "lat": s.get("location", {}).get("latitude"),
                    "lng": s.get("location", {}).get("longitude"),
                }
                for s in d.get("stations", [])
                if s.get("location", {}).get("latitude") is not None
            }
            readings_list = d.get("readings", [])
            if not readings_list:
                return [], None
            latest = readings_list[0]
            ts = latest.get("timestamp")
            out = []
            for item in latest.get("data", []):
                sid = item.get("stationId")
                val = item.get("value")
                if sid in stations and val is not None:
                    out.append({**stations[sid], "value": float(val)})
            return out, ts

        temps, temp_ts = parse_station_readings(results["air-temperature"])
        humidities, _ = parse_station_readings(results["relative-humidity"])
        rainfalls, _ = parse_station_readings(results["rainfall"])
        winds, _ = parse_station_readings(results["wind-speed"])

        # UV Index
        uv_val = 6.0
        uv_ts = None
        uv_payload = results.get("uv")
        if uv_payload and uv_payload.get("code") == 0:
            recs = uv_payload.get("data", {}).get("records", [])
            if recs and recs[0].get("index"):
                uv_val = float(recs[0]["index"][0].get("value", 6))
                uv_ts = recs[0]["index"][0].get("hour")

        # 2-hr Area Forecast
        areas = []
        fc_payload = results.get("two-hr-forecast")
        fc_valid_text = ""
        if fc_payload and fc_payload.get("code") == 0:
            fd = fc_payload.get("data", {})
            meta = {
                a["name"]: a.get("label_location", {})
                for a in fd.get("area_metadata", [])
            }
            items = fd.get("items", [])
            if items:
                fc_valid_text = items[0].get("valid_period", {}).get("text", "")
                for f in items[0].get("forecasts", []):
                    nm = f.get("area")
                    if nm in meta:
                        areas.append({
                            "area": nm,
                            "forecast": f.get("forecast", "Partly Cloudy"),
                            "lat": meta[nm].get("latitude"),
                            "lng": meta[nm].get("longitude"),
                        })

        # Fallback if offline
        if not temps:
            temps = [
                {"id": "S108", "name": "Marina Barrage", "lat": 1.2799, "lng": 103.8703, "value": 30.8},
                {"id": "S111", "name": "Scotts Road", "lat": 1.3105, "lng": 103.8365, "value": 30.4},
                {"id": "S107", "name": "East Coast Parkway", "lat": 1.3135, "lng": 103.9625, "value": 30.6},
                {"id": "S116", "name": "Pasir Panjang", "lat": 1.2810, "lng": 103.7540, "value": 30.2},
            ]
        if not humidities:
            humidities = [{"id": "S108", "name": "Marina Barrage", "lat": 1.2799, "lng": 103.8703, "value": 76.0}]
        if not winds:
            winds = [{"id": "S108", "name": "Marina Barrage", "lat": 1.2799, "lng": 103.8703, "value": 4.2}]

        avg_temp = round(sum(x["value"] for x in temps) / len(temps), 1)
        avg_rh = round(sum(x["value"] for x in humidities) / len(humidities), 1)
        raining_count = sum(1 for r in rainfalls if r["value"] > 0.2)

        matrix = {
            "live": bool(temp_ts),
            "updated_at": temp_ts or uv_ts or time.strftime("%Y-%m-%dT%H:%M:%S+08:00"),
            "forecast_period": fc_valid_text,
            "summary": {
                "island_avg_temp_c": avg_temp,
                "island_avg_rh_pct": avg_rh,
                "uv_index": uv_val,
                "raining_stations": raining_count,
                "total_rain_stations": len(rainfalls),
            },
            "stations": {
                "temperature": temps,
                "humidity": humidities,
                "rainfall": rainfalls,
                "wind_knots": winds,
                "forecasts": areas,
            },
        }
        self._weather_cache = matrix
        self._weather_ts = now
        return matrix

    def sample_local_climate(self, lat: float, lng: float, weather_matrix: dict = None) -> dict:
        wm = weather_matrix or self.get_live_weather_matrix()
        st = wm["stations"]

        def nearest(items, default_val, default_name="Singapore"):
            if not items:
                return default_val, default_name, 0
            best = min(items, key=lambda s: haversine_m(lat, lng, s["lat"], s["lng"]))
            return best["value"], best.get("name", best.get("area", default_name)), int(haversine_m(lat, lng, best["lat"], best["lng"]))

        temp_c, temp_station, temp_dist = nearest(st["temperature"], 30.6, "Marina Barrage")
        rh_pct, rh_station, _ = nearest(st["humidity"], 76.0, "Marina Barrage")
        rain_mm, rain_station, _ = nearest(st["rainfall"], 0.0, "City")
        wind_kn, wind_station, _ = nearest(st["wind_knots"], 4.0, "Marina Barrage")
        wind_ms = round(wind_kn * 0.5144, 2)

        area_fc = "Partly Cloudy"
        area_name = "City"
        if st["forecasts"]:
            best_fc = min(st["forecasts"], key=lambda a: haversine_m(lat, lng, a["lat"], a["lng"]))
            area_fc = best_fc["forecast"]
            area_name = best_fc["area"]

        uv = wm["summary"]["uv_index"]
        exposed_feels = compute_feels_like_c(temp_c, rh_pct, wind_ms, uv, shade_ratio=0.1)
        shaded_feels = compute_feels_like_c(temp_c, rh_pct, wind_ms, uv, shade_ratio=0.85)
        wbgt_exposed = estimate_wbgt_c(temp_c, rh_pct, shade_ratio=0.1, uv_index=uv)

        return {
            "air_temp_c": round(temp_c, 1),
            "temp_station": temp_station,
            "temp_station_dist_m": temp_dist,
            "humidity_pct": round(rh_pct, 0),
            "rain_mm": round(rain_mm, 1),
            "rain_station": rain_station,
            "wind_ms": wind_ms,
            "uv_index": uv,
            "area": area_name,
            "forecast_2hr": area_fc,
            "exposed_feels_like_c": exposed_feels,
            "shaded_feels_like_c": shaded_feels,
            "wbgt_exposed_c": wbgt_exposed,
        }

    def onemap_search_optional(self, query: str, onemap_token: str = None):
        """Uses Official SLA OneMap MCP or REST API when user provides an SLA OneMap token."""
        if not onemap_token:
            return []
        # First try SLA OneMap REST Search (fast & deterministic with OneMap token)
        t0 = time.time()
        url = (
            "https://www.onemap.gov.sg/api/common/elastic/search?"
            + urllib.parse.urlencode({"searchVal": query, "returnGeom": "Y", "getAddrDetails": "Y", "pageNum": "1"})
        )
        headers = {
            "Authorization": onemap_token if onemap_token.startswith("Bearer ") else f"Bearer {onemap_token}",
            "User-Agent": "BreezeSG-OneMap/1.0",
        }
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=4.0) as r:
                data = json.loads(r.read().decode("utf-8"))
                ms = int((time.time() - t0) * 1000)
                self._record_trace("onemap.gov.sg", "SLA-Search", query, ms, True, f"{data.get('found', 0)} SG addresses")
                out = []
                for row in data.get("results", [])[:6]:
                    out.append({
                        "name": row.get("SEARCHVAL") or row.get("BUILDING") or query,
                        "lat": float(row["LATITUDE"]),
                        "lng": float(row["LONGITUDE"]),
                        "subtitle": f"SLA OneMap · {row.get('ADDRESS', 'Singapore')}",
                        "source": "sla_onemap",
                    })
                return out
        except Exception as exc:
            ms = int((time.time() - t0) * 1000)
            self._record_trace("onemap.gov.sg", "SLA-Search", query, ms, False, str(exc)[:80])
            return []

    def get_transport_context(
        self,
        orig_pt: tuple,
        dest_pt: tuple,
        lta_account_key: str = None,
        train_line: str = "DTL",
        station_code: str = None,
        station_id: str = None,
    ) -> dict:
        """Fetches live LTA taxi availability + LTA DataMall / SG transit crowd context."""
        from transport_pedestrian import build_transport_context

        ctx = build_transport_context(
            orig_pt=orig_pt,
            dest_pt=dest_pt,
            mcp_hub=self,
            lta_account_key=lta_account_key,
            train_line=train_line,
            station_code=station_code,
            station_id=station_id,
        )
        return {k: v for k, v in ctx.items() if not k.startswith("_")}
