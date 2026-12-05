#!/usr/bin/env python3
"""
BreezeSG HTTP & MCP Bridge Server.
Serves the interactive Singapore Experience Map web app and proxies
Singapore Government MCPs (`singaporeapi.com/mcp`, SLA OneMap MCP) + NEA live feeds.
"""

import json
import mimetypes
import os
import sys
import threading
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from mcp_gov import ONEMAP_MCP_URL, SINGAPORE_API_MCP_URL, SingaporeGovMCPHub
from routing_engine import plan_experience_routes, search_places_sg
from sg_data import SG_EXPERIENCE_ZONES, SG_PITSTOPS, SG_PLACES
from transport_pedestrian import SG_MRT_STATIONS, get_corridor_taxis

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PUBLIC_DIR = os.path.join(BASE_DIR, "public")


def _load_dotenv():
    env_path = os.path.join(BASE_DIR, ".env")
    if not os.path.isfile(env_path):
        return
    with open(env_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            k, v = k.strip(), v.strip().strip('"').strip("'")
            if k and k not in os.environ:
                os.environ[k] = v


_load_dotenv()

MCP_HUB = SingaporeGovMCPHub()


def _start_background_poller():
    """Stale-While-Revalidate daemon refreshing NEA weather, LTA taxis, and SG MCP catalog every 90s."""
    def _loop():
        while True:
            try:
                MCP_HUB.bootstrap_singapore_mcp()
                MCP_HUB.get_live_weather_matrix(force=True)
                get_corridor_taxis((1.3006, 103.8558), (1.2839, 103.8515), MCP_HUB)
            except Exception:
                pass
            time.sleep(90)

    t = threading.Thread(target=_loop, name="BreezeSG-GovPoller", daemon=True)
    t.start()

CURATED_JOURNEY_PRESETS = [
    {
        "id": "bugis_raffles_cool",
        "label": "Bugis → Raffles Place (Cool Kopi & Bay View)",
        "origin": {"name": "Bugis MRT / Bugis Junction", "lat": 1.3006, "lng": 103.8558},
        "destination": {"name": "Raffles Place MRT", "lat": 1.2839, "lng": 103.8515},
        "prompt": "Keep me cool in air-con malls and shaded linkways, grab traditional kopi along the way, and catch a waterfront bay view.",
        "sliders": {"coolness": 88, "shade": 90, "views": 78, "shops": 75, "quiet": 45},
    },
    {
        "id": "chinatown_mbs_scenic",
        "label": "Chinatown → Marina Bay Sands (Shophouses & Skyline)",
        "origin": {"name": "Chinatown MRT / Pagoda Street", "lat": 1.2844, "lng": 103.8440},
        "destination": {"name": "Marina Bay Sands / Bayfront MRT", "lat": 1.2834, "lng": 103.8607},
        "prompt": "Walk through historic shophouse five-foot ways with indie cafes and hawker aromas, ending with a breezy Marina Bay skyline view.",
        "sliders": {"coolness": 65, "shade": 75, "views": 96, "shops": 86, "quiet": 60},
    },
    {
        "id": "dhoby_clarke_canopy",
        "label": "Dhoby Ghaut → Clarke Quay (Lush Rain-Tree Canopy)",
        "origin": {"name": "Dhoby Ghaut MRT / Plaza Singapura", "lat": 1.2993, "lng": 103.8452},
        "destination": {"name": "Clarke Quay MRT / River Promenade", "lat": 1.2887, "lng": 103.8465},
        "prompt": "Quiet green walk under dense Fort Canning heritage tree canopy away from traffic noise, finishing by the river.",
        "sliders": {"coolness": 78, "shade": 88, "views": 92, "shops": 40, "quiet": 95},
    },
    {
        "id": "orchard_somerset_rain",
        "label": "ION Orchard → Plaza Singapura (100% Rain-Safe Retail)",
        "origin": {"name": "Orchard MRT / ION Orchard", "lat": 1.3040, "lng": 103.8318},
        "destination": {"name": "Dhoby Ghaut MRT / Plaza Singapura", "lat": 1.2993, "lng": 103.8452},
        "prompt": "Beat the midday heat and rain — maximum underground air-con malls, boutiques, and coffee stops.",
        "sliders": {"coolness": 96, "shade": 96, "views": 50, "shops": 95, "quiet": 35},
    },
]


class BreezeRequestHandler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        sys.stderr.write(f"[BreezeSG] {self.address_string()} - {fmt % args}\n")

    def _send_json(self, data: dict, status: int = 200):
        raw = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(raw)

    def _read_json_body(self) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0:
            return {}
        raw = self.rfile.read(length).decode("utf-8")
        return json.loads(raw) if raw else {}

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, X-OneMap-Token, X-Gemini-Key, X-LTA-Key")
        self.end_headers()

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        qs = urllib.parse.parse_qs(parsed.query)

        if path == "/api/bootstrap":
            force_refresh = qs.get("refresh", ["0"])[0] == "1"
            lta_key = self.headers.get("X-LTA-Key") or qs.get("lta_account_key", [""])[0] or None
            def_orig = CURATED_JOURNEY_PRESETS[0]["origin"]
            def_dest = CURATED_JOURNEY_PRESETS[0]["destination"]
            with ThreadPoolExecutor(max_workers=3) as pool:
                f_mcp = pool.submit(MCP_HUB.bootstrap_singapore_mcp)
                f_weather = pool.submit(MCP_HUB.get_live_weather_matrix, force_refresh)
                f_trans = pool.submit(
                    MCP_HUB.get_transport_context,
                    (def_orig["lat"], def_orig["lng"]),
                    (def_dest["lat"], def_dest["lng"]),
                    lta_key,
                    "DTL",
                    "DT14",
                    "bugis",
                )
                mcp_info = f_mcp.result()
                weather = f_weather.result()
                transport_ctx = f_trans.result()
            return self._send_json({
                "presets": CURATED_JOURNEY_PRESETS,
                "places": SG_PLACES,
                "zones": SG_EXPERIENCE_ZONES,
                "pitstops": SG_PITSTOPS,
                "mrt_stations": SG_MRT_STATIONS,
                "mcp": mcp_info,
                "weather": weather,
                "transport_context": transport_ctx,
                "traces": MCP_HUB.mcp_trace_log[:14],
            })

        if path == "/api/search":
            q = qs.get("q", [""])[0]
            onemap_token = self.headers.get("X-OneMap-Token") or qs.get("onemap_token", [""])[0]
            items = search_places_sg(q, MCP_HUB, onemap_token=onemap_token or None)
            return self._send_json({"results": items, "traces": MCP_HUB.mcp_trace_log[:8]})

        # Serve static files from PUBLIC_DIR
        rel = "index.html" if path in ("/", "") else path.lstrip("/")
        safe_path = os.path.normpath(os.path.join(PUBLIC_DIR, rel))
        if not safe_path.startswith(PUBLIC_DIR) or not os.path.isfile(safe_path):
            safe_path = os.path.join(PUBLIC_DIR, "index.html")
            if not os.path.isfile(safe_path):
                return self._send_json({"error": "Not found"}, 404)

        ctype, _ = mimetypes.guess_type(safe_path)
        with open(safe_path, "rb") as f:
            body = f.read()
        self.send_response(200)
        self.send_header("Content-Type", ctype or "application/octet-stream")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        try:
            body = self._read_json_body()
        except Exception as exc:
            return self._send_json({"error": f"Invalid JSON: {exc}"}, 400)

        if path == "/api/route":
            origin = body.get("origin") or CURATED_JOURNEY_PRESETS[0]["origin"]
            destination = body.get("destination") or CURATED_JOURNEY_PRESETS[0]["destination"]
            prompt = body.get("prompt", "")
            sliders = body.get("sliders", {})
            gemini_key = body.get("gemini_api_key") or self.headers.get("X-Gemini-Key")
            lta_key = body.get("lta_account_key") or self.headers.get("X-LTA-Key")
            travel_mode = body.get("travel_mode") or "multimodal"
            weather_override = body.get("weather_override")
            result = plan_experience_routes(
                origin=origin,
                destination=destination,
                prompt=prompt,
                sliders=sliders,
                mcp_hub=MCP_HUB,
                gemini_api_key=gemini_key,
                weather_override=weather_override,
                travel_mode=travel_mode,
                lta_account_key=lta_key,
            )
            return self._send_json(result)

        if path == "/api/route-stream":
            origin = body.get("origin") or CURATED_JOURNEY_PRESETS[0]["origin"]
            destination = body.get("destination") or CURATED_JOURNEY_PRESETS[0]["destination"]
            prompt = body.get("prompt", "")
            sliders = body.get("sliders", {})
            gemini_key = body.get("gemini_api_key") or self.headers.get("X-Gemini-Key")
            lta_key = body.get("lta_account_key") or self.headers.get("X-LTA-Key")
            travel_mode = body.get("travel_mode") or "multimodal"
            weather_override = body.get("weather_override")

            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()

            def send_evt(evt_name: str, payload_obj: dict):
                msg = f"event: {evt_name}\ndata: {json.dumps(payload_obj)}\n\n".encode("utf-8")
                self.wfile.write(msg)
                self.wfile.flush()

            try:
                base_res = plan_experience_routes(
                    origin=origin,
                    destination=destination,
                    prompt=prompt,
                    sliders=sliders,
                    mcp_hub=MCP_HUB,
                    gemini_api_key=gemini_key,
                    weather_override=weather_override,
                    travel_mode=travel_mode,
                    lta_account_key=lta_key,
                    use_gemini=False,
                )
                send_evt("base", base_res)

                refined_res = plan_experience_routes(
                    origin=origin,
                    destination=destination,
                    prompt=prompt,
                    sliders=sliders,
                    mcp_hub=MCP_HUB,
                    gemini_api_key=gemini_key,
                    weather_override=weather_override,
                    travel_mode=travel_mode,
                    lta_account_key=lta_key,
                    use_gemini=True,
                )
                send_evt("refined", refined_res)
            except Exception as exc:
                try:
                    send_evt("error", {"error": str(exc)})
                except Exception:
                    pass
            return

        if path == "/api/mcp-query":
            query = body.get("query", "")
            res = MCP_HUB.call_jsonrpc_mcp(
                SINGAPORE_API_MCP_URL,
                "singaporeapi.com/mcp",
                "tools/call",
                {"name": "search_apis", "arguments": {"query": query, "official": True}},
            )
            apis = []
            try:
                apis = json.loads(res["result"]["content"][0]["text"]).get("apis", [])
            except Exception:
                pass
            return self._send_json({
                "apis": apis[:12],
                "traces": MCP_HUB.mcp_trace_log[:12],
            })

        if path == "/api/test-onemap-mcp":
            token = (body.get("onemap_token") or "").strip()
            email = (body.get("email") or "").strip()
            password = (body.get("password") or "").strip()

            if not token and email and password:
                # Exchange SLA OneMap credentials for token
                try:
                    req = urllib.request.Request(
                        "https://www.onemap.gov.sg/api/auth/post/getToken",
                        data=json.dumps({"email": email, "password": password}).encode("utf-8"),
                        headers={"Content-Type": "application/json", "User-Agent": "BreezeSG/1.0"},
                        method="POST",
                    )
                    with urllib.request.urlopen(req, timeout=6) as r:
                        tok_data = json.loads(r.read().decode("utf-8"))
                        token = tok_data.get("access_token", "")
                except Exception as exc:
                    return self._send_json({"ok": False, "error": f"Token exchange failed: {exc}"}, 400)

            if not token:
                return self._send_json({"ok": False, "error": "Provide a token or SLA OneMap email/password."}, 400)

            mcp_res = MCP_HUB.call_jsonrpc_mcp(
                ONEMAP_MCP_URL,
                "sla-onemap-mcp",
                "initialize",
                {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {},
                    "clientInfo": {"name": "breeze-sg", "version": "1.0.0"},
                },
                auth_token=token,
            )
            search_test = MCP_HUB.onemap_search_optional("Marina Bay", token)
            ok = ("result" in mcp_res) or bool(search_test)
            return self._send_json({
                "ok": ok,
                "token": token,
                "mcp_response": mcp_res,
                "sample_results": len(search_test),
                "traces": MCP_HUB.mcp_trace_log[:10],
            })

        return self._send_json({"error": "Unknown endpoint"}, 404)


def main():
    _start_background_poller()
    host = os.environ.get("HOST", "0.0.0.0")
    port = int(os.environ.get("PORT", "8765"))
    server = ThreadingHTTPServer((host, port), BreezeRequestHandler)
    print(f"BreezeSG Experience Map server listening on http://{host}:{port}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
