"""
Experience-Aware A->B Routing Engine for Singapore (BreezeSG).
Combines:
  - Hybrid Natural-Language + Tactile Slider Intent Parsing (Zero-Key SG NLP + optional Gemini API)
  - Singapore Place Search (Curated SG hubs + Live Photon/OSM SG + optional SLA OneMap Search)
  - Corridor Waypoint Choreography across Air-Con Malls, Five-Foot Ways, Canopy & Waterfronts
  - Live OSRM Foot Geometry + Micro-Segment Sensory Profiling for the Sensory Timeline Bar
"""

import json
import math
import os
import re
import threading
import time
import urllib.parse
import urllib.request
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor

from mcp_gov import compute_feels_like_c, haversine_m
from sg_data import SG_EXPERIENCE_ZONES, SG_PITSTOPS, SG_PLACES
from transport_pedestrian import (
    build_transport_context,
    compute_accessibility_summary,
    find_optimal_mrt_leg,
    plan_hybrid_mrt_route,
)

OSRM_FOOT_BASE = "https://routing.openstreetmap.de/routed-foot/route/v1/foot"
GEMINI_MODEL = "gemini-flash-latest"

_OSRM_CACHE_LOCK = threading.Lock()
_OSRM_LRU_CACHE = OrderedDict()
_OSRM_CACHE_MAX = 256
_GEMINI_INTENT_CACHE = {}
_GEMINI_WP_CACHE = {}
_GEMINI_INFLIGHT = set()


def _are_waypoints_cached(waypoint_sets: list) -> bool:
    now = time.time()
    with _OSRM_CACHE_LOCK:
        for wps in waypoint_sets:
            key = tuple((round(float(lat), 5), round(float(lng), 5)) for lat, lng in wps)
            cached = _OSRM_LRU_CACHE.get(key)
            if cached is None:
                return False
            _, exp_ts = cached
            if exp_ts is not None and now >= exp_ts:
                return False
    return True


ENV_META = {
    "aircon_mall": {
        "label": "Air-Con Mall / Underpass",
        "short": "Air-Con",
        "icon": "❄️",
        "color": "#1A73E8",  # Google Blue
    },
    "tree_canopy": {
        "label": "NParks Tree Canopy",
        "short": "Canopy",
        "icon": "🌳",
        "color": "#1E8E3E",  # Google Green
    },
    "waterfront": {
        "label": "Breezy Waterfront View",
        "short": "Waterfront",
        "icon": "🌊",
        "color": "#039BE5",  # Cyan Blue
    },
    "five_foot_way": {
        "label": "Shophouse Five-Foot Way",
        "short": "Shophouse",
        "icon": "🏛️",
        "color": "#F9AB00",  # Google Amber
    },
    "sheltered_linkway": {
        "label": "LTA Sheltered Linkway",
        "short": "Linkway",
        "icon": "☂️",
        "color": "#9334E6",  # Google Purple
    },
    "urban_street": {
        "label": "Urban Sidewalk (Partial Shade)",
        "short": "Sidewalk",
        "icon": "🏙️",
        "color": "#FA7B17",  # Warm Orange
    },
    "sun_exposed": {
        "label": "Sun-Exposed Crossing",
        "short": "Exposed",
        "icon": "☀️",
        "color": "#EA4335",  # Google Red
    },
    "mrt_transit": {
        "label": "22°C MRT Cabin",
        "short": "MRT",
        "icon": "🚇",
        "color": "#005EC4",  # Downtown Line Blue (overridden per MRT line)
    },
}


# Keyword lexicon for zero-key Singapore experience NLP
INTENT_RULES = [
    (r"\b(air[- ]?con|ac\b|aircon|underground|mall|cold|cool|beat the heat|freezing|chilly|air conditioned|sweat)\b",
     {"coolness": 0.95, "shade": 0.88}, "Air-Con & Heat Relief"),
    (r"\b(shade|shaded|shelter|sheltered|linkway|umbrella|rain|wet|drizzle|thunder|storm|no sun|avoid sun|uv)\b",
     {"shade": 0.96, "coolness": 0.80}, "High Shade & Rain Cover"),
    (r"\b(view|views|scenic|skyline|waterfront|river|bay|sea|sunset|golden hour|photo|panorama|pretty|beautiful)\b",
     {"views": 0.95}, "Scenic & Waterfront Views"),
    (r"\b(tree|trees|green|greenery|park|nature|canopy|botanic|garden|lush|breezy|breeze)\b",
     {"views": 0.85, "shade": 0.82, "quiet": 0.80}, "Lush NParks Canopy"),
    (r"\b(heritage|shophouse|shophouses|cultural|history|historic|peranakan|five[- ]foot|architecture|mural)\b",
     {"views": 0.88, "shops": 0.78, "shade": 0.75}, "Heritage Shophouses"),
    (r"\b(kopi|coffee|cafe|cafes|tea|bakery|hawker|food|eat|snack|kaya|lunch|latte|matcha)\b",
     {"shops": 0.94}, "Kopi, Cafes & Hawker"),
    (r"\b(shop|shops|shopping|boutique|retail|indie|window shop|bookstore|market)\b",
     {"shops": 0.92}, "Boutiques & Retail"),
    (r"\b(quiet|peaceful|calm|zen|tranquil|avoid crowd|less crowd|backlane|serene|relaxing)\b",
     {"quiet": 0.94}, "Quiet & Low-Crowd"),
]


def parse_experience_intent(prompt: str, sliders: dict, gemini_api_key: str = None) -> dict:
    """
    Blends natural-language experience description with user slider weights (0..100).
    Uses Gemini API when configured, with deterministic Singapore-aware NLP out of the box.
    """
    base = {
        "coolness": max(0.0, min(1.0, float(sliders.get("coolness", 75)) / 100.0)),
        "shade": max(0.0, min(1.0, float(sliders.get("shade", 80)) / 100.0)),
        "views": max(0.0, min(1.0, float(sliders.get("views", 65)) / 100.0)),
        "shops": max(0.0, min(1.0, float(sliders.get("shops", 55)) / 100.0)),
        "quiet": max(0.0, min(1.0, float(sliders.get("quiet", 45)) / 100.0)),
    }
    tags = []
    prompt_clean = (prompt or "").strip()

    # Optional Gemini LLM refinement if user provided key in Settings
    llm_used = False
    if prompt_clean and gemini_api_key:
        g_cache_key = (prompt_clean.lower(), gemini_api_key[:12])
        cached_llm = _GEMINI_INTENT_CACHE.get(g_cache_key)
        if cached_llm:
            for k in base:
                if k in cached_llm:
                    base[k] = round(0.35 * base[k] + 0.65 * float(cached_llm[k]), 2)
            tags = list(cached_llm.get("tags", [])[:4])
            llm_used = True
        else:
            try:
                g_url = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent?key={urllib.parse.quote(gemini_api_key)}"
                sys_prompt = (
                    "Extract walking experience weights (0.0 to 1.0) for Singapore pedestrian routing from this request. "
                    "Return ONLY JSON: {\"coolness\":0..1,\"shade\":0..1,\"views\":0..1,\"shops\":0..1,\"quiet\":0..1,\"tags\":[\"short tag\"]}. "
                    f"User request: {prompt_clean}"
                )
                req = urllib.request.Request(
                    g_url,
                    data=json.dumps({
                        "contents": [{"parts": [{"text": sys_prompt}]}],
                        "generationConfig": {
                            "responseMimeType": "application/json",
                            "thinkingConfig": {"thinkingBudget": 0},
                        },
                    }).encode("utf-8"),
                    headers={"Content-Type": "application/json", "User-Agent": "BreezeSG/1.0"},
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=6.0) as r:
                    resp = json.loads(r.read().decode("utf-8"))
                    txt = resp["candidates"][0]["content"]["parts"][0]["text"]
                    parsed = json.loads(txt)
                    if len(_GEMINI_INTENT_CACHE) > 128:
                        _GEMINI_INTENT_CACHE.clear()
                    _GEMINI_INTENT_CACHE[g_cache_key] = parsed
                    for k in base:
                        if k in parsed:
                            base[k] = round(0.35 * base[k] + 0.65 * float(parsed[k]), 2)
                    tags = parsed.get("tags", [])[:4]
                    llm_used = True
            except Exception:
                llm_used = False

    if prompt_clean and not llm_used:
        low = prompt_clean.lower()
        boosts = {}
        for pattern, weights, label in INTENT_RULES:
            if re.search(pattern, low):
                tags.append(label)
                for k, v in weights.items():
                    boosts[k] = max(boosts.get(k, 0.0), v)
        for k, v in boosts.items():
            # Prompt strongly steers any mentioned dimension while keeping unmentioned sliders intact
            base[k] = round(0.28 * base[k] + 0.72 * v, 2)

    if not tags:
        top_dims = sorted(base.items(), key=lambda kv: kv[1], reverse=True)[:2]
        dim_names = {
            "coolness": "Cool Microclimate",
            "shade": "Sheltered Walk",
            "views": "Scenic Vistas",
            "shops": "Kopi & Shops",
            "quiet": "Quiet Lanes",
        }
        tags = [dim_names[k] for k, _ in top_dims]

    return {
        "weights": base,
        "detected_tags": tags,
        "prompt": prompt_clean,
        "parser": "gemini-flash" if llm_used else "sg-sensory-nlp",
    }


def search_places_sg(query: str, mcp_hub, onemap_token: str = None) -> list:
    q = (query or "").strip()
    if not q:
        return SG_PLACES[:10]

    results = []
    seen = set()

    def add_item(item):
        key = (round(item["lat"], 3), round(item["lng"], 3), item["name"].lower()[:18])
        if key not in seen:
            seen.add(key)
            results.append(item)

    # 1. Optional Official SLA OneMap Search if token configured
    if onemap_token:
        for om in mcp_hub.onemap_search_optional(q, onemap_token):
            add_item(om)

    # 2. Instant curated Singapore landmarks & MRT hubs
    ql = q.lower()
    scored_local = []
    for p in SG_PLACES:
        hay = f"{p['name']} {p['area']} {p['subtitle']}".lower()
        if ql in p["name"].lower():
            scored_local.append((2, p))
        elif all(tok in hay for tok in ql.split()):
            scored_local.append((1, p))
    for _, p in sorted(scored_local, key=lambda x: -x[0])[:6]:
        add_item({**p, "source": "sg_curated"})

    # 3. Zero-key Photon OSM geocoder bounded to Singapore
    if len(results) < 7 and len(q) >= 2:
        try:
            params = urllib.parse.urlencode({
                "q": f"{q} Singapore",
                "lat": "1.3000",
                "lon": "103.8500",
                "bbox": "103.60,1.21,104.05,1.48",
                "limit": "6",
            })
            req = urllib.request.Request(
                f"https://photon.komoot.io/api/?{params}",
                headers={"User-Agent": "BreezeSG/1.0"},
            )
            with urllib.request.urlopen(req, timeout=4.0) as r:
                fc = json.loads(r.read().decode("utf-8"))
                for feat in fc.get("features", []):
                    coords = feat.get("geometry", {}).get("coordinates", [])
                    props = feat.get("properties", {})
                    if len(coords) >= 2:
                        lng, lat = float(coords[0]), float(coords[1])
                        if 1.21 <= lat <= 1.48 and 103.60 <= lng <= 104.06:
                            nm = props.get("name") or props.get("street") or q
                            sub_parts = [
                                props.get("street"),
                                props.get("district") or props.get("locality"),
                                props.get("postcode"),
                            ]
                            sub = " · ".join([x for x in sub_parts if x and x != nm]) or "Singapore"
                            add_item({
                                "name": nm,
                                "lat": lat,
                                "lng": lng,
                                "subtitle": sub,
                                "source": "osm_sg",
                            })
        except Exception:
            pass

    return results[:8]


def _fetch_osrm_foot(waypoints: list) -> dict:
    """
    Fetches real walking street/footpath geometry in Singapore via OSRM routed-foot,
    backed by a thread-safe in-memory LRU cache keyed by rounded waypoint coordinates
    so repeated slider tweaks on the same corridor return in <50ms.
    `waypoints` is a list of (lat, lng) tuples.
    """
    cache_key = tuple((round(float(lat), 5), round(float(lng), 5)) for lat, lng in waypoints)
    now = time.time()
    with _OSRM_CACHE_LOCK:
        cached = _OSRM_LRU_CACHE.get(cache_key)
        if cached is not None:
            entry, exp_ts = cached
            if exp_ts is None or now < exp_ts:
                _OSRM_LRU_CACHE.move_to_end(cache_key)
                return dict(entry)
            del _OSRM_LRU_CACHE[cache_key]

    coord_str = ";".join(f"{lng:.6f},{lat:.6f}" for lat, lng in cache_key)
    url = f"{OSRM_FOOT_BASE}/{coord_str}?overview=full&geometries=geojson&steps=true"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "BreezeSG-Routing/1.0"})
        with urllib.request.urlopen(req, timeout=1.45) as r:
            data = json.loads(r.read().decode("utf-8"))
            if data.get("code") == "Ok" and data.get("routes"):
                rt = data["routes"][0]
                steps = []
                for leg in rt.get("legs", []):
                    for st in leg.get("steps", []):
                        nm = st.get("name", "").strip()
                        dist = st.get("distance", 0)
                        if nm and dist > 25 and (not steps or steps[-1]["name"] != nm):
                            steps.append({"name": nm, "distance_m": round(dist)})
                result = {
                    "coordinates": rt["geometry"]["coordinates"],
                    "distance_m": float(rt["distance"]),
                    "duration_s": float(rt["duration"]),
                    "streets": steps,
                    "engine": "osrm_foot_sg",
                }
                with _OSRM_CACHE_LOCK:
                    _OSRM_LRU_CACHE[cache_key] = (result, None)
                    _OSRM_LRU_CACHE.move_to_end(cache_key)
                    while len(_OSRM_LRU_CACHE) > _OSRM_CACHE_MAX:
                        _OSRM_LRU_CACHE.popitem(last=False)
                return dict(result)
    except Exception:
        pass

    # Graceful geometric fallback if external OSRM is temporarily unreachable (short 30s TTL)
    coords = []
    total_dist = 0.0
    for i in range(len(cache_key) - 1):
        lat1, lng1 = cache_key[i]
        lat2, lng2 = cache_key[i + 1]
        seg_d = haversine_m(lat1, lng1, lat2, lng2) * 1.24
        total_dist += seg_d
        n_pts = max(8, int(seg_d / 70))
        for k in range(n_pts):
            t = k / n_pts
            lat = lat1 + (lat2 - lat1) * t
            lng = lng1 + (lng2 - lng1) * t
            coords.append([round(lng, 6), round(lat, 6)])
    coords.append([round(cache_key[-1][1], 6), round(cache_key[-1][0], 6)])
    fallback = {
        "coordinates": coords,
        "distance_m": total_dist,
        "duration_s": total_dist / 1.32,
        "streets": [],
        "engine": "corridor_fallback",
    }
    with _OSRM_CACHE_LOCK:
        _OSRM_LRU_CACHE[cache_key] = (fallback, now + 30.0)
        while len(_OSRM_LRU_CACHE) > _OSRM_CACHE_MAX:
            _OSRM_LRU_CACHE.popitem(last=False)
    return dict(fallback)


def _resample_polyline(coords: list, target_segments: int = 22) -> list:
    """Splits a [lng, lat] LineString into `target_segments` roughly equal-length chunks."""
    if len(coords) < 2:
        return []

    cum = [0.0]
    for i in range(1, len(coords)):
        d = haversine_m(coords[i - 1][1], coords[i - 1][0], coords[i][1], coords[i][0])
        cum.append(cum[-1] + d)
    total = cum[-1]
    if total < 1.0:
        return []

    n_seg = max(10, min(28, int(round(total / 95.0))))
    step = total / n_seg

    def interp_at(dist_target: float):
        if dist_target <= 0:
            return coords[0]
        if dist_target >= total:
            return coords[-1]
        for idx in range(1, len(cum)):
            if cum[idx] >= dist_target:
                span = cum[idx] - cum[idx - 1]
                t = 0.0 if span < 1e-6 else (dist_target - cum[idx - 1]) / span
                lng = coords[idx - 1][0] + (coords[idx][0] - coords[idx - 1][0]) * t
                lat = coords[idx - 1][1] + (coords[idx][1] - coords[idx - 1][1]) * t
                return [round(lng, 6), round(lat, 6)]
        return coords[-1]

    segments = []
    for s in range(n_seg):
        d0 = s * step
        d1 = (s + 1) * step
        p0 = interp_at(d0)
        pm = interp_at((d0 + d1) * 0.5)
        p1 = interp_at(d1)
        # Collect original vertices inside [d0, d1] so curves stay crisp on the map
        sub_coords = [p0]
        for idx, cd in enumerate(cum):
            if d0 < cd < d1:
                sub_coords.append(coords[idx])
        sub_coords.append(p1)
        segments.append({
            "index": s,
            "start_m": round(d0),
            "end_m": round(d1),
            "length_m": round(d1 - d0),
            "mid_lat": pm[1],
            "mid_lng": pm[0],
            "bearing_deg": math.degrees(math.atan2(p1[0] - p0[0], p1[1] - p0[1])) % 360,
            "coordinates": sub_coords,
        })
    return segments


def _find_street_name_at_ratio(streets: list, ratio: float, total_dist: float) -> str:
    if not streets:
        return "Pedestrian Walkway"
    target = ratio * total_dist
    acc = 0.0
    for st in streets:
        acc += st["distance_m"]
        if acc >= target:
            return st["name"]
    return streets[-1]["name"]


def _profile_route_segments(raw_route: dict, local_climate: dict, weights: dict, rain_active: bool) -> dict:
    """
    Evaluates every micro-segment along the route against Singapore Experience Zones,
    street orientation / urban canyon shade, and live NEA micro-climate readings.
    """
    coords = raw_route["coordinates"]
    total_dist = raw_route["distance_m"]
    chunks = _resample_polyline(coords)

    air_temp = local_climate["air_temp_c"]
    rh = local_climate["humidity_pct"]
    wind_ms = local_climate["wind_ms"]
    uv = local_climate["uv_index"]

    enriched_segments = []
    for ch in chunks:
        lat, lng = ch["mid_lat"], ch["mid_lng"]
        ratio = ((ch["start_m"] + ch["end_m"]) * 0.5) / max(1.0, total_dist)
        street_nm = _find_street_name_at_ratio(raw_route["streets"], ratio, total_dist)
        street_low = street_nm.lower()

        # Check intersection with curated Singapore Experience Zones
        best_zone = None
        best_influence = 0.0
        for z in SG_EXPERIENCE_ZONES:
            d = haversine_m(lat, lng, z["lat"], z["lng"])
            if d <= z["radius_m"] * 1.12:
                inf = max(0.25, 1.0 - (d / (z["radius_m"] * 1.25)))
                if inf > best_influence:
                    best_influence = inf
                    best_zone = z

        if best_zone:
            env_type = best_zone["env_type"]
            shade = min(0.99, best_zone["shade"] * (0.82 + 0.18 * best_influence))
            if env_type == "aircon_mall":
                feels_c = round(23.5 + (1.0 - best_influence) * 2.2, 1)
            else:
                breeze_boost = 1.4 if env_type == "waterfront" else (0.7 if env_type == "tree_canopy" else 0.0)
                feels_c = compute_feels_like_c(air_temp, rh, wind_ms + breeze_boost, uv, shade)
                feels_c = round(feels_c + best_zone["temp_delta"] * 0.28, 1)
            views = round(best_zone["views"] * 100)
            shops = round(best_zone["shops"] * 100)
            quiet = round(best_zone["quiet"] * 100)
            title = best_zone["name"]
            note = best_zone["note"]
        else:
            # Infer Singapore street characteristics from OSM street naming + solar bearing
            # North-South streets in SG get stronger building-canyon shadow in morning/afternoon than wide roads
            ns_alignment = abs(math.cos(math.radians(ch["bearing_deg"])))
            if any(k in street_low for k in ["underpass", "link", "mall", "concourse", "tunnel", "exchange"]):
                env_type = "aircon_mall"
                shade = 0.94
                feels_c = 24.0
                views, shops, quiet = 45, 86, 48
                title = f"{street_nm} (Underground Link)"
                note = "Climate-sheltered subterranean pedestrian linkway."
            elif any(k in street_low for k in ["park", "garden", "green", "trail", "canning", "promenade"]):
                env_type = "tree_canopy"
                shade = 0.85
                feels_c = round(compute_feels_like_c(air_temp, rh, wind_ms + 0.9, uv, shade) - 0.8, 1)
                views, shops, quiet = 86, 35, 85
                title = street_nm
                note = "Tree-lined green corridor with natural evapotranspiration cooling."
            elif any(k in street_low for k in ["quay", "waterfront", "bridge", "marina", "river", "esplanade", "boardwalk"]):
                env_type = "waterfront"
                shade = 0.62
                feels_c = compute_feels_like_c(air_temp, rh, wind_ms + 1.5, uv, shade)
                views, shops, quiet = 92, 65, 72
                title = street_nm
                note = "Open water breeze & scenic Singapore vista."
            elif any(k in street_low for k in ["lane", "lorong", "terrace", "street", "tras", "amoy", "arab", "haji", "pagoda"]):
                env_type = "five_foot_way"
                shade = round(0.72 + 0.10 * ns_alignment, 2)
                feels_c = compute_feels_like_c(air_temp, rh, wind_ms, uv, shade)
                views, shops, quiet = 74, 78, 68
                title = f"{street_nm} Five-Foot Way"
                note = "Shaded shophouse verandah & street-level shopfronts."
            elif ns_alignment > 0.62:
                env_type = "sheltered_linkway"
                shade = 0.84
                feels_c = compute_feels_like_c(air_temp, rh, wind_ms, uv, shade)
                views, shops, quiet = 58, 62, 60
                title = f"{street_nm} Covered Walkway"
                note = "Building-shadowed sidewalk & transit linkway."
            elif uv >= 6 and ns_alignment < 0.32:
                env_type = "sun_exposed"
                shade = 0.16
                feels_c = compute_feels_like_c(air_temp, rh, wind_ms, uv, shade)
                views, shops, quiet = 50, 42, 48
                title = f"{street_nm} Crossing"
                note = "Open sky exposure — brief warm street crossing."
            else:
                env_type = "urban_street"
                shade = 0.48
                feels_c = compute_feels_like_c(air_temp, rh, wind_ms, uv, shade)
                views, shops, quiet = 56, 58, 54
                title = street_nm
                note = "Standard Singapore urban pedestrian walkway."

        meta = ENV_META[env_type]
        cool_norm = max(0.0, min(1.0, (36.2 - feels_c) / 12.6))
        rain_penalty = (0.28 * (1.0 - shade)) if rain_active else 0.0
        w_sum = sum(weights.values())
        if w_sum < 0.05:
            eff_w = {"coolness": 0.2, "shade": 0.2, "views": 0.2, "shops": 0.2, "quiet": 0.2}
            w_sum = 1.0
        else:
            eff_w = weights
        seg_match = (
            eff_w["coolness"] * cool_norm
            + eff_w["shade"] * shade
            + eff_w["views"] * (views / 100.0)
            + eff_w["shops"] * (shops / 100.0)
            + eff_w["quiet"] * (quiet / 100.0)
        ) / w_sum - rain_penalty

        enriched_segments.append({
            **ch,
            "env_type": env_type,
            "env_label": meta["label"],
            "env_short": meta["short"],
            "env_icon": meta["icon"],
            "color": meta["color"],
            "title": title,
            "street": street_nm,
            "note": note,
            "feels_like_c": round(feels_c, 1),
            "shade_pct": int(round(shade * 100)),
            "views_score": int(views),
            "shops_score": int(shops),
            "quiet_score": int(quiet),
            "match_score": int(round(max(0.15, min(0.99, seg_match)) * 100)),
        })

    # Aggregate route-level sensory metrics
    n = max(1, len(enriched_segments))
    avg_feels = round(sum(s["feels_like_c"] for s in enriched_segments) / n, 1)
    avg_shade = int(round(sum(s["shade_pct"] for s in enriched_segments) / n))
    aircon_pct = int(round(100.0 * sum(1 for s in enriched_segments if s["env_type"] == "aircon_mall") / n))
    canopy_water_pct = int(round(100.0 * sum(1 for s in enriched_segments if s["env_type"] in ("tree_canopy", "waterfront")) / n))
    avg_views = int(round(sum(s["views_score"] for s in enriched_segments) / n))
    avg_shops = int(round(sum(s["shops_score"] for s in enriched_segments) / n))
    avg_quiet = int(round(sum(s["quiet_score"] for s in enriched_segments) / n))
    avg_match = int(round(sum(s["match_score"] for s in enriched_segments) / n))

    # Discover inline pitstops within 240m of this route
    nearby_stops = []
    for p in SG_PITSTOPS:
        min_d = min(
            haversine_m(p["lat"], p["lng"], c[1], c[0])
            for c in coords[:: max(1, len(coords) // 35)]
        )
        if min_d <= 240:
            nearby_stops.append({
                "name": p["name"],
                "type": p["type"],
                "lat": p["lat"],
                "lng": p["lng"],
                "tag": p["tag"],
                "detour_m": int(round(min_d)),
                "detour_min": max(1, int(round((min_d * 2) / 78.0))),
            })
    nearby_stops.sort(key=lambda x: x["detour_m"])

    acc_summary = compute_accessibility_summary(enriched_segments)

    return {
        "distance_m": int(round(total_dist)),
        "distance_km": round(total_dist / 1000.0, 2),
        "duration_min": max(2, int(round(total_dist / 78.0))),
        "coordinates": coords,
        "segments": enriched_segments,
        "pitstops": nearby_stops[:3],
        "stats": {
            "avg_feels_like_c": avg_feels,
            "shade_pct": avg_shade,
            "aircon_pct": aircon_pct,
            "green_water_pct": canopy_water_pct,
            "views_score": avg_views,
            "shops_score": avg_shops,
            "quiet_score": avg_quiet,
            "experience_match_pct": avg_match,
            "step_free_pct": acc_summary["step_free_pct"],
            "linkway_shelter_pct": acc_summary["linkway_shelter_pct"],
        },
    }


def _synthesize_lateral_waypoints(orig: tuple, dest: tuple, slot_idx: int) -> list:
    """Generates deterministic, mutually distinct lateral corridor offsets when curated zones are exhausted."""
    dlat = dest[0] - orig[0]
    dlng = dest[1] - orig[1]
    span = math.hypot(dlat, dlng)
    if span < 1e-5:
        dlat, dlng, span = 0.0018, 0.0018, math.hypot(0.0018, 0.0018)
    # Cap lateral deflection in degrees (~111m per 0.001 deg) so long walks don't bend too far
    perp_lat = -dlng / span
    perp_lng = dlat / span
    deflect_deg = min(0.0038, max(0.00075, span * 0.20))

    if slot_idx % 3 == 0:
        along = 0.24 if slot_idx >= 3 else 0.48
        return [(
            round(orig[0] + dlat * along + perp_lat * deflect_deg, 5),
            round(orig[1] + dlng * along + perp_lng * deflect_deg, 5),
        )]
    if slot_idx % 3 == 1:
        along = 0.76 if slot_idx >= 3 else 0.52
        return [(
            round(orig[0] + dlat * along - perp_lat * deflect_deg, 5),
            round(orig[1] + dlng * along - perp_lng * deflect_deg, 5),
        )]
    # Third distinct corridor: shallow two-point arc on opposite third-points
    return [
        (
            round(orig[0] + dlat * 0.34 + perp_lat * (deflect_deg * 0.65), 5),
            round(orig[1] + dlng * 0.34 + perp_lng * (deflect_deg * 0.65), 5),
        ),
        (
            round(orig[0] + dlat * 0.68 - perp_lat * (deflect_deg * 0.65), 5),
            round(orig[1] + dlng * 0.68 - perp_lng * (deflect_deg * 0.65), 5),
        ),
    ]


def _select_corridor_waypoints(orig: tuple, dest: tuple, profile_weights: dict, used_zone_ids: set) -> list:
    """
    Finds 1-2 optimal Singapore Experience Zones inside the A->B ellipse so the walking route
    physically bends through desired micro-environments without excessive detour, guaranteeing
    each route receives genuinely distinct intermediate waypoints.
    """
    direct_d = haversine_m(orig[0], orig[1], dest[0], dest[1])
    slot_idx = sum(1 for x in used_zone_ids if isinstance(x, str) and x.startswith("wp_seq:"))
    used_seqs = {x for x in used_zone_ids if isinstance(x, str) and x.startswith("wp_seq:")}

    if direct_d < 35:
        wps = _synthesize_lateral_waypoints(orig, dest, slot_idx)
        used_zone_ids.add(f"wp_seq:{wps}")
        return wps

    min_end_d = min(85.0, max(25.0, direct_d * 0.16))
    tight_max_d = max(direct_d * 1.46, direct_d + 460.0)
    wide_max_d = max(direct_d * 1.60, direct_d + 600.0)
    w_sum = max(0.05, sum(profile_weights.values()))

    def score_candidates(limit_d: float):
        found = []
        for z in SG_EXPERIENCE_ZONES:
            d1 = haversine_m(orig[0], orig[1], z["lat"], z["lng"])
            d2 = haversine_m(z["lat"], z["lng"], dest[0], dest[1])
            if d1 < min_end_d or d2 < min_end_d:
                continue
            if (d1 + d2) <= limit_d:
                detour_penalty = ((d1 + d2) - direct_d) / max(380.0, direct_d)
                affinity = (
                    profile_weights["coolness"] * z["coolness"]
                    + profile_weights["shade"] * z["shade"]
                    + profile_weights["views"] * z["views"]
                    + profile_weights["shops"] * z["shops"]
                    + profile_weights["quiet"] * z["quiet"]
                ) / w_sum
                novelty_bonus = 0.0 if z["id"] in used_zone_ids else 0.22
                score = affinity + novelty_bonus - 0.30 * detour_penalty
                progress = d1 / max(1.0, d1 + d2)
                found.append((score, progress, z))
        found.sort(key=lambda x: -x[0])
        return found

    candidates = score_candidates(tight_max_d)
    unused_candidates = [c for c in candidates if c[2]["id"] not in used_zone_ids]
    if not unused_candidates:
        candidates = score_candidates(wide_max_d)
        unused_candidates = [c for c in candidates if c[2]["id"] not in used_zone_ids]

    if unused_candidates:
        chosen = [unused_candidates[0]]
        if direct_d > 1050 and len(candidates) > 1:
            first_prog = chosen[0][1]
            first_z = chosen[0][2]
            # Prefer unused second zones first, then any harmonious zone forming a unique pair
            ordered_seconds = unused_candidates[1:] + [c for c in candidates if c[2]["id"] != first_z["id"] and c not in unused_candidates[1:]]
            for sc, prog, z in ordered_seconds:
                if abs(prog - first_prog) > 0.22 and haversine_m(first_z["lat"], first_z["lng"], z["lat"], z["lng"]) > 310:
                    leg_sum = (
                        haversine_m(orig[0], orig[1], first_z["lat"], first_z["lng"])
                        + haversine_m(first_z["lat"], first_z["lng"], z["lat"], z["lng"])
                        + haversine_m(z["lat"], z["lng"], dest[0], dest[1])
                    ) if prog > first_prog else (
                        haversine_m(orig[0], orig[1], z["lat"], z["lng"])
                        + haversine_m(z["lat"], z["lng"], first_z["lat"], first_z["lng"])
                        + haversine_m(first_z["lat"], first_z["lng"], dest[0], dest[1])
                    )
                    if leg_sum <= tight_max_d * 1.10:
                        chosen.append((sc, prog, z))
                        break

        chosen.sort(key=lambda x: x[1])
        wps = [(round(z["lat"], 5), round(z["lng"], 5)) for _, _, z in chosen]
        seq_key = f"wp_seq:{wps}"
        if seq_key not in used_seqs:
            for _, _, z in chosen:
                used_zone_ids.add(z["id"])
            used_zone_ids.add(seq_key)
            return wps

    # Secondary anchor pool: curated SG_PLACES & SG_PITSTOPS inside the corridor ellipse
    poi_candidates = []
    cat_profiles = {
        "transit_mall": {"coolness": 0.94, "shade": 0.94, "views": 0.50, "shops": 0.92, "quiet": 0.45},
        "transit": {"coolness": 0.86, "shade": 0.88, "views": 0.45, "shops": 0.78, "quiet": 0.45},
        "park": {"coolness": 0.78, "shade": 0.88, "views": 0.92, "shops": 0.30, "quiet": 0.94},
        "park_view": {"coolness": 0.75, "shade": 0.78, "views": 0.96, "shops": 0.42, "quiet": 0.86},
        "waterfront": {"coolness": 0.74, "shade": 0.66, "views": 0.96, "shops": 0.68, "quiet": 0.74},
        "viewpoint": {"coolness": 0.68, "shade": 0.58, "views": 0.98, "shops": 0.50, "quiet": 0.76},
        "landmark_view": {"coolness": 0.72, "shade": 0.72, "views": 0.95, "shops": 0.65, "quiet": 0.68},
        "heritage": {"coolness": 0.66, "shade": 0.78, "views": 0.90, "shops": 0.86, "quiet": 0.72},
        "shops_heritage": {"coolness": 0.68, "shade": 0.78, "views": 0.86, "shops": 0.94, "quiet": 0.64},
        "hawker": {"coolness": 0.62, "shade": 0.82, "views": 0.72, "shops": 0.92, "quiet": 0.52},
        "hawker_shops": {"coolness": 0.66, "shade": 0.84, "views": 0.72, "shops": 0.94, "quiet": 0.48},
        "hawker_heritage": {"coolness": 0.65, "shade": 0.80, "views": 0.86, "shops": 0.92, "quiet": 0.50},
    }
    for p in SG_PLACES:
        pid = f"place:{p['name']}"
        if pid in used_zone_ids:
            continue
        d1 = haversine_m(orig[0], orig[1], p["lat"], p["lng"])
        d2 = haversine_m(p["lat"], p["lng"], dest[0], dest[1])
        if d1 >= min_end_d and d2 >= min_end_d and (d1 + d2) <= wide_max_d:
            prof = cat_profiles.get(p.get("category", ""), {"coolness": 0.65, "shade": 0.70, "views": 0.75, "shops": 0.75, "quiet": 0.65})
            aff = sum(profile_weights[k] * prof[k] for k in profile_weights) / w_sum
            detour_p = ((d1 + d2) - direct_d) / max(380.0, direct_d)
            poi_candidates.append((aff - 0.32 * detour_p, pid, (round(p["lat"], 5), round(p["lng"], 5))))

    for ps in SG_PITSTOPS:
        pid = f"pitstop:{ps['name']}"
        if pid in used_zone_ids:
            continue
        d1 = haversine_m(orig[0], orig[1], ps["lat"], ps["lng"])
        d2 = haversine_m(ps["lat"], ps["lng"], dest[0], dest[1])
        if d1 >= min_end_d and d2 >= min_end_d and (d1 + d2) <= wide_max_d:
            is_view = ps.get("vibe") == "views"
            prof = (
                {"coolness": 0.70, "shade": 0.68, "views": 0.96, "shops": 0.55, "quiet": 0.78}
                if is_view
                else {"coolness": 0.72, "shade": 0.82, "views": 0.76, "shops": 0.95, "quiet": 0.62}
            )
            aff = sum(profile_weights[k] * prof[k] for k in profile_weights) / w_sum
            detour_p = ((d1 + d2) - direct_d) / max(380.0, direct_d)
            poi_candidates.append((aff - 0.32 * detour_p, pid, (round(ps["lat"], 5), round(ps["lng"], 5))))

    poi_candidates.sort(key=lambda x: -x[0])
    for _, pid, wp in poi_candidates:
        wps = [wp]
        seq_key = f"wp_seq:{wps}"
        if seq_key not in used_seqs:
            used_zone_ids.add(pid)
            used_zone_ids.add(seq_key)
            return wps

    # Guaranteed unique lateral street corridor synthesis
    for attempt in range(slot_idx, slot_idx + 6):
        wps = _synthesize_lateral_waypoints(orig, dest, attempt)
        seq_key = f"wp_seq:{wps}"
        if seq_key not in used_seqs:
            used_zone_ids.add(seq_key)
            return wps

    wps = _synthesize_lateral_waypoints(orig, dest, slot_idx)
    used_zone_ids.add(f"wp_seq:{wps}")
    return wps


def plan_experience_routes(
    origin: dict,
    destination: dict,
    prompt: str,
    sliders: dict,
    mcp_hub,
    gemini_api_key: str = None,
    weather_override: str = None,
    travel_mode: str = "multimodal",
    lta_account_key: str = None,
    use_gemini: bool = True,
) -> dict:
    """
    Computes 3 distinct experience-choreographed Singapore walking/multimodal routes + live NEA weather & LTA taxi/transit context.
    """
    gemini_api_key = ((gemini_api_key or os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or "").strip() or None) if use_gemini else None
    mode_norm = (travel_mode or "multimodal").strip().lower()
    if mode_norm not in ("multimodal", "walk", "transit"):
        mode_norm = "multimodal"

    orig_pt = (float(origin["lat"]), float(origin["lng"]))
    dest_pt = (float(destination["lat"]), float(destination["lng"]))
    direct_d = haversine_m(orig_pt[0], orig_pt[1], dest_pt[0], dest_pt[1])

    # Pre-solve optimal 6-line MRT leg & deterministic corridor waypoints in <1ms
    # so ALL network I/O (NEA, MCP, LTA Taxis, OSRM foot legs, and Gemini) fires in one parallel wave
    mrt_leg = find_optimal_mrt_leg(orig_pt, dest_pt) if (mode_norm != "walk" and direct_d > 550.0) else None
    intent = parse_experience_intent(prompt, sliders, gemini_api_key=None)
    user_w = dict(intent["weights"])

    used_zones = set()
    wp_custom = _select_corridor_waypoints(orig_pt, dest_pt, user_w, used_zones)
    cool_w = {"coolness": 0.98, "shade": 0.98, "views": 0.25, "shops": 0.65, "quiet": 0.40}
    wp_cool = _select_corridor_waypoints(orig_pt, dest_pt, cool_w, used_zones)
    scenic_w = {"coolness": 0.45, "shade": 0.60, "views": 0.99, "shops": 0.78, "quiet": 0.85}
    wp_scenic = _select_corridor_waypoints(orig_pt, dest_pt, scenic_w, used_zones)

    limit_d = max(direct_d * 1.50, direct_d + 500.0)
    cand_zones = [
        {
            "id": z["id"],
            "name": z["name"],
            "env": z["env_type"],
            "detour_m": int(round((haversine_m(orig_pt[0], orig_pt[1], z["lat"], z["lng"]) + haversine_m(z["lat"], z["lng"], dest_pt[0], dest_pt[1])) - direct_d)),
            "shade": z["shade"],
            "coolness": z["coolness"],
            "views": z["views"],
            "shops": z["shops"],
        }
        for z in SG_EXPERIENCE_ZONES
        if (haversine_m(orig_pt[0], orig_pt[1], z["lat"], z["lng"]) + haversine_m(z["lat"], z["lng"], dest_pt[0], dest_pt[1])) <= limit_d
    ][:8]

    # Sample warm NEA climate & LTA MRT/taxi summary (<0.1ms when poller/cache is warm)
    # so Gemini reasons directly over LIVE Singapore Gov MCP telemetry
    warm_wm = getattr(mcp_hub, "_weather_cache", None) or mcp_hub.get_live_weather_matrix()
    live_snap = mcp_hub.sample_local_climate((orig_pt[0] + dest_pt[0]) * 0.5, (orig_pt[1] + dest_pt[1]) * 0.5, warm_wm)
    weather_ctx_str = (
        f"Simulated {weather_override}"
        if weather_override
        else f"NEA {live_snap['temp_station']}: {live_snap['air_temp_c']}C, RH {int(live_snap['humidity_pct'])}%, UV {int(live_snap['uv_index'])}, Rain {live_snap['rain_mm']}mm, {live_snap['forecast_2hr']}"
    )
    mrt_ctx_str = (
        f"MRT option: {mrt_leg['line_name']} ({mrt_leg['board_code']}->{mrt_leg['alight_code']}, {mrt_leg['stops_count']} stops, {mrt_leg['ride_min']}m)"
        if mrt_leg else "Walk-only corridor"
    )

    wp_cache_key = (
        round(orig_pt[0], 4), round(orig_pt[1], 4),
        round(dest_pt[0], 4), round(dest_pt[1], 4),
        (prompt or "").strip().lower(),
        tuple(round(user_w[k], 1) for k in ("coolness", "shade", "views", "shops", "quiet")),
        weather_override or f"{round(live_snap['air_temp_c'], 0)}-{live_snap['rain_mm']>0.2}",
    )

    def _run_gemini_planner():
        if not gemini_api_key or not cand_zones:
            return None
        cached_entry = _GEMINI_WP_CACHE.get(wp_cache_key)
        if cached_entry is not None:
            return cached_entry
        with _OSRM_CACHE_LOCK:
            if wp_cache_key in _GEMINI_INFLIGHT:
                return None
            _GEMINI_INFLIGHT.add(wp_cache_key)
        t_llm = time.time()
        try:
            g_url = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent?key={urllib.parse.quote(gemini_api_key)}"
            wp_prompt = (
                "You are BreezeSG's Spatial Corridor Planner for Singapore. Using the live NEA weather & LTA transit context, "
                "extract refined walking weights (0..1), pick 1-2 ordered zone_ids from Candidates, and write 2 crisp sentences "
                "citing the live weather/transit tradeoff vs detour. "
                "Return ONLY JSON: {\"coolness\":0.8,\"shade\":0.9,\"views\":0.7,\"shops\":0.7,\"quiet\":0.5,\"tags\":[\"tag\"],\"zone_ids\":[\"id1\"],\"reasoning\":\"2 crisp sentences\"}. "
                f"Origin: {origin.get('name')} -> Dest: {destination.get('name')} | Live Gov Data: {weather_ctx_str} | {mrt_ctx_str} | "
                f"Request: {prompt or 'Balanced cool shaded walk'} | Base weights: {json.dumps(user_w)} | Candidates: {json.dumps(cand_zones)}"
            )
            req = urllib.request.Request(
                g_url,
                data=json.dumps({
                    "contents": [{"parts": [{"text": wp_prompt}]}],
                    "generationConfig": {
                        "responseMimeType": "application/json",
                        "thinkingConfig": {"thinkingBudget": 0},
                    },
                }).encode("utf-8"),
                headers={"Content-Type": "application/json", "User-Agent": "BreezeSG/1.0"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=4.5) as r:
                resp = json.loads(r.read().decode("utf-8"))
                llm_choice = json.loads(resp["candidates"][0]["content"]["parts"][0]["text"])
            if len(_GEMINI_WP_CACHE) > 128:
                _GEMINI_WP_CACHE.clear()
            _GEMINI_WP_CACHE[wp_cache_key] = llm_choice
            picked_ids = llm_choice.get("zone_ids") or [cand_zones[0]["id"]]
            mcp_hub._record_trace(
                "gemini-flash-latest",
                "LLM-Planner",
                ",".join(picked_ids[:2]),
                int((time.time() - t_llm) * 1000),
                True,
                "Selected anchor corridors & tradeoff",
            )
            return llm_choice
        except Exception as exc:
            mcp_hub._record_trace(
                "gemini-flash-latest",
                "LLM-Planner",
                "fallback",
                int((time.time() - t_llm) * 1000),
                False,
                str(exc)[:80],
            )
            return None
        finally:
            with _OSRM_CACHE_LOCK:
                _GEMINI_INFLIGHT.discard(wp_cache_key)

    route_specs = [
        {
            "id": "custom_match",
            "title": "Curated Experience Match",
            "tagline": "Tailored to your prompt & sensory sliders",
            "badge": "Best Vibe Match",
            "accent": "#1A73E8",
            "waypoints": [orig_pt, *wp_custom, dest_pt],
            "eval_weights": user_w,
        },
        {
            "id": "cool_sheltered",
            "title": "Cool Corridor & Linkway Shield",
            "tagline": "Maximises 23°C air-con malls, underpasses & LTA linkways",
            "badge": "Coolest & Rain-Safe",
            "accent": "#9334E6",
            "waypoints": [orig_pt, *wp_cool, dest_pt],
            "eval_weights": user_w,
        },
        {
            "id": "scenic_heritage",
            "title": "Canopy, Heritage & Waterfront Stroll",
            "tagline": "Prioritises shophouse five-foot ways, trees & skyline views",
            "badge": "Most Scenic",
            "accent": "#1E8E3E",
            "waypoints": [orig_pt, *wp_scenic, dest_pt],
            "eval_weights": user_w,
        },
    ]

    t_plan_start = time.time()
    bg_pool = ThreadPoolExecutor(max_workers=12)
    try:
        f_weather = bg_pool.submit(mcp_hub.get_live_weather_matrix)
        f_mcp = bg_pool.submit(mcp_hub.bootstrap_singapore_mcp)
        f_transport = bg_pool.submit(
            build_transport_context,
            orig_pt,
            dest_pt,
            mcp_hub,
            lta_account_key,
            mrt_leg["primary_line"] if mrt_leg else "DTL",
            mrt_leg["board_code"] if mrt_leg else None,
            mrt_leg["board_id"] if mrt_leg else None,
        )
        f_spec_osrm = [bg_pool.submit(_fetch_osrm_foot, sp["waypoints"]) for sp in route_specs]
        f_direct_osrm = bg_pool.submit(_fetch_osrm_foot, [orig_pt, dest_pt])
        f_mrt_walk1 = None
        f_mrt_walk2 = None
        if mrt_leg:
            b_pt = (mrt_leg["board_lat"], mrt_leg["board_lng"])
            a_pt = (mrt_leg["alight_lat"], mrt_leg["alight_lng"])
            if haversine_m(orig_pt[0], orig_pt[1], b_pt[0], b_pt[1]) >= 25.0:
                f_mrt_walk1 = bg_pool.submit(_fetch_osrm_foot, [orig_pt, b_pt])
            if haversine_m(a_pt[0], a_pt[1], dest_pt[0], dest_pt[1]) >= 25.0:
                f_mrt_walk2 = bg_pool.submit(_fetch_osrm_foot, [a_pt, dest_pt])
        f_gemini = bg_pool.submit(_run_gemini_planner)

        weather_matrix = f_weather.result()
        mcp_catalog = f_mcp.result()
        raw_transport_ctx = f_transport.result()
        raw_routes = [f.result() for f in f_spec_osrm] + [f_direct_osrm.result()]
        mrt_walk1_raw = f_mrt_walk1.result() if f_mrt_walk1 is not None else None
        mrt_walk2_raw = f_mrt_walk2.result() if f_mrt_walk2 is not None else None

        llm_wp = None
        cached_llm_now = _GEMINI_WP_CACHE.get(wp_cache_key)
        if cached_llm_now is not None:
            llm_res = cached_llm_now
        elif not use_gemini:
            llm_res = None
        else:
            try:
                rem_s = max(0.01, 5.5 - (time.time() - t_plan_start))
                llm_res = f_gemini.result(timeout=rem_s)
            except Exception:
                llm_res = None
        if llm_res:
            if prompt and prompt.strip():
                for k in user_w:
                    if k in llm_res:
                        user_w[k] = round(0.35 * user_w[k] + 0.65 * float(llm_res[k]), 2)
                intent["weights"] = user_w
                if llm_res.get("tags"):
                    intent["detected_tags"] = list(llm_res["tags"][:4])
                intent["parser"] = "gemini-flash"
            # If Gemini selected specific Singapore anchor zones, snap custom_match to them!
            z_map = {z["id"]: z for z in SG_EXPERIENCE_ZONES}
            picked_zones = [z_map[zid] for zid in (llm_res.get("zone_ids") or [])[:2] if zid in z_map]
            if picked_zones:
                picked_zones.sort(key=lambda z: haversine_m(orig_pt[0], orig_pt[1], z["lat"], z["lng"]))
                llm_wps = [(round(pz["lat"], 5), round(pz["lng"], 5)) for pz in picked_zones]
                if llm_wps != wp_custom:
                    wp_custom = llm_wps
                    route_specs[0]["waypoints"] = [orig_pt, *wp_custom, dest_pt]
                    raw_routes[0] = _fetch_osrm_foot(route_specs[0]["waypoints"])
            llm_wp = (wp_custom, llm_res.get("reasoning", ""))
    finally:
        bg_pool.shutdown(wait=False)

    mid_lat = (origin["lat"] + destination["lat"]) * 0.5
    mid_lng = (origin["lng"] + destination["lng"]) * 0.5
    local_climate = mcp_hub.sample_local_climate(mid_lat, mid_lng, weather_matrix)

    # Optional weather scenario simulator override (Live NEA vs Midday Scorcher vs Tropical Downpour)
    if weather_override == "scorcher":
        local_climate["air_temp_c"] = 33.4
        local_climate["humidity_pct"] = 74
        local_climate["uv_index"] = 11.0
        local_climate["rain_mm"] = 0.0
        local_climate["forecast_2hr"] = "Hot & High UV (Simulated 1:30 PM)"
        local_climate["exposed_feels_like_c"] = compute_feels_like_c(33.4, 74, local_climate["wind_ms"], 11.0, 0.1)
        local_climate["shaded_feels_like_c"] = compute_feels_like_c(33.4, 74, local_climate["wind_ms"], 11.0, 0.85)
    elif weather_override == "downpour":
        local_climate["air_temp_c"] = 26.8
        local_climate["humidity_pct"] = 92
        local_climate["uv_index"] = 2.0
        local_climate["rain_mm"] = 14.5
        local_climate["forecast_2hr"] = "Thundery Showers (Simulated Monsoon)"
        local_climate["exposed_feels_like_c"] = compute_feels_like_c(26.8, 92, local_climate["wind_ms"], 2.0, 0.1)
        local_climate["shaded_feels_like_c"] = compute_feels_like_c(26.8, 92, local_climate["wind_ms"], 2.0, 0.85)
    elif weather_override == "evening":
        local_climate["air_temp_c"] = 28.2
        local_climate["humidity_pct"] = 79
        local_climate["uv_index"] = 0.0
        local_climate["rain_mm"] = 0.0
        local_climate["forecast_2hr"] = "Fair & Breezy Night (Simulated 8:00 PM)"
        local_climate["exposed_feels_like_c"] = compute_feels_like_c(28.2, 79, local_climate["wind_ms"] + 0.6, 0.0, 0.5)
        local_climate["shaded_feels_like_c"] = compute_feels_like_c(28.2, 79, local_climate["wind_ms"] + 0.6, 0.0, 0.85)

    rain_active = local_climate["rain_mm"] > 0.3 or "shower" in local_climate["forecast_2hr"].lower() or "rain" in local_climate["forecast_2hr"].lower()

    # Guarantee no two experience routes ever share identical OSRM street coordinate lists
    seen_coord_sigs = set()
    for idx in range(3):
        sig = tuple((round(c[0], 5), round(c[1], 5)) for c in raw_routes[idx]["coordinates"])
        if sig in seen_coord_sigs:
            for retry_k in range(1, 5):
                alt_wps = _synthesize_lateral_waypoints(orig_pt, dest_pt, idx + retry_k * 2)
                alt_raw = _fetch_osrm_foot([orig_pt, *alt_wps, dest_pt])
                alt_sig = tuple((round(c[0], 5), round(c[1], 5)) for c in alt_raw["coordinates"])
                if alt_sig not in seen_coord_sigs:
                    raw_routes[idx] = alt_raw
                    route_specs[idx]["waypoints"] = [orig_pt, *alt_wps, dest_pt]
                    sig = alt_sig
                    break
        seen_coord_sigs.add(sig)

    baseline_profile = _profile_route_segments(raw_routes[-1], local_climate, user_w, rain_active)
    exposed_baseline_c = max(
        local_climate["exposed_feels_like_c"],
        baseline_profile["stats"]["avg_feels_like_c"] + 1.2,
    )

    built_routes = []
    for sp, raw in zip(route_specs, raw_routes[:3]):
        prof = _profile_route_segments(raw, local_climate, sp["eval_weights"], rain_active)
        cooling_saved_c = round(exposed_baseline_c - prof["stats"]["avg_feels_like_c"], 1)

        # Build concise human-readable narrative of highlights crossed
        highlight_names = []
        for seg in prof["segments"]:
            if seg["env_type"] in ("aircon_mall", "tree_canopy", "waterfront", "five_foot_way"):
                t = seg["title"]
                if t not in highlight_names and "Walkway" not in t:
                    highlight_names.append(t)

        built_routes.append({
            "id": sp["id"],
            "title": sp["title"],
            "tagline": sp["tagline"],
            "badge": sp["badge"],
            "accent": sp["accent"],
            "is_multimodal": False,
            "highlights": highlight_names[:4],
            "cooling_saved_c": cooling_saved_c,
            **prof,
        })

    # Ensure Custom Match stays first while secondary routes sort by match score against user_w
    built_routes.sort(key=lambda r: (r["id"] == "custom_match", r["stats"]["experience_match_pct"]), reverse=True)

    # Attach per-route tradeoff reasoning + top-level AI Tradeoff Overview
    base_min = baseline_profile["duration_min"]
    for r in built_routes:
        dt_min = r["duration_min"] - base_min
        dt_label = f"+{dt_min} min detour" if dt_min > 0 else "0 min extra time"
        via_txt = f" via {r['highlights'][0]}" if r["highlights"] else ""
        if r["id"] == "cool_sheltered":
            r["tradeoff_reason"] = f"Trades {dt_label}{via_txt} for {r['stats']['shade_pct']}% shade ({r['stats']['aircon_pct']}% 23°C air-con) and -{r['cooling_saved_c']}°C heat relief."
        elif r["id"] == "scenic_heritage":
            r["tradeoff_reason"] = f"Balances {dt_label}{via_txt} to boost scenery ({r['stats']['views_score']}/100) & shophouse/canopy character while keeping {r['stats']['shade_pct']}% shade."
        else:
            r["tradeoff_reason"] = f"Optimal Pareto balance ({dt_label}{via_txt}): -{r['cooling_saved_c']}°C cooler than exposed streets, {r['stats']['shade_pct']}% shaded, with {len(r['pitstops'])} inline stops."

    # Build optional Hybrid Walk + 22°C MRT route when travel_mode != "walk" and distance > 550m
    crowd_lvl = raw_transport_ctx.get("_crowd_level", "Low")
    hybrid_route = None
    if mrt_leg is not None:
        hybrid_route = plan_hybrid_mrt_route(
            orig_pt=orig_pt,
            dest_pt=dest_pt,
            fetch_osrm_fn=_fetch_osrm_foot,
            profile_segments_fn=_profile_route_segments,
            local_climate=local_climate,
            weights=user_w,
            rain_active=rain_active,
            exposed_baseline_c=exposed_baseline_c,
            crowd_level=crowd_lvl,
            precomputed_leg=mrt_leg,
            precomputed_walk1=mrt_walk1_raw,
            precomputed_walk2=mrt_walk2_raw,
        )
        if hybrid_route is not None:
            tl = hybrid_route["transit_leg"]
            saved_min = base_min - hybrid_route["duration_min"]
            time_cmp = f"saves {saved_min} min vs walking" if saved_min > 0 else f"{hybrid_route['duration_min']} min door-to-door"
            hybrid_route["tradeoff_reason"] = (
                f"Rides {tl['line_name']} ({tl['board_code']} → {tl['alight_code']}, {tl['stops_count']} stops in 22°C cabin · {tl['crowd_level']} crowd): "
                f"{time_cmp}, -{hybrid_route['cooling_saved_c']}°C cooler, {hybrid_route['stats']['step_free_pct']}% step-free LTA lift access."
            )

    # Strictly return ONLY 3 distinct proposals:
    # 1. LLM-choreographed Custom Match
    # 2. Hybrid Walk + 22°C MRT (when >550m) OR Cool Sheltered Walk
    # 3. Highest-contrast Scenic/Cool Walk alternative
    if hybrid_route is not None:
        if mode_norm == "transit":
            built_routes = [hybrid_route, built_routes[0], built_routes[1]]
        else:
            built_routes = [built_routes[0], hybrid_route, built_routes[1]]
    built_routes = built_routes[:3]

    transport_context = {
        "total_sg_taxis": raw_transport_ctx["total_sg_taxis"],
        "corridor_taxis_350m": raw_transport_ctx["corridor_taxis_350m"],
        "rain_bailout_wait_min": raw_transport_ctx["rain_bailout_wait_min"],
        "taxis": raw_transport_ctx["taxis"],
        "train_alerts": raw_transport_ctx["train_alerts"],
        "crowd_source": raw_transport_ctx["crowd_source"],
    }

    top_r = built_routes[0]
    dt_top = max(0, top_r["duration_min"] - base_min)
    default_summary = (
        f"NEA {local_climate['temp_station']} reads {local_climate['air_temp_c']}°C ({local_climate['forecast_2hr']}, UV {int(local_climate['uv_index'])}). "
        f"Routing via {', '.join(top_r['highlights'][:2]) or 'sheltered corridors'} trades +{dt_top} min over the direct sun-exposed path "
        f"({round(exposed_baseline_c, 1)}°C feel) to cut perceived heat by -{top_r['cooling_saved_c']}°C and keep {top_r['stats']['shade_pct']}% of your walk shaded."
    )
    tradeoff_overview = {
        "engine": "gemini-flash" if llm_wp else "pareto-spatial-solver",
        "badge": "✦ Gemini Spatial Tradeoff Reasoning" if llm_wp else "✦ Spatial Tradeoff Overview",
        "summary": llm_wp[1] if (llm_wp and llm_wp[1]) else default_summary,
    }

    return {
        "origin": origin,
        "destination": destination,
        "travel_mode": mode_norm,
        "intent": intent,
        "climate": local_climate,
        "weather_summary": weather_matrix["summary"],
        "weather_updated_at": weather_matrix["updated_at"],
        "transport_context": transport_context,
        "tradeoff_overview": tradeoff_overview,
        "baseline_direct": {
            "distance_km": baseline_profile["distance_km"],
            "duration_min": baseline_profile["duration_min"],
            "exposed_feels_like_c": round(exposed_baseline_c, 1),
            "coordinates": baseline_profile["coordinates"],
        },
        "routes": built_routes,
        "mcp_status": {
            "singaporeapi_mcp": mcp_catalog["connected"],
            "protocol": mcp_catalog["protocol_version"],
            "official_gov_feeds": mcp_catalog["official_free_apis_count"],
            "nea_live": weather_matrix["live"],
            "recent_traces": mcp_hub.mcp_trace_log[:12],
        },
    }
