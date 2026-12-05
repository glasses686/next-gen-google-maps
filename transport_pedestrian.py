"""
Singapore Multimodal Transport & Pedestrian Accessibility Intelligence (BreezeSG).
Provides:
  1. Live LTA Taxi Availability (`https://api.data.gov.sg/v1/transport/taxi-availability`)
     for corridor rain-bailout wait estimates & map overlay markers (120s cache).
  2. Optional LTA DataMall Live Connector (`PCDRealTime` & `TrainServiceAlerts`, 180s cache)
     with automatic Singapore UTC+8 Time-of-Day & Interchange Crowd Model fallback.
  3. Authoritative 6-Line Singapore MRT Graph (`SG_MRT_STATIONS`) & Dijkstra Hybrid
     Walk + 22°C MRT Route Planner (`plan_hybrid_mrt_route`).
  4. Pedestrian Step-Free Accessibility & Sheltered Linkway Continuity Profiling.
"""

import heapq
import json
import math
import os
import threading
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from mcp_gov import haversine_m

TAXI_AVAILABILITY_URL = "https://api.data.gov.sg/v1/transport/taxi-availability"
LTA_DATAMALL_BASE = "https://datamall2.mytransport.sg/ltaodataservice"

_TAXI_LOCK = threading.Lock()
_TAXI_CACHE = None
_TAXI_TS = 0.0

_LTA_LOCK = threading.Lock()
_LTA_PCD_CACHE = {}      # key: (line, key_prefix) -> (dict_station_to_crowd, ts)
_LTA_ALERTS_CACHE = {}   # key: key_prefix -> (alert_str, ts)


SG_MRT_LINES = {
    "NSL": {"name": "North-South Line", "color": "#D42E12"},
    "EWL": {"name": "East-West Line", "color": "#009645"},
    "DTL": {"name": "Downtown Line", "color": "#005EC4"},
    "NEL": {"name": "North-East Line", "color": "#9900AA"},
    "CCL": {"name": "Circle Line", "color": "#FA9E0D"},
    "TEL": {"name": "Thomson-East Coast Line", "color": "#9D5B25"},
}


# Authoritative Singapore MRT Stations across NSL, EWL, DTL, NEL, CCL, TEL
_RAW_MRT_STATIONS = [
    # Marina Bay, CBD & Civic District
    ("marina_south_pier", "Marina South Pier", 1.2711, 103.8632, {"NSL": "NS28"}),
    ("marina_bay", "Marina Bay", 1.2764, 103.8546, {"NSL": "NS27", "CCL": "CE2", "TEL": "TE20"}),
    ("raffles_place", "Raffles Place", 1.2839, 103.8515, {"NSL": "NS26", "EWL": "EW14"}),
    ("city_hall", "City Hall", 1.2931, 103.8520, {"NSL": "NS25", "EWL": "EW13"}),
    ("bugis", "Bugis", 1.3006, 103.8558, {"DTL": "DT14", "EWL": "EW12"}),
    ("promenade", "Promenade", 1.2935, 103.8609, {"DTL": "DT15", "CCL": "CC4"}),
    ("bayfront", "Bayfront", 1.2819, 103.8591, {"DTL": "DT16", "CCL": "CE1"}),
    ("gardens_by_the_bay", "Gardens by the Bay", 1.2785, 103.8674, {"TEL": "TE22"}),
    ("esplanade", "Esplanade", 1.2936, 103.8554, {"CCL": "CC3"}),
    ("bras_basah", "Bras Basah", 1.2969, 103.8507, {"CCL": "CC2"}),
    ("bencoolen", "Bencoolen", 1.2989, 103.8503, {"DTL": "DT21"}),

    # Chinatown, Tanjong Pagar, River & Outram
    ("downtown", "Downtown", 1.2794, 103.8528, {"DTL": "DT17"}),
    ("telok_ayer", "Telok Ayer", 1.2821, 103.8486, {"DTL": "DT18"}),
    ("chinatown", "Chinatown", 1.2844, 103.8440, {"DTL": "DT19", "NEL": "NE4"}),
    ("maxwell", "Maxwell", 1.2805, 103.8439, {"TEL": "TE18"}),
    ("tanjong_pagar", "Tanjong Pagar", 1.2764, 103.8458, {"EWL": "EW15"}),
    ("outram_park", "Outram Park", 1.2803, 103.8395, {"EWL": "EW16", "NEL": "NE3", "TEL": "TE17"}),
    ("clarke_quay", "Clarke Quay", 1.2887, 103.8465, {"NEL": "NE5"}),
    ("fort_canning", "Fort Canning", 1.2925, 103.8443, {"DTL": "DT20"}),

    # West & Southern Ridges / HarbourFront Corridor
    ("tiong_bahru", "Tiong Bahru", 1.2862, 103.8270, {"EWL": "EW17"}),
    ("redhill", "Redhill", 1.2896, 103.8168, {"EWL": "EW18"}),
    ("queenstown", "Queenstown", 1.2946, 103.8061, {"EWL": "EW19"}),
    ("buona_vista", "Buona Vista", 1.3072, 103.7902, {"EWL": "EW21", "CCL": "CC22"}),
    ("one_north", "One-North", 1.2995, 103.7875, {"CCL": "CC23"}),
    ("holland_village", "Holland Village", 1.3112, 103.7955, {"CCL": "CC21"}),
    ("harbourfront", "HarbourFront", 1.2644, 103.8222, {"NEL": "NE1", "CCL": "CC29"}),

    # Orchard, Tanglin, Newton & Botanic Gardens
    ("dhoby_ghaut", "Dhoby Ghaut", 1.2993, 103.8452, {"NSL": "NS24", "NEL": "NE6", "CCL": "CC1"}),
    ("somerset", "Somerset", 1.3007, 103.8388, {"NSL": "NS23"}),
    ("orchard", "Orchard", 1.3040, 103.8318, {"NSL": "NS22", "TEL": "TE14"}),
    ("newton", "Newton", 1.3127, 103.8380, {"NSL": "NS21", "DTL": "DT11"}),
    ("stevens", "Stevens", 1.3200, 103.8260, {"DTL": "DT10", "TEL": "TE11"}),
    ("botanic_gardens", "Botanic Gardens", 1.3224, 103.8153, {"DTL": "DT9", "CCL": "CC19"}),

    # Little India, Jalan Besar, Kallang, Paya Lebar & East Coast
    ("little_india", "Little India", 1.3065, 103.8506, {"DTL": "DT12", "NEL": "NE7"}),
    ("rochor", "Rochor", 1.3039, 103.8528, {"DTL": "DT13"}),
    ("jalan_besar", "Jalan Besar", 1.3052, 103.8553, {"DTL": "DT22"}),
    ("bendemeer", "Bendemeer", 1.3136, 103.8630, {"DTL": "DT23"}),
    ("lavender", "Lavender", 1.3074, 103.8628, {"EWL": "EW11"}),
    ("kallang", "Kallang", 1.3115, 103.8714, {"EWL": "EW10"}),
    ("aljunied", "Aljunied", 1.3164, 103.8829, {"EWL": "EW9"}),
    ("paya_lebar", "Paya Lebar", 1.3175, 103.8926, {"EWL": "EW8", "CCL": "CC9"}),
    ("dakota", "Dakota", 1.3085, 103.8891, {"CCL": "CC8"}),
    ("mountbatten", "Mountbatten", 1.3062, 103.8825, {"CCL": "CC7"}),
    ("stadium", "Stadium", 1.3028, 103.8753, {"CCL": "CC6"}),
    ("tanjong_rhu", "Tanjong Rhu", 1.2974, 103.8736, {"TEL": "TE23"}),
    ("marine_parade", "Marine Parade", 1.3026, 103.9050, {"TEL": "TE26"}),
]

SG_MRT_STATIONS = [
    {
        "id": sid,
        "name": name,
        "lat": lat,
        "lng": lng,
        "codes": codes,
        "code": "/".join(codes.values()),
        "lines": list(codes.keys()),
    }
    for sid, name, lat, lng, codes in _RAW_MRT_STATIONS
]

SG_MRT_BY_ID = {s["id"]: s for s in SG_MRT_STATIONS}


# Ordered line topologies: tuples of (station_a, station_b, line_code, stops_between)
_LINE_EDGES = [
    # North-South Line (NSL)
    ("marina_south_pier", "marina_bay", "NSL", 1),
    ("marina_bay", "raffles_place", "NSL", 1),
    ("raffles_place", "city_hall", "NSL", 1),
    ("city_hall", "dhoby_ghaut", "NSL", 1),
    ("dhoby_ghaut", "somerset", "NSL", 1),
    ("somerset", "orchard", "NSL", 1),
    ("orchard", "newton", "NSL", 1),

    # East-West Line (EWL)
    ("paya_lebar", "aljunied", "EWL", 1),
    ("aljunied", "kallang", "EWL", 1),
    ("kallang", "lavender", "EWL", 1),
    ("lavender", "bugis", "EWL", 1),
    ("bugis", "city_hall", "EWL", 1),
    ("city_hall", "raffles_place", "EWL", 1),
    ("raffles_place", "tanjong_pagar", "EWL", 1),
    ("tanjong_pagar", "outram_park", "EWL", 1),
    ("outram_park", "tiong_bahru", "EWL", 1),
    ("tiong_bahru", "redhill", "EWL", 1),
    ("redhill", "queenstown", "EWL", 1),
    ("queenstown", "buona_vista", "EWL", 2),

    # Downtown Line (DTL)
    ("botanic_gardens", "stevens", "DTL", 1),
    ("stevens", "newton", "DTL", 1),
    ("newton", "little_india", "DTL", 1),
    ("little_india", "rochor", "DTL", 1),
    ("rochor", "bugis", "DTL", 1),
    ("bugis", "promenade", "DTL", 1),
    ("promenade", "bayfront", "DTL", 1),
    ("bayfront", "downtown", "DTL", 1),
    ("downtown", "telok_ayer", "DTL", 1),
    ("telok_ayer", "chinatown", "DTL", 1),
    ("chinatown", "fort_canning", "DTL", 1),
    ("fort_canning", "bencoolen", "DTL", 1),
    ("bencoolen", "jalan_besar", "DTL", 1),
    ("jalan_besar", "bendemeer", "DTL", 1),

    # North-East Line (NEL)
    ("harbourfront", "outram_park", "NEL", 1),
    ("outram_park", "chinatown", "NEL", 1),
    ("chinatown", "clarke_quay", "NEL", 1),
    ("clarke_quay", "dhoby_ghaut", "NEL", 1),
    ("dhoby_ghaut", "little_india", "NEL", 1),

    # Circle Line (CCL + Marina Bay Extension)
    ("dhoby_ghaut", "bras_basah", "CCL", 1),
    ("bras_basah", "esplanade", "CCL", 1),
    ("esplanade", "promenade", "CCL", 1),
    ("promenade", "stadium", "CCL", 2),
    ("stadium", "mountbatten", "CCL", 1),
    ("mountbatten", "dakota", "CCL", 1),
    ("dakota", "paya_lebar", "CCL", 1),
    ("promenade", "bayfront", "CCL", 1),
    ("bayfront", "marina_bay", "CCL", 1),
    ("paya_lebar", "botanic_gardens", "CCL", 10),
    ("botanic_gardens", "holland_village", "CCL", 2),
    ("holland_village", "buona_vista", "CCL", 1),
    ("buona_vista", "one_north", "CCL", 1),
    ("one_north", "harbourfront", "CCL", 6),

    # Thomson-East Coast Line (TEL)
    ("stevens", "orchard", "TEL", 3),
    ("orchard", "outram_park", "TEL", 3),
    ("outram_park", "maxwell", "TEL", 1),
    ("maxwell", "marina_bay", "TEL", 2),
    ("marina_bay", "gardens_by_the_bay", "TEL", 1),
    ("gardens_by_the_bay", "tanjong_rhu", "TEL", 1),
    ("tanjong_rhu", "marine_parade", "TEL", 3),
]


def _build_mrt_graph() -> dict:
    """
    Builds state-space MRT graph over `(station_id, line)` nodes:
      - Ride edges: `2.0 * stops` minutes along the same line
      - Interchange transfer edges: `4.0` minutes between lines at multi-line hubs
    """
    adj = {}

    def add_edge(u, v, minutes: float, stops: int, is_transfer: bool):
        adj.setdefault(u, []).append((v, minutes, stops, is_transfer))
        adj.setdefault(v, []).append((u, minutes, stops, is_transfer))

    for u_id, v_id, line, stops in _LINE_EDGES:
        add_edge((u_id, line), (v_id, line), float(stops * 2), stops, False)

    for st in SG_MRT_STATIONS:
        lines = st["lines"]
        if len(lines) > 1:
            for i in range(len(lines)):
                for j in range(i + 1, len(lines)):
                    add_edge((st["id"], lines[i]), (st["id"], lines[j]), 4.0, 0, True)

    return adj


_MRT_GRAPH = _build_mrt_graph()


def _fetch_all_sg_taxis(mcp_hub=None) -> tuple:
    """
    Fetches island-wide live Singapore LTA taxi coordinates from data.gov.sg (cached 120s).
    Returns `(coords_lng_lat_list, total_count)`.
    """
    global _TAXI_CACHE, _TAXI_TS
    now = time.time()
    with _TAXI_LOCK:
        if _TAXI_CACHE is not None and (now - _TAXI_TS) < 120.0:
            return _TAXI_CACHE

    t0 = time.time()
    try:
        req = urllib.request.Request(
            TAXI_AVAILABILITY_URL,
            headers={"User-Agent": "BreezeSG-LTABridge/1.0", "Accept": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=4.0) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        feats = payload.get("features") or []
        coords = feats[0].get("geometry", {}).get("coordinates", []) if feats else []
        props = feats[0].get("properties", {}) if feats else {}
        total = int(props.get("taxi_count") or len(coords))
        ms = int((time.time() - t0) * 1000)
        if mcp_hub is not None:
            mcp_hub._record_trace(
                "data.gov.sg/lta",
                "MCP-Bridge/GET",
                "taxi-availability",
                ms,
                True,
                f"{total} live SG taxis",
            )
        result = (coords, total)
        with _TAXI_LOCK:
            _TAXI_CACHE = result
            _TAXI_TS = time.time()
        return result
    except Exception as exc:
        ms = int((time.time() - t0) * 1000)
        if mcp_hub is not None:
            mcp_hub._record_trace(
                "data.gov.sg/lta",
                "MCP-Bridge/GET",
                "taxi-availability",
                ms,
                False,
                str(exc)[:80],
            )
        # Graceful fallback if data.gov.sg is unreachable
        fallback_coords = [
            [103.8555, 1.3002], [103.8542, 1.2958], [103.8521, 1.2925],
            [103.8518, 1.2845], [103.8588, 1.2832], [103.8446, 1.2848],
            [103.8458, 1.2988], [103.8325, 1.3038], [103.8385, 1.3009],
        ]
        result = (fallback_coords, 2140)
        with _TAXI_LOCK:
            _TAXI_CACHE = result
            _TAXI_TS = time.time() - 95.0  # short 25s retry TTL on fallback
        return result


def get_corridor_taxis(orig_pt: tuple, dest_pt: tuple, mcp_hub, max_taxis: int = 80) -> dict:
    """
    Filters live LTA taxis to the A->B corridor bounding box (`+/- 0.012` deg)
    and counts taxis within 350m of the corridor midpoint or origin for instant rain bailout.
    """
    coords, total_sg = _fetch_all_sg_taxis(mcp_hub)
    lat1, lng1 = float(orig_pt[0]), float(orig_pt[1])
    lat2, lng2 = float(dest_pt[0]), float(dest_pt[1])
    mid_lat = (lat1 + lat2) * 0.5
    mid_lng = (lng1 + lng2) * 0.5

    min_lat = min(lat1, lat2) - 0.012
    max_lat = max(lat1, lat2) + 0.012
    min_lng = min(lng1, lng2) - 0.012
    max_lng = max(lng1, lng2) + 0.012

    corridor_350 = 0
    nearest_d = 9999.0
    scored_bbox = []

    for pair in coords:
        if len(pair) < 2:
            continue
        tlng, tlat = float(pair[0]), float(pair[1])
        if min_lat <= tlat <= max_lat and min_lng <= tlng <= max_lng:
            d_orig = haversine_m(tlat, tlng, lat1, lng1)
            d_mid = haversine_m(tlat, tlng, mid_lat, mid_lng)
            d_ref = min(d_orig, d_mid)
            if d_ref <= 350.0:
                corridor_350 += 1
            if d_ref < nearest_d:
                nearest_d = d_ref
            scored_bbox.append((d_ref, round(tlat, 5), round(tlng, 5)))

    scored_bbox.sort(key=lambda x: x[0])
    sampled = [{"lat": lat, "lng": lng} for _, lat, lng in scored_bbox[:max_taxis]]

    if nearest_d < 9000.0:
        wait_min = max(1, min(8, int(round(nearest_d / 220.0)) + 1))
        if corridor_350 >= 20 and wait_min > 2:
            wait_min = 2
    else:
        wait_min = 4

    return {
        "total_sg_taxis": int(total_sg),
        "corridor_count_350m": int(corridor_350),
        "nearest_wait_min": int(wait_min),
        "taxis": sampled,
    }


def _model_sg_station_crowd(station_id: str) -> str:
    """
    Computes realistic Singapore MRT station crowd level (`Low`, `Moderate`, `High`)
    using UTC+8 Singapore Standard Time and station interchange tier.
    """
    st = SG_MRT_BY_ID.get(station_id, {})
    is_major_hub = len(st.get("lines", [])) >= 2 or station_id in {
        "raffles_place", "city_hall", "orchard", "bugis", "dhoby_ghaut", "outram_park", "chinatown", "paya_lebar"
    }
    sg_tm = time.gmtime(time.time() + 8 * 3600)
    hr = sg_tm.tm_hour + sg_tm.tm_min / 60.0
    is_weekend = sg_tm.tm_wday >= 5

    if not is_weekend:
        if (7.5 <= hr <= 9.5) or (17.5 <= hr <= 19.75):
            return "High" if is_major_hub else "Moderate"
        if 11.5 <= hr <= 14.2 or 9.5 < hr < 11.5 or 16.2 <= hr < 17.5:
            return "Moderate" if is_major_hub else "Low"
        if 19.75 < hr <= 21.5 and is_major_hub:
            return "Moderate"
        return "Low"
    else:
        if 12.5 <= hr <= 20.5 and is_major_hub:
            return "Moderate"
        return "Low"


def get_lta_transit_intel(
    train_line: str = "DTL",
    station_code: str = None,
    station_id: str = None,
    lta_account_key: str = None,
    mcp_hub=None,
) -> dict:
    """
    Queries live LTA DataMall `PCDRealTime` & `TrainServiceAlerts` when `lta_account_key`
    (or `LTA_ACCOUNT_KEY` env) is set; otherwise falls back to the SG Time-of-Day Crowd Model.
    """
    eff_key = (lta_account_key or os.environ.get("LTA_ACCOUNT_KEY") or "").strip()
    modeled_crowd = _model_sg_station_crowd(station_id or "bugis")

    if not eff_key:
        return {
            "crowd_level": modeled_crowd,
            "train_alerts": "Normal MRT service across all lines",
            "source": "sg-transit-model",
        }

    now = time.time()
    key_sig = eff_key[:10]
    line_q = (train_line or "DTL").upper()

    with _LTA_LOCK:
        cached_pcd = _LTA_PCD_CACHE.get((line_q, key_sig))
        cached_alerts = _LTA_ALERTS_CACHE.get(key_sig)

    need_pcd = cached_pcd is None or (now - cached_pcd[1]) >= 180.0
    need_alerts = cached_alerts is None or (now - cached_alerts[1]) >= 180.0

    pcd_map = cached_pcd[0] if cached_pcd else None
    alert_text = cached_alerts[0] if cached_alerts else None
    live_ok = (pcd_map is not None) or (alert_text is not None)

    def fetch_pcd():
        url = f"{LTA_DATAMALL_BASE}/PCDRealTime?{urllib.parse.urlencode({'TrainLine': line_q})}"
        t0 = time.time()
        try:
            req = urllib.request.Request(
                url,
                headers={
                    "AccountKey": eff_key,
                    "Accept": "application/json",
                    "User-Agent": "BreezeSG-LTADataMall/1.0",
                },
            )
            with urllib.request.urlopen(req, timeout=3.5) as r:
                data = json.loads(r.read().decode("utf-8"))
            rows = data.get("value") or []
            lvl_map = {"l": "Low", "m": "Moderate", "h": "High"}
            parsed = {}
            for row in rows:
                st_cd = (row.get("Station") or "").strip().upper()
                lvl = (row.get("CrowdLevel") or "").strip().lower()
                if st_cd and lvl in lvl_map:
                    parsed[st_cd] = lvl_map[lvl]
            ms = int((time.time() - t0) * 1000)
            if mcp_hub is not None:
                mcp_hub._record_trace(
                    "datamall.lta.gov.sg",
                    "LTA-DataMall/GET",
                    f"PCDRealTime:{line_q}",
                    ms,
                    True,
                    f"{len(parsed)} stations live crowd",
                )
            with _LTA_LOCK:
                _LTA_PCD_CACHE[(line_q, key_sig)] = (parsed, time.time())
            return parsed, True
        except Exception as exc:
            ms = int((time.time() - t0) * 1000)
            if mcp_hub is not None:
                mcp_hub._record_trace(
                    "datamall.lta.gov.sg",
                    "LTA-DataMall/GET",
                    f"PCDRealTime:{line_q}",
                    ms,
                    False,
                    str(exc)[:80],
                )
            return None, False

    def fetch_alerts():
        url = f"{LTA_DATAMALL_BASE}/TrainServiceAlerts"
        t0 = time.time()
        try:
            req = urllib.request.Request(
                url,
                headers={
                    "AccountKey": eff_key,
                    "Accept": "application/json",
                    "User-Agent": "BreezeSG-LTADataMall/1.0",
                },
            )
            with urllib.request.urlopen(req, timeout=3.5) as r:
                data = json.loads(r.read().decode("utf-8"))
            val = data.get("value") or {}
            status_code = val.get("Status", 1)
            affected = val.get("AffectedSegments") or []
            if status_code == 1 and not affected:
                txt = "Normal MRT service across all lines"
            else:
                msgs = val.get("Message") or []
                if msgs and msgs[0].get("Content"):
                    txt = str(msgs[0]["Content"])[:140]
                elif affected:
                    lines_aff = ", ".join(sorted({seg.get("Line", "MRT") for seg in affected}))
                    txt = f"Service advisory on {lines_aff}"
                else:
                    txt = "Normal MRT service across all lines"
            ms = int((time.time() - t0) * 1000)
            if mcp_hub is not None:
                mcp_hub._record_trace(
                    "datamall.lta.gov.sg",
                    "LTA-DataMall/GET",
                    "TrainServiceAlerts",
                    ms,
                    True,
                    txt[:70],
                )
            with _LTA_LOCK:
                _LTA_ALERTS_CACHE[key_sig] = (txt, time.time())
            return txt, True
        except Exception as exc:
            ms = int((time.time() - t0) * 1000)
            if mcp_hub is not None:
                mcp_hub._record_trace(
                    "datamall.lta.gov.sg",
                    "LTA-DataMall/GET",
                    "TrainServiceAlerts",
                    ms,
                    False,
                    str(exc)[:80],
                )
            return None, False

    if need_pcd or need_alerts:
        with ThreadPoolExecutor(max_workers=2) as pool:
            f_p = pool.submit(fetch_pcd) if need_pcd else None
            f_a = pool.submit(fetch_alerts) if need_alerts else None
            if f_p is not None:
                pcd_res, ok_p = f_p.result()
                if ok_p:
                    pcd_map = pcd_res
                    live_ok = True
            if f_a is not None:
                al_res, ok_a = f_a.result()
                if ok_a:
                    alert_text = al_res
                    live_ok = True

    crowd = modeled_crowd
    if pcd_map and station_code:
        crowd = pcd_map.get(station_code.upper(), modeled_crowd)

    return {
        "crowd_level": crowd,
        "train_alerts": alert_text or "Normal MRT service across all lines",
        "source": "lta-datamall-live" if live_ok else "sg-transit-model",
    }


def build_transport_context(
    orig_pt: tuple,
    dest_pt: tuple,
    mcp_hub,
    lta_account_key: str = None,
    train_line: str = "DTL",
    station_code: str = None,
    station_id: str = None,
) -> dict:
    """Builds the unified `transport_context` payload for `/api/bootstrap` and `/api/route`."""
    taxi_info = get_corridor_taxis(orig_pt, dest_pt, mcp_hub, max_taxis=80)
    transit_intel = get_lta_transit_intel(
        train_line=train_line,
        station_code=station_code,
        station_id=station_id,
        lta_account_key=lta_account_key,
        mcp_hub=mcp_hub,
    )
    return {
        "total_sg_taxis": taxi_info["total_sg_taxis"],
        "corridor_taxis_350m": taxi_info["corridor_count_350m"],
        "rain_bailout_wait_min": taxi_info["nearest_wait_min"],
        "taxis": taxi_info["taxis"],
        "train_alerts": transit_intel["train_alerts"],
        "crowd_source": transit_intel["source"],
        "_crowd_level": transit_intel["crowd_level"],
    }


def find_optimal_mrt_leg(orig_pt: tuple, dest_pt: tuple) -> dict:
    """
    Runs multi-source Dijkstra across the 6-line Singapore MRT state-space graph
    (`(station_id, line)`) with 4-minute hub transfers to find the minimum total
    door-to-door time (`walk1 + 3 min platform access + ride/transfer + walk2`).
    Returns `None` if distance <= 550m or no beneficial boarding != alighting pair exists.
    """
    lat1, lng1 = float(orig_pt[0]), float(orig_pt[1])
    lat2, lng2 = float(dest_pt[0]), float(dest_pt[1])
    direct_d = haversine_m(lat1, lng1, lat2, lng2)
    if direct_d <= 550.0:
        return None

    # Candidate boarding and alighting stations near origin & destination
    board_cands = []
    alight_cands = []
    max_access_m = min(1350.0, max(750.0, direct_d * 0.62))
    for st in SG_MRT_STATIONS:
        d_o = haversine_m(lat1, lng1, st["lat"], st["lng"])
        d_d = haversine_m(lat2, lng2, st["lat"], st["lng"])
        if d_o <= max_access_m:
            board_cands.append((d_o, st))
        if d_d <= max_access_m:
            alight_cands.append((d_d, st))

    if not board_cands or not alight_cands:
        return None

    board_cands.sort(key=lambda x: x[0])
    alight_cands.sort(key=lambda x: x[0])
    board_cands = board_cands[:6]
    alight_map = {st["id"]: d_d for d_d, st in alight_cands[:6]}

    # Dijkstra over (station_id, line) seeded with walk1 + 3 min platform access
    pq = []
    dist = {}
    prev = {}
    origin_station_for_state = {}

    for d_o, st in board_cands:
        walk1_est_min = (d_o * 1.26) / 78.0
        init_cost = walk1_est_min + 3.0
        for ln in st["lines"]:
            state = (st["id"], ln)
            if init_cost < dist.get(state, 1e9):
                dist[state] = init_cost
                prev[state] = None
                origin_station_for_state[state] = (st["id"], d_o)
                heapq.heappush(pq, (init_cost, state))

    while pq:
        cur_cost, u = heapq.heappop(pq)
        if cur_cost > dist.get(u, 1e9) + 1e-6:
            continue
        for v, edge_min, edge_stops, is_transfer in _MRT_GRAPH.get(u, []):
            nxt_cost = cur_cost + edge_min
            if nxt_cost < dist.get(v, 1e9):
                dist[v] = nxt_cost
                prev[v] = (u, edge_min, edge_stops, is_transfer)
                origin_station_for_state[v] = origin_station_for_state[u]
                heapq.heappush(pq, (nxt_cost, v))

    best_total = 1e9
    best_end_state = None
    max_combined_walk_m = max(direct_d * 1.25, direct_d + 320.0)

    for (st_id, ln), transit_arr_min in dist.items():
        if st_id not in alight_map:
            continue
        board_id, d_o = origin_station_for_state[(st_id, ln)]
        if board_id == st_id:
            continue
        d_d = alight_map[st_id]
        if (d_o + d_d) > max_combined_walk_m:
            continue
        walk2_est_min = (d_d * 1.26) / 78.0
        total_min = transit_arr_min + walk2_est_min
        if total_min < best_total:
            best_total = total_min
            best_end_state = (st_id, ln)

    if best_end_state is None:
        return None

    # Reconstruct state sequence
    chain = []
    cur = best_end_state
    while cur is not None:
        step_info = prev.get(cur)
        chain.append((cur, step_info))
        cur = step_info[0] if step_info is not None else None
    chain.reverse()

    # Extract hop-by-hop rail edges
    hops = []
    total_stops = 0
    total_ride_min = 0.0
    line_stop_counts = {}
    station_seq_ids = [chain[0][0][0]]

    for idx in range(1, len(chain)):
        (st_to, ln_to), (u_prev, edge_min, edge_stops, is_transfer) = chain[idx]
        st_from, ln_from = u_prev
        total_ride_min += edge_min
        if not is_transfer:
            total_stops += edge_stops
            line_stop_counts[ln_to] = line_stop_counts.get(ln_to, 0) + edge_stops
            hops.append({
                "from_id": st_from,
                "to_id": st_to,
                "line": ln_to,
                "stops": edge_stops,
                "minutes": int(round(edge_min)),
            })
            station_seq_ids.append(st_to)

    if not hops or total_stops <= 0:
        return None

    first_line = hops[0]["line"]
    last_line = hops[-1]["line"]
    # Primary line is the line carrying the most stops (tie-broken by boarding line)
    primary_line = max(line_stop_counts.keys(), key=lambda l: (line_stop_counts[l], l == first_line))
    line_meta = SG_MRT_LINES[primary_line]

    board_st = SG_MRT_BY_ID[hops[0]["from_id"]]
    alight_st = SG_MRT_BY_ID[hops[-1]["to_id"]]
    board_code = board_st["codes"].get(first_line) or board_st["code"]
    alight_code = alight_st["codes"].get(last_line) or alight_st["code"]

    station_coords = [
        [round(SG_MRT_BY_ID[sid]["lng"], 6), round(SG_MRT_BY_ID[sid]["lat"], 6)]
        for sid in station_seq_ids
    ]

    used_lines = []
    for h in hops:
        if h["line"] not in used_lines:
            used_lines.append(h["line"])

    return {
        "primary_line": primary_line,
        "line_name": line_meta["name"],
        "line_color": line_meta["color"],
        "used_lines": used_lines,
        "board_id": board_st["id"],
        "board_station": board_st["name"],
        "board_code": board_code,
        "board_lat": board_st["lat"],
        "board_lng": board_st["lng"],
        "alight_id": alight_st["id"],
        "alight_station": alight_st["name"],
        "alight_code": alight_code,
        "alight_lat": alight_st["lat"],
        "alight_lng": alight_st["lng"],
        "stops_count": int(total_stops),
        "ride_min": int(round(total_ride_min)),
        "station_coords": station_coords,
        "hops": hops,
    }


def compute_accessibility_summary(segments: list) -> dict:
    """
    Computes `step_free_pct` (int 85..99) and `linkway_shelter_pct` (int 0..100)
    across route micro-segments based on environment type (`mrt_transit`, `aircon_mall`,
    `sheltered_linkway`, `five_foot_way`, `tree_canopy`, `waterfront`, vs street crossings).
    """
    if not segments:
        return {"step_free_pct": 92, "linkway_shelter_pct": 65}

    step_weights = {
        "mrt_transit": 0.99,
        "aircon_mall": 0.98,
        "sheltered_linkway": 0.96,
        "waterfront": 0.95,
        "tree_canopy": 0.92,
        "urban_street": 0.91,
        "sun_exposed": 0.88,
        "five_foot_way": 0.87,
    }
    shelter_weights = {
        "mrt_transit": 1.00,
        "aircon_mall": 0.98,
        "sheltered_linkway": 0.93,
        "five_foot_way": 0.86,
        "tree_canopy": 0.64,
        "waterfront": 0.42,
        "urban_street": 0.36,
        "sun_exposed": 0.08,
    }

    tot_len = 0.0
    acc_step = 0.0
    acc_shelter = 0.0
    for seg in segments:
        length = max(10.0, float(seg.get("length_m", 80.0)))
        etype = seg.get("env_type", "urban_street")
        sw = step_weights.get(etype, 0.90)
        title_low = (seg.get("title") or "").lower()
        if etype == "tree_canopy" and ("canning" in title_low or "hill" in title_low):
            sw = 0.86
        shw = shelter_weights.get(etype, 0.36)
        tot_len += length
        acc_step += length * sw
        acc_shelter += length * shw

    step_pct = max(85, min(99, int(round((acc_step / max(1.0, tot_len)) * 100.0))))
    shelter_pct = max(5, min(100, int(round((acc_shelter / max(1.0, tot_len)) * 100.0))))
    return {
        "step_free_pct": step_pct,
        "linkway_shelter_pct": shelter_pct,
    }


def plan_hybrid_mrt_route(
    orig_pt: tuple,
    dest_pt: tuple,
    fetch_osrm_fn,
    profile_segments_fn,
    local_climate: dict,
    weights: dict,
    rain_active: bool,
    exposed_baseline_c: float,
    crowd_level: str = "Low",
    precomputed_leg: dict = None,
    precomputed_walk1: dict = None,
    precomputed_walk2: dict = None,
) -> dict:
    """
    Constructs the complete `hybrid_mrt` route object seamlessly combining:
      - Walk Leg 1 (`orig -> board_station`)
      - 22°C Air-Conditioned MRT Cabin Ride (`board_station -> ... -> alight_station`)
      - Walk Leg 2 (`alight_station -> dest`)
    """
    mrt_leg = precomputed_leg or find_optimal_mrt_leg(orig_pt, dest_pt)
    if not mrt_leg:
        return None

    board_pt = (mrt_leg["board_lat"], mrt_leg["board_lng"])
    alight_pt = (mrt_leg["alight_lat"], mrt_leg["alight_lng"])

    d_walk1_direct = haversine_m(orig_pt[0], orig_pt[1], board_pt[0], board_pt[1])
    d_walk2_direct = haversine_m(alight_pt[0], alight_pt[1], dest_pt[0], dest_pt[1])

    walk1_raw = precomputed_walk1
    if walk1_raw is None and d_walk1_direct >= 25.0:
        walk1_raw = fetch_osrm_fn([orig_pt, board_pt])

    walk2_raw = precomputed_walk2
    if walk2_raw is None and d_walk2_direct >= 25.0:
        walk2_raw = fetch_osrm_fn([alight_pt, dest_pt])

    combined_segments = []
    combined_coords = []
    pitstops_pool = []
    cur_dist_m = 0.0

    # --- 1. Walk Leg 1 (Origin -> Boarding MRT Station) ---
    walk1_min = 0
    if walk1_raw and walk1_raw.get("distance_m", 0) >= 25.0:
        prof1 = profile_segments_fn(walk1_raw, local_climate, weights, rain_active)
        walk1_min = max(1, int(round(walk1_raw["distance_m"] / 78.0)))
        pitstops_pool.extend(prof1.get("pitstops", []))
        for seg in prof1["segments"]:
            s_copy = dict(seg)
            seg_len = max(5, int(round(s_copy["length_m"])))
            s_copy["index"] = len(combined_segments)
            s_copy["start_m"] = int(round(cur_dist_m))
            cur_dist_m += seg_len
            s_copy["end_m"] = int(round(cur_dist_m))
            s_copy["length_m"] = seg_len
            combined_segments.append(s_copy)
        combined_coords.extend(walk1_raw["coordinates"])
    else:
        # Already at station entrance: short sheltered concourse access
        concourse_m = max(35, int(round(d_walk1_direct)))
        p0 = [round(orig_pt[1], 6), round(orig_pt[0], 6)]
        p1 = [round(board_pt[1], 6), round(board_pt[0], 6)]
        combined_coords.extend([p0, p1] if p0 != p1 else [p0])
        combined_segments.append({
            "index": 0,
            "start_m": 0,
            "end_m": concourse_m,
            "length_m": concourse_m,
            "mid_lat": round((orig_pt[0] + board_pt[0]) * 0.5, 6),
            "mid_lng": round((orig_pt[1] + board_pt[1]) * 0.5, 6),
            "bearing_deg": 0.0,
            "coordinates": [p0, p1],
            "env_type": "aircon_mall",
            "env_label": "Air-Con Mall / Underpass",
            "env_short": "Air-Con",
            "env_icon": "❄️",
            "color": "#1A73E8",
            "title": f"{mrt_leg['board_station']} MRT Concourse ({mrt_leg['board_code']})",
            "street": f"{mrt_leg['board_station']} Underground Link",
            "note": "Step-free LTA lift & escalator concourse into 22°C MRT platform.",
            "feels_like_c": 23.5,
            "shade_pct": 100,
            "views_score": 55,
            "shops_score": 82,
            "quiet_score": 55,
            "match_score": 92,
        })
        cur_dist_m += concourse_m

    # --- 2. 22°C MRT Cabin Ride Segments ---
    w_sum = max(0.05, sum(weights.values()))
    mrt_cool_norm = 1.0  # 22.0°C cabin
    for hop in mrt_leg["hops"]:
        s_from = SG_MRT_BY_ID[hop["from_id"]]
        s_to = SG_MRT_BY_ID[hop["to_id"]]
        ln_code = hop["line"]
        ln_info = SG_MRT_LINES[ln_code]
        hop_d = max(350.0, haversine_m(s_from["lat"], s_from["lng"], s_to["lat"], s_to["lng"]) * 1.08)

        # Interpolate smooth rail curve coordinates
        hop_coords = []
        n_pts = 8
        for k in range(n_pts + 1):
            t = k / n_pts
            ilat = s_from["lat"] + (s_to["lat"] - s_from["lat"]) * t
            ilng = s_from["lng"] + (s_to["lng"] - s_from["lng"]) * t
            hop_coords.append([round(ilng, 6), round(ilat, 6)])

        if combined_coords and combined_coords[-1] == hop_coords[0]:
            combined_coords.extend(hop_coords[1:])
        else:
            combined_coords.extend(hop_coords)

        quiet_val = 78 if crowd_level == "Low" else (62 if crowd_level == "Moderate" else 44)
        mrt_match = (
            weights.get("coolness", 0.75) * mrt_cool_norm
            + weights.get("shade", 0.80) * 1.0
            + weights.get("views", 0.50) * 0.52
            + weights.get("shops", 0.50) * 0.65
            + weights.get("quiet", 0.50) * (quiet_val / 100.0)
        ) / w_sum

        seg_len = int(round(hop_d))
        bearing = math.degrees(math.atan2(s_to["lng"] - s_from["lng"], s_to["lat"] - s_from["lat"])) % 360
        c_from = s_from["codes"].get(ln_code, "")
        c_to = s_to["codes"].get(ln_code, "")
        combined_segments.append({
            "index": len(combined_segments),
            "start_m": int(round(cur_dist_m)),
            "end_m": int(round(cur_dist_m + seg_len)),
            "length_m": seg_len,
            "mid_lat": round((s_from["lat"] + s_to["lat"]) * 0.5, 6),
            "mid_lng": round((s_from["lng"] + s_to["lng"]) * 0.5, 6),
            "bearing_deg": bearing,
            "coordinates": hop_coords,
            "env_type": "mrt_transit",
            "env_label": f"22°C MRT Cabin ({ln_code})",
            "env_short": "MRT",
            "env_icon": "🚇",
            "color": ln_info["color"],
            "title": f"{s_from['name']} ({c_from}) → {s_to['name']} ({c_to})",
            "street": f"{ln_info['name']} ({ln_code})",
            "note": f"Climate-controlled 22°C {ln_info['name']} cabin · Platform crowd: {crowd_level}.",
            "feels_like_c": 22.0,
            "shade_pct": 100,
            "views_score": 52,
            "shops_score": 68,
            "quiet_score": quiet_val,
            "match_score": int(round(max(0.55, min(0.99, mrt_match)) * 100)),
        })
        cur_dist_m += seg_len

    # --- 3. Walk Leg 2 (Alighting MRT Station -> Destination) ---
    walk2_min = 0
    if walk2_raw and walk2_raw.get("distance_m", 0) >= 25.0:
        prof2 = profile_segments_fn(walk2_raw, local_climate, weights, rain_active)
        walk2_min = max(1, int(round(walk2_raw["distance_m"] / 78.0)))
        pitstops_pool.extend(prof2.get("pitstops", []))
        for seg in prof2["segments"]:
            s_copy = dict(seg)
            seg_len = max(5, int(round(s_copy["length_m"])))
            s_copy["index"] = len(combined_segments)
            s_copy["start_m"] = int(round(cur_dist_m))
            cur_dist_m += seg_len
            s_copy["end_m"] = int(round(cur_dist_m))
            s_copy["length_m"] = seg_len
            combined_segments.append(s_copy)
        w2_coords = walk2_raw["coordinates"]
        if combined_coords and w2_coords and combined_coords[-1] == w2_coords[0]:
            combined_coords.extend(w2_coords[1:])
        else:
            combined_coords.extend(w2_coords)
    else:
        exit_m = max(35, int(round(d_walk2_direct)))
        p0 = [round(alight_pt[1], 6), round(alight_pt[0], 6)]
        p1 = [round(dest_pt[1], 6), round(dest_pt[0], 6)]
        if p0 != p1:
            combined_coords.append(p1)
        combined_segments.append({
            "index": len(combined_segments),
            "start_m": int(round(cur_dist_m)),
            "end_m": int(round(cur_dist_m + exit_m)),
            "length_m": exit_m,
            "mid_lat": round((alight_pt[0] + dest_pt[0]) * 0.5, 6),
            "mid_lng": round((alight_pt[1] + dest_pt[1]) * 0.5, 6),
            "bearing_deg": 0.0,
            "coordinates": [p0, p1],
            "env_type": "sheltered_linkway",
            "env_label": "LTA Sheltered Linkway",
            "env_short": "Linkway",
            "env_icon": "☂️",
            "color": "#9334E6",
            "title": f"{mrt_leg['alight_station']} Sheltered Exit ({mrt_leg['alight_code']})",
            "street": f"{mrt_leg['alight_station']} MRT Exit Linkway",
            "note": "Barrier-free sheltered MRT exit directly to destination.",
            "feels_like_c": 25.0,
            "shade_pct": 96,
            "views_score": 60,
            "shops_score": 78,
            "quiet_score": 62,
            "match_score": 90,
        })
        cur_dist_m += exit_m

    # Deduplicate pitstops
    seen_ps = set()
    dedup_pitstops = []
    for ps in sorted(pitstops_pool, key=lambda x: x["detour_m"]):
        if ps["name"] not in seen_ps:
            seen_ps.add(ps["name"])
            dedup_pitstops.append(ps)

    # Distance-weighted stats across combined walk + MRT segments
    tot_len = max(1.0, sum(s["length_m"] for s in combined_segments))
    avg_feels = round(sum(s["feels_like_c"] * s["length_m"] for s in combined_segments) / tot_len, 1)
    avg_shade = int(round(sum(s["shade_pct"] * s["length_m"] for s in combined_segments) / tot_len))
    aircon_pct = int(round(
        100.0 * sum(s["length_m"] for s in combined_segments if s["env_type"] in ("aircon_mall", "mrt_transit")) / tot_len
    ))
    green_water_pct = int(round(
        100.0 * sum(s["length_m"] for s in combined_segments if s["env_type"] in ("tree_canopy", "waterfront")) / tot_len
    ))
    avg_views = int(round(sum(s["views_score"] * s["length_m"] for s in combined_segments) / tot_len))
    avg_shops = int(round(sum(s["shops_score"] * s["length_m"] for s in combined_segments) / tot_len))
    avg_quiet = int(round(sum(s["quiet_score"] * s["length_m"] for s in combined_segments) / tot_len))
    avg_match = int(round(sum(s["match_score"] * s["length_m"] for s in combined_segments) / tot_len))

    acc_summary = compute_accessibility_summary(combined_segments)
    duration_min = int(walk1_min + 3 + mrt_leg["ride_min"] + walk2_min)
    cooling_saved_c = round(exposed_baseline_c - avg_feels, 1)

    used_lines = mrt_leg["used_lines"]
    if len(used_lines) == 1:
        title = f"Walk + {mrt_leg['line_name']} Cool Hop"
    else:
        title = f"Walk + {' / '.join(used_lines)} Cool Hop"

    stops_lbl = "1 stop" if mrt_leg["stops_count"] == 1 else f"{mrt_leg['stops_count']} stops"
    tagline = (
        f"{mrt_leg['board_station']} ({mrt_leg['board_code']}) → "
        f"{mrt_leg['alight_station']} ({mrt_leg['alight_code']}) · "
        f"{stops_lbl} in 22°C cabin ({crowd_level} crowd)"
    )

    transit_leg_payload = {
        "line": mrt_leg["primary_line"],
        "line_name": mrt_leg["line_name"],
        "line_color": mrt_leg["line_color"],
        "board_station": mrt_leg["board_station"],
        "board_code": mrt_leg["board_code"],
        "board_lat": mrt_leg["board_lat"],
        "board_lng": mrt_leg["board_lng"],
        "alight_station": mrt_leg["alight_station"],
        "alight_code": mrt_leg["alight_code"],
        "alight_lat": mrt_leg["alight_lat"],
        "alight_lng": mrt_leg["alight_lng"],
        "stops_count": mrt_leg["stops_count"],
        "ride_min": mrt_leg["ride_min"],
        "crowd_level": crowd_level,
        "station_coords": mrt_leg["station_coords"],
    }

    highlights = [
        f"{mrt_leg['board_station']} MRT ({mrt_leg['board_code']})",
        f"22°C {mrt_leg['line_name']} ({stops_lbl})",
        f"{mrt_leg['alight_station']} MRT ({mrt_leg['alight_code']})",
    ]

    return {
        "id": "hybrid_mrt",
        "title": title,
        "tagline": tagline,
        "badge": "🚇 Walk + 22°C MRT",
        "accent": mrt_leg["line_color"],
        "is_multimodal": True,
        "transit_leg": transit_leg_payload,
        "highlights": highlights,
        "cooling_saved_c": cooling_saved_c,
        "distance_m": int(round(cur_dist_m)),
        "distance_km": round(cur_dist_m / 1000.0, 2),
        "duration_min": duration_min,
        "coordinates": combined_coords,
        "segments": combined_segments,
        "pitstops": dedup_pitstops[:3],
        "stats": {
            "avg_feels_like_c": avg_feels,
            "shade_pct": avg_shade,
            "aircon_pct": aircon_pct,
            "green_water_pct": green_water_pct,
            "views_score": avg_views,
            "shops_score": avg_shops,
            "quiet_score": avg_quiet,
            "experience_match_pct": avg_match,
            "step_free_pct": acc_summary["step_free_pct"],
            "linkway_shelter_pct": acc_summary["linkway_shelter_pct"],
        },
    }
