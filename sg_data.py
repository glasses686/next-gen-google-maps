"""
Singapore Spatial Knowledge Graph & Landmarks Dataset for BreezeSG.
Combines authoritative coordinates for Singapore MRT hubs, hawker centres,
underground air-conditioned networks, LTA sheltered linkway corridors,
URA heritage shophouse five-foot ways, NParks tree canopies, and waterfront views.
"""

SG_PLACES = [
    # Civic District, Marina Bay & CBD
    {"name": "Bugis MRT / Bugis Junction", "lat": 1.3006, "lng": 103.8558, "area": "Bugis", "category": "transit_mall", "subtitle": "Downtown & East-West Line · Air-con mall hub"},
    {"name": "Raffles Place MRT", "lat": 1.2839, "lng": 103.8515, "area": "City", "category": "transit", "subtitle": "CBD Core · Underground pedestrian network"},
    {"name": "City Hall MRT / Raffles City", "lat": 1.2931, "lng": 103.8520, "area": "City", "category": "transit_mall", "subtitle": "CityLink subterranean air-con hub"},
    {"name": "Esplanade — Theatres on the Bay", "lat": 1.2898, "lng": 103.8558, "area": "City", "category": "landmark_view", "subtitle": "Marina Bay waterfront & CityLink tunnel"},
    {"name": "Marina Bay Sands / Bayfront MRT", "lat": 1.2834, "lng": 103.8607, "area": "City", "category": "transit_mall", "subtitle": "The Shoppes air-con atrium & skyline promenade"},
    {"name": "Merlion Park", "lat": 1.2868, "lng": 103.8545, "area": "City", "category": "viewpoint", "subtitle": "Iconic Marina Bay skyline panorama"},
    {"name": "Gardens by the Bay (Supertree Grove)", "lat": 1.2816, "lng": 103.8636, "area": "City", "category": "park_view", "subtitle": "NParks waterfront gardens & cooled conservatories"},
    {"name": "Marina Barrage", "lat": 1.2805, "lng": 103.8707, "area": "City", "category": "viewpoint", "subtitle": "Breezy rooftop lawn & panoramic sea/city view"},
    {"name": "Lau Pa Sat (Telok Ayer Market)", "lat": 1.2806, "lng": 103.8505, "area": "City", "category": "hawker", "subtitle": "Historic cast-iron Victorian hawker centre"},
    {"name": "Amoy Street Food Centre", "lat": 1.2793, "lng": 103.8467, "area": "City", "category": "hawker", "subtitle": "Michelin Bib Gourmand kopi & local fare"},
    {"name": "Telok Ayer / Thian Hock Keng Temple", "lat": 1.2810, "lng": 103.8476, "area": "City", "category": "heritage", "subtitle": "Shaded shophouse five-foot ways & indie cafes"},
    {"name": "Boat Quay (Singapore River)", "lat": 1.2862, "lng": 103.8497, "area": "City", "category": "waterfront", "subtitle": "Breezy riverfront walk & historic shophouses"},
    {"name": "Clarke Quay MRT / River Promenade", "lat": 1.2887, "lng": 103.8465, "area": "City", "category": "waterfront", "subtitle": "Canopied riverfront & colourful conservation blocks"},
    {"name": "Fort Canning Park (Battlebox / Tree Tunnel)", "lat": 1.2955, "lng": 103.8462, "area": "City", "category": "park", "subtitle": "Dense heritage rain-tree canopy & quiet hilltop"},
    {"name": "National Gallery Singapore", "lat": 1.2903, "lng": 103.8515, "area": "City", "category": "landmark_view", "subtitle": "Civic District architecture & rooftop Padang view"},
    {"name": "Funan Mall (Underground Pedestrian Link)", "lat": 1.2913, "lng": 103.8499, "area": "City", "category": "transit_mall", "subtitle": "Air-con cycling/walking pass-through & rooftop farm"},
    {"name": "Suntec City / Promenade MRT", "lat": 1.2935, "lng": 103.8572, "area": "City", "category": "transit_mall", "subtitle": "Extensive air-conditioned skybridge & subterranean mall"},

    # Kampong Gelam, Chinatown, Tiong Bahru & Orchard
    {"name": "Kampong Gelam / Sultan Mosque", "lat": 1.3023, "lng": 103.8589, "area": "Kallang", "category": "heritage", "subtitle": "Pedestrianised Arab St, Muscat St & indie boutiques"},
    {"name": "Haji Lane", "lat": 1.3016, "lng": 103.8589, "area": "Kallang", "category": "shops_heritage", "subtitle": "Murals, vintage shops, specialty coffee & narrow shade"},
    {"name": "Albert Centre Market & Bugis Street", "lat": 1.3010, "lng": 103.8543, "area": "City", "category": "hawker_shops", "subtitle": "Covered street market & traditional hawker food"},
    {"name": "Chinatown MRT / Pagoda Street", "lat": 1.2844, "lng": 103.8440, "area": "City", "category": "heritage", "subtitle": "Shophouse five-foot ways, tea houses & lantern streets"},
    {"name": "Maxwell Food Centre & Buddha Tooth Relic Temple", "lat": 1.2803, "lng": 103.8448, "area": "City", "category": "hawker", "subtitle": "Iconic hawker institution & Tang-style temple plaza"},
    {"name": "Duxton Hill & Keong Saik Road", "lat": 1.2792, "lng": 103.8419, "area": "City", "category": "shops_heritage", "subtitle": "Quiet conservation lane, artisanal bakeries & cafes"},
    {"name": "Tiong Bahru Market & Estate", "lat": 1.2847, "lng": 103.8327, "area": "Bukit Merah", "category": "heritage", "subtitle": "1930s Art Deco flats, indie bookstores & shady backlanes"},
    {"name": "Tiong Bahru MRT (Tiong Bahru Plaza)", "lat": 1.2862, "lng": 103.8270, "area": "Bukit Merah", "category": "transit_mall", "subtitle": "Sheltered linkways into Art Deco conservation enclave"},
    {"name": "Orchard MRT / ION Orchard", "lat": 1.3040, "lng": 103.8318, "area": "Tanglin", "category": "transit_mall", "subtitle": "1.2km continuous subterranean air-conditioned walk"},
    {"name": "Somerset MRT / 313@somerset", "lat": 1.3007, "lng": 103.8388, "area": "City", "category": "transit_mall", "subtitle": "Orchard Road spine · Underground linkways & cafes"},
    {"name": "Dhoby Ghaut MRT / Plaza Singapura", "lat": 1.2993, "lng": 103.8452, "area": "City", "category": "transit_mall", "subtitle": "3-line interchange · Air-con link to Istana Park"},
    {"name": "Emerald Hill Conservation Area", "lat": 1.3025, "lng": 103.8392, "area": "City", "category": "heritage", "subtitle": "Quiet Peranakan shophouse terrace just off Orchard"},
    {"name": "Singapore Botanic Gardens (Tanglin Gate)", "lat": 1.3075, "lng": 103.8190, "area": "Tanglin", "category": "park", "subtitle": "UNESCO World Heritage rainforest canopy & Swan Lake"},

    # Little India, Joo Chiat, Kallang, HarbourFront & Heartlands
    {"name": "Little India MRT / Tekka Centre", "lat": 1.3065, "lng": 103.8506, "area": "Kallang", "category": "hawker_heritage", "subtitle": "Vibrant spice arcades, five-foot ways & masala chai"},
    {"name": "Jalan Besar / Swee Choon Corridor", "lat": 1.3078, "lng": 103.8568, "area": "Kallang", "category": "shops_heritage", "subtitle": "Art Deco shophouses, specialty coffee roasters & linkways"},
    {"name": "Kallang Wave Mall / Singapore Sports Hub", "lat": 1.3033, "lng": 103.8726, "area": "Kallang", "category": "waterfront", "subtitle": "Covered Stadium Riverside Walk & Kallang Basin breeze"},
    {"name": "Joo Chiat Road (Koon Seng Peranakan Houses)", "lat": 1.3095, "lng": 103.9019, "area": "Marine Parade", "category": "heritage", "subtitle": "Pastel shophouses, indie boutiques & katong laksa"},
    {"name": "Paya Lebar Quarter (PLQ) / Paya Lebar MRT", "lat": 1.3175, "lng": 103.8926, "area": "Geylang", "category": "transit_mall", "subtitle": "Sheltered commercial plaza & Sims Ave linkways"},
    {"name": "East Coast Park (Marine Cove)", "lat": 1.3016, "lng": 103.9126, "area": "Marine Parade", "category": "park_view", "subtitle": "Casuarina sea breeze, coastal PCN & sea view"},
    {"name": "HarbourFront MRT / VivoCity", "lat": 1.2644, "lng": 103.8222, "area": "Bukit Merah", "category": "waterfront", "subtitle": "Rooftop sky park, Sentosa Boardwalk & sea breeze"},
    {"name": "Southern Ridges / Henderson Waves", "lat": 1.2760, "lng": 103.8154, "area": "Bukit Merah", "category": "park_view", "subtitle": "Elevated forest canopy walkway & southern sea views"},
    {"name": "One-North / Fusionopolis", "lat": 1.2995, "lng": 103.7875, "area": "Queenstown", "category": "transit_mall", "subtitle": "One-North Park tree corridor & underground MRT link"},
    {"name": "Holland Village", "lat": 1.3112, "lng": 103.7955, "area": "Queenstown", "category": "shops_heritage", "subtitle": "One Holland Village open-air pet-friendly courtyard & Lorong Mambong"},
    {"name": "Sentosa Boardwalk / Resorts World Sentosa", "lat": 1.2572, "lng": 103.8230, "area": "Bukit Merah", "category": "waterfront", "subtitle": "Covered Keppel Bay sea boardwalk & island gateway"},
]


# Curated Singapore Micro-Environment Corridors & Nodes
# Each zone modifies segment sensory properties when a route passes near/through it,
# AND acts as a candidate waypoint so the routing engine actively bends paths through
# air-con malls, five-foot ways, tree canopies, kopi/hawker stops, or scenic waterfronts!
SG_EXPERIENCE_ZONES = [
    # --- UNDERGROUND AIR-CONDITIONED CORRIDORS (~23-24°C, 98% shade) ---
    {
        "id": "citylink_aircon",
        "name": "CityLink Underground Mall & Esplanade Xchange",
        "env_type": "aircon_mall",
        "badge": "Air-Con Underground · 23°C",
        "lat": 1.2916, "lng": 103.8542, "radius_m": 320,
        "temp_delta": -7.2, "shade": 0.98, "coolness": 0.98,
        "views": 0.35, "shops": 0.92, "quiet": 0.45,
        "note": "Subterranean 23°C air-con linkway lined with cafes & retail connecting City Hall, Suntec & Esplanade."
    },
    {
        "id": "raffles_underground",
        "name": "Raffles Place — One Raffles Link Subterranean Network",
        "env_type": "aircon_mall",
        "badge": "Air-Con Underground · 23°C",
        "lat": 1.2845, "lng": 103.8518, "radius_m": 290,
        "temp_delta": -6.8, "shade": 0.96, "coolness": 0.95,
        "views": 0.30, "shops": 0.85, "quiet": 0.40,
        "note": "Climate-controlled CBD underground concourse bypassing midday heat & sudden showers."
    },
    {
        "id": "marina_bay_link_mall",
        "name": "Marina Bay Link Mall & Bayfront Concourse",
        "env_type": "aircon_mall",
        "badge": "Air-Con Atrium · 23°C",
        "lat": 1.2818, "lng": 103.8565, "radius_m": 320,
        "temp_delta": -7.0, "shade": 0.96, "coolness": 0.96,
        "views": 0.65, "shops": 0.90, "quiet": 0.50,
        "note": "Subterranean air-con promenade linking Downtown/Raffles Place directly to Marina Bay Sands."
    },
    {
        "id": "funan_capitol_link",
        "name": "Funan — Capitol — City Hall Underground Link",
        "env_type": "aircon_mall",
        "badge": "Air-Con Concourse · 23.5°C",
        "lat": 1.2918, "lng": 103.8505, "radius_m": 260,
        "temp_delta": -6.8, "shade": 0.95, "coolness": 0.95,
        "views": 0.50, "shops": 0.90, "quiet": 0.50,
        "note": "Seamless underground air-conditioned pass-through between Funan, Capitol Piazza & Raffles City."
    },
    {
        "id": "bugis_duo_link",
        "name": "Bugis Junction Glass-Canopy Arcade & DUO Underpass",
        "env_type": "aircon_mall",
        "badge": "Air-Con Glass Arcade · 24°C",
        "lat": 1.2997, "lng": 103.8565, "radius_m": 280,
        "temp_delta": -6.5, "shade": 0.95, "coolness": 0.94,
        "views": 0.60, "shops": 0.95, "quiet": 0.35,
        "note": "Iconic air-conditioned glass-covered shophouse street inside Bugis Junction into DUO Galleria."
    },
    {
        "id": "orchard_underpass",
        "name": "ION — Wisma — Ngee Ann — Somerset Air-Con Spine",
        "env_type": "aircon_mall",
        "badge": "Air-Con Underpass · 23°C",
        "lat": 1.3028, "lng": 103.8342, "radius_m": 420,
        "temp_delta": -7.2, "shade": 0.97, "coolness": 0.97,
        "views": 0.45, "shops": 0.98, "quiet": 0.30,
        "note": "Continuous subterranean air-conditioned retail corridor beneath Orchard Road."
    },
    {
        "id": "suntec_millenia_bridge",
        "name": "Suntec City — Millenia Walk Air-Con Skybridge",
        "env_type": "aircon_mall",
        "badge": "Air-Con Skybridge · 23.5°C",
        "lat": 1.2932, "lng": 103.8585, "radius_m": 300,
        "temp_delta": -6.6, "shade": 0.95, "coolness": 0.94,
        "views": 0.55, "shops": 0.90, "quiet": 0.50,
        "note": "Elevated & subterranean climate-controlled walkways across Marina Centre."
    },

    # --- HERITAGE SHOPHOUSE FIVE-FOOT WAYS & INDIE SHOPS ---
    {
        "id": "kampong_gelam_fivefoot",
        "name": "Kampong Gelam & Haji Lane Shophouse Arcades",
        "env_type": "five_foot_way",
        "badge": "Shophouse Five-Foot Way",
        "lat": 1.3018, "lng": 103.8588, "radius_m": 280,
        "temp_delta": -2.4, "shade": 0.78, "coolness": 0.64,
        "views": 0.90, "shops": 0.94, "quiet": 0.55,
        "note": "Historic covered five-foot ways, Sultan Mosque golden dome views, mural lanes & indie kopi spots."
    },
    {
        "id": "waterloo_bras_basah",
        "name": "Waterloo Street Arts Belt & Bras Basah Linkways",
        "env_type": "sheltered_linkway",
        "badge": "Tree-Lined Arts Promenade",
        "lat": 1.2975, "lng": 103.8522, "radius_m": 300,
        "temp_delta": -3.1, "shade": 0.84, "coolness": 0.72,
        "views": 0.78, "shops": 0.76, "quiet": 0.72,
        "note": "Pedestrianised arts precinct with LTA covered linkways, Kwan Im Thong Hood Cho Temple & shady trees."
    },
    {
        "id": "beach_road_seah_st",
        "name": "Raffles Hotel Verandah & Seah Street Shophouses",
        "env_type": "five_foot_way",
        "badge": "Colonial Verandah & Arcades",
        "lat": 1.2952, "lng": 103.8548, "radius_m": 250,
        "temp_delta": -2.8, "shade": 0.82, "coolness": 0.70,
        "views": 0.88, "shops": 0.82, "quiet": 0.75,
        "note": "Breezy whitewashed Raffles Hotel colonnades & conservation shophouse five-foot ways."
    },
    {
        "id": "telok_ayer_amoy",
        "name": "Telok Ayer & Amoy Street Conservation Corridor",
        "env_type": "five_foot_way",
        "badge": "Heritage Five-Foot Way",
        "lat": 1.2805, "lng": 103.8473, "radius_m": 290,
        "temp_delta": -2.5, "shade": 0.80, "coolness": 0.66,
        "views": 0.86, "shops": 0.92, "quiet": 0.62,
        "note": "Continuous 19th-century shophouse verandahs, specialty espresso bars & Amoy St hawker aromas."
    },
    {
        "id": "chinatown_pagoda_ann_siang",
        "name": "Ann Siang Hill & Chinatown Shophouse Lanes",
        "env_type": "five_foot_way",
        "badge": "Shaded Shophouse & Hill Park",
        "lat": 1.2822, "lng": 103.8452, "radius_m": 300,
        "temp_delta": -2.6, "shade": 0.79, "coolness": 0.66,
        "views": 0.91, "shops": 0.90, "quiet": 0.68,
        "note": "Quiet timber-shuttered shophouses connected by shady Ann Siang Hill wooden boardwalks."
    },
    {
        "id": "tiong_bahru_art_deco",
        "name": "Tiong Bahru Yong Siak & Seng Poh Art Deco Lanes",
        "env_type": "five_foot_way",
        "badge": "Art Deco Backlanes & Cafes",
        "lat": 1.2843, "lng": 103.8318, "radius_m": 320,
        "temp_delta": -2.3, "shade": 0.75, "coolness": 0.65,
        "views": 0.87, "shops": 0.88, "quiet": 0.86,
        "note": "Low-rise 1930s rounded balconies, spiral staircases, indie bookshops & quiet residential shade."
    },
    {
        "id": "emerald_hill_quiet",
        "name": "Emerald Hill Peranakan Terrace Walk",
        "env_type": "five_foot_way",
        "badge": "Quiet Peranakan Enclave",
        "lat": 1.3025, "lng": 103.8392, "radius_m": 220,
        "temp_delta": -2.5, "shade": 0.76, "coolness": 0.68,
        "views": 0.90, "shops": 0.65, "quiet": 0.92,
        "note": "Serene pedestrianized Peranakan shophouse hill steps away from Orchard bustle."
    },
    {
        "id": "joo_chiat_peranakan",
        "name": "Joo Chiat & Koon Seng Peranakan Corridor",
        "env_type": "five_foot_way",
        "badge": "Peranakan Five-Foot Way",
        "lat": 1.3110, "lng": 103.9012, "radius_m": 380,
        "temp_delta": -2.1, "shade": 0.74, "coolness": 0.60,
        "views": 0.92, "shops": 0.89, "quiet": 0.74,
        "note": "Ornate ceramic-tiled shophouses, artisanal bakeries, kopi stalls & covered walkways."
    },

    # --- LUSH NPARKS CANOPY & QUIET GREEN CORRIDORS ---
    {
        "id": "fort_canning_canopy",
        "name": "Fort Canning Park Heritage Rain-Tree Canopy",
        "env_type": "tree_canopy",
        "badge": "NParks Dense Tree Canopy",
        "lat": 1.2948, "lng": 103.8465, "radius_m": 360,
        "temp_delta": -3.6, "shade": 0.88, "coolness": 0.78,
        "views": 0.92, "shops": 0.25, "quiet": 0.95,
        "note": "Centuries-old rain trees, spice garden & outdoor escalators cutting surface heat by ~3.5°C."
    },
    {
        "id": "war_memorial_esplanade_park",
        "name": "Esplanade Park & Connaught Drive Angsana Canopy",
        "env_type": "tree_canopy",
        "badge": "Heritage Angsana Canopy",
        "lat": 1.2896, "lng": 103.8536, "radius_m": 280,
        "temp_delta": -3.2, "shade": 0.82, "coolness": 0.76,
        "views": 0.93, "shops": 0.35, "quiet": 0.85,
        "note": "Towering Heritage Angsana trees overlooking the Padang, Victoria Theatre & bay breeze."
    },
    {
        "id": "gardens_by_the_bay_canopy",
        "name": "Gardens by the Bay Dragonfly Lake & Supertree Walk",
        "env_type": "tree_canopy",
        "badge": "Waterfront Gardens & Breeze",
        "lat": 1.2818, "lng": 103.8632, "radius_m": 420,
        "temp_delta": -3.4, "shade": 0.76, "coolness": 0.77,
        "views": 0.99, "shops": 0.45, "quiet": 0.84,
        "note": "Breezy lake boardwalks, Supertree shade canopies & sweeping Marina Bay skyline vistas."
    },
    {
        "id": "botanic_gardens_canopy",
        "name": "Singapore Botanic Gardens Rainforest Canopy",
        "env_type": "tree_canopy",
        "badge": "UNESCO Rainforest Shade",
        "lat": 1.3110, "lng": 103.8165, "radius_m": 550,
        "temp_delta": -4.0, "shade": 0.91, "coolness": 0.82,
        "views": 0.96, "shops": 0.30, "quiet": 0.96,
        "note": "Primary rainforest microclimate with deep botanical shade and tranquil lakes."
    },
    {
        "id": "istana_park_orchard_green",
        "name": "Istana Park & Penang Road Green Corridor",
        "env_type": "tree_canopy",
        "badge": "Urban Park Canopy",
        "lat": 1.2988, "lng": 103.8442, "radius_m": 230,
        "temp_delta": -3.0, "shade": 0.83, "coolness": 0.74,
        "views": 0.80, "shops": 0.55, "quiet": 0.82,
        "note": "Rejuvenated reflection pools, shady palms & quiet pocket park beside Dhoby Ghaut."
    },

    # --- BREEZY WATERFRONTS & SKYLINE VIEWS ---
    {
        "id": "marina_bay_promenade",
        "name": "Marina Bay Waterfront Promenade & Jubilee Bridge",
        "env_type": "waterfront",
        "badge": "Breezy Bayfront View",
        "lat": 1.2865, "lng": 103.8555, "radius_m": 340,
        "temp_delta": -2.2, "shade": 0.52, "coolness": 0.68,
        "views": 0.99, "shops": 0.65, "quiet": 0.72,
        "note": "Open bay breeze, misting fans along the promenade & unobstructed MBS / CBD skyline panorama."
    },
    {
        "id": "singapore_river_boat_quay",
        "name": "Singapore River — Boat Quay & Cavenagh Bridge Walk",
        "env_type": "waterfront",
        "badge": "Historic Riverfront Breeze",
        "lat": 1.2864, "lng": 103.8505, "radius_m": 290,
        "temp_delta": -2.4, "shade": 0.65, "coolness": 0.69,
        "views": 0.95, "shops": 0.84, "quiet": 0.68,
        "note": "River channel breeze past Cavenagh Suspension Bridge, Fullerton Hotel & waterside shophouses."
    },
    {
        "id": "clarke_quay_canopy",
        "name": "Clarke Quay ETFE Canopy & Read Bridge",
        "env_type": "waterfront",
        "badge": "Canopied River Walk",
        "lat": 1.2896, "lng": 103.8462, "radius_m": 260,
        "temp_delta": -3.3, "shade": 0.86, "coolness": 0.76,
        "views": 0.90, "shops": 0.88, "quiet": 0.55,
        "note": "Giant climate-moderating "
                "ETFE umbrella canopies + giant whale-tail cooling fans along the river."
    },
    {
        "id": "helix_bridge_bay",
        "name": "The Helix Bridge & Bay East Lookout",
        "env_type": "waterfront",
        "badge": "Canopied Skyline Bridge",
        "lat": 1.2876, "lng": 103.8606, "radius_m": 260,
        "temp_delta": -2.3, "shade": 0.62, "coolness": 0.68,
        "views": 0.99, "shops": 0.50, "quiet": 0.75,
        "note": "Fritted-glass shade pods & viewing platforms suspended right over Marina Channel."
    },

    # --- ORCHARD — TANGLIN — BOTANIC GARDENS CORRIDOR ---
    {
        "id": "wheelock_tanglin_link",
        "name": "Wheelock Place — Shaw — Tanglin Mall Sheltered Spine",
        "env_type": "aircon_mall",
        "badge": "Air-Con Underpass & Linkway · 23.5°C",
        "lat": 1.3052, "lng": 103.8276, "radius_m": 320,
        "temp_delta": -6.5, "shade": 0.94, "coolness": 0.93,
        "views": 0.48, "shops": 0.92, "quiet": 0.52,
        "note": "Conical glass Wheelock underpass & LTA sheltered linkway connecting Orchard MRT toward Tanglin Mall."
    },
    {
        "id": "nassim_tanglin_canopy",
        "name": "Tanglin Heritage Road & Nassim Rain-Tree Canopy",
        "env_type": "tree_canopy",
        "badge": "NParks Heritage Tree Tunnel",
        "lat": 1.3062, "lng": 103.8228, "radius_m": 340,
        "temp_delta": -3.5, "shade": 0.88, "coolness": 0.79,
        "views": 0.90, "shops": 0.42, "quiet": 0.90,
        "note": "Verdant NParks Heritage Road canopy leading into Singapore Botanic Gardens' Tanglin Gate & Swan Lake."
    },

    # --- VIVOCITY — HARBOURFRONT — SENTOSA BOARDWALK ---
    {
        "id": "vivocity_harbourfront_link",
        "name": "VivoCity — HarbourFront Centre Air-Con Promenade",
        "env_type": "aircon_mall",
        "badge": "Air-Con Waterfront Hub · 23.5°C",
        "lat": 1.2643, "lng": 103.8212, "radius_m": 310,
        "temp_delta": -6.8, "shade": 0.96, "coolness": 0.95,
        "views": 0.74, "shops": 0.95, "quiet": 0.42,
        "note": "Climate-controlled HarbourFront MRT retail spine opening directly onto VivoCity Sky Park & Sentosa gateway."
    },
    {
        "id": "sentosa_boardwalk_canopy",
        "name": "Sentosa Boardwalk Covered Canopy & Keppel Breeze",
        "env_type": "waterfront",
        "badge": "Sheltered Sea Boardwalk",
        "lat": 1.2606, "lng": 103.8234, "radius_m": 360,
        "temp_delta": -3.2, "shade": 0.86, "coolness": 0.80,
        "views": 0.97, "shops": 0.65, "quiet": 0.70,
        "note": "Continuous tropical-garden covered sea walkway over Keppel Channel with uninterrupted sea breeze."
    },
    {
        "id": "marang_mount_faber_canopy",
        "name": "Marang Trail & Mount Faber Rainforest Slope",
        "env_type": "tree_canopy",
        "badge": "Southern Ridges Canopy",
        "lat": 1.2702, "lng": 103.8190, "radius_m": 380,
        "temp_delta": -3.7, "shade": 0.90, "coolness": 0.80,
        "views": 0.94, "shops": 0.25, "quiet": 0.93,
        "note": "Dense secondary rainforest canopy & shaded timber boardwalk ascending from HarbourFront to Faber Peak."
    },

    # --- KALLANG BASIN — SINGAPORE SPORTS HUB ---
    {
        "id": "sports_hub_dome_link",
        "name": "Singapore Sports Hub 100PLUS Promenade & Kallang Wave",
        "env_type": "sheltered_linkway",
        "badge": "Covered Stadium Promenade",
        "lat": 1.3038, "lng": 103.8732, "radius_m": 350,
        "temp_delta": -3.6, "shade": 0.92, "coolness": 0.83,
        "views": 0.84, "shops": 0.86, "quiet": 0.62,
        "note": "900m fully sheltered circular National Stadium track & air-conditioned Kallang Wave Mall concourse."
    },
    {
        "id": "kallang_riverside_park",
        "name": "Kallang Basin Boardwalk & Tanjong Rhu Suspension Bridge",
        "env_type": "waterfront",
        "badge": "Breezy Basin Waterfront",
        "lat": 1.3008, "lng": 103.8682, "radius_m": 400,
        "temp_delta": -2.8, "shade": 0.68, "coolness": 0.74,
        "views": 0.95, "shops": 0.40, "quiet": 0.86,
        "note": "Open Kallang Basin channel breeze, casuarina shade & iconic suspension footbridge views."
    },

    # --- PAYA LEBAR — GEYLANG SERAI — JOO CHIAT ---
    {
        "id": "plq_paya_lebar_aircon",
        "name": "PLQ Mall — Paya Lebar Square — SingPost Air-Con Hub",
        "env_type": "aircon_mall",
        "badge": "Air-Con 3-Mall Network · 23°C",
        "lat": 1.3176, "lng": 103.8932, "radius_m": 320,
        "temp_delta": -6.8, "shade": 0.96, "coolness": 0.95,
        "views": 0.52, "shops": 0.95, "quiet": 0.45,
        "note": "Interconnected subterranean concourses & air-conditioned skybridges spanning Paya Lebar Central."
    },
    {
        "id": "geylang_serai_joo_chiat_linkway",
        "name": "Wisma Geylang Serai & Joo Chiat Complex Cultural Arcade",
        "env_type": "sheltered_linkway",
        "badge": "Cultural Canopy & Linkway",
        "lat": 1.3152, "lng": 103.8975, "radius_m": 320,
        "temp_delta": -2.9, "shade": 0.85, "coolness": 0.73,
        "views": 0.84, "shops": 0.90, "quiet": 0.60,
        "note": "High-roof Malay heritage civic plaza, wet-market arcades & continuous LTA sheltered walkways into Joo Chiat."
    },

    # --- LITTLE INDIA — JALAN BESAR ---
    {
        "id": "little_india_serangoon_arcades",
        "name": "Little India Arcade, Campbell Lane & Tekka Verandahs",
        "env_type": "five_foot_way",
        "badge": "Spice Arcade Five-Foot Way",
        "lat": 1.3062, "lng": 103.8518, "radius_m": 300,
        "temp_delta": -2.5, "shade": 0.80, "coolness": 0.66,
        "views": 0.91, "shops": 0.93, "quiet": 0.48,
        "note": "Jasmine-scented shophouse five-foot ways, Indian Heritage Centre facade & vibrant covered market stalls."
    },
    {
        "id": "jalan_besar_city_square_link",
        "name": "Jalan Besar Art Deco Lanes & City Square Eco-Mall Link",
        "env_type": "aircon_mall",
        "badge": "Air-Con Eco-Link & Shophouses",
        "lat": 1.3092, "lng": 103.8562, "radius_m": 310,
        "temp_delta": -6.2, "shade": 0.93, "coolness": 0.91,
        "views": 0.68, "shops": 0.91, "quiet": 0.54,
        "note": "Subterranean Farrer Park — City Square air-con concourse paired with Petain Road tiled shophouse arcades."
    },

    # --- MARINA SOUTH / GARDENS BY THE BAY ---
    {
        "id": "gardens_cooled_conservatories_link",
        "name": "Flower Dome, Cloud Forest & Waterfront Mist Concourse",
        "env_type": "aircon_mall",
        "badge": "Chilled Conservatory Link · 23°C",
        "lat": 1.2838, "lng": 103.8648, "radius_m": 320,
        "temp_delta": -6.9, "shade": 0.94, "coolness": 0.95,
        "views": 0.94, "shops": 0.68, "quiet": 0.72,
        "note": "Cool conservatory atrium, misted canopy shelters & covered promenade overlooking Marina Reservoir."
    },
    {
        "id": "marina_south_barrage_breeze",
        "name": "Bay South Waterfront & Marina Barrage Green Roof",
        "env_type": "waterfront",
        "badge": "Sea Strait Breeze & Lawn",
        "lat": 1.2806, "lng": 103.8688, "radius_m": 380,
        "temp_delta": -2.9, "shade": 0.64, "coolness": 0.75,
        "views": 0.99, "shops": 0.35, "quiet": 0.88,
        "note": "Brisk Singapore Strait sea breeze sweeping across Marina Bridge & the iconic turfed barrage rooftop."
    },
]


# Curated Inline Pitstops (Kopi, Hawker, Indie Shops, Viewpoints) for smart <3 min detours
SG_PITSTOPS = [
    {"name": "YY Kafei Dian", "type": "kopi", "lat": 1.2959, "lng": 103.8548, "tag": "Traditional Hainanese Kaya Bun & Kopi", "vibe": "kopi_shops"},
    {"name": "Nylon Coffee Roasters / Everton", "type": "cafe", "lat": 1.2772, "lng": 103.8398, "tag": "Cult-favourite HDB void-deck espresso bar", "vibe": "kopi_shops"},
    {"name": "Tiong Bahru Bakery (Eng Hoon)", "type": "cafe", "lat": 1.2844, "lng": 103.8336, "tag": "Artisanal kouign-amann under shady shophouse awning", "vibe": "kopi_shops"},
    {"name": "Arabica % / Haji Lane Indie Roasters", "type": "cafe", "lat": 1.3016, "lng": 103.8594, "tag": "Specialty iced latte & heritage shophouse boutiques", "vibe": "kopi_shops"},
    {"name": "Amoy Street Food Centre (A Noodle Story / Coffee Break)", "type": "hawker", "lat": 1.2793, "lng": 103.8467, "tag": "3rd-gen artisanal kopi & Michelin Bib Gourmand stalls", "vibe": "kopi_shops"},
    {"name": "Lau Pa Sat Satay Street & Kopi Kiosk", "type": "hawker", "lat": 1.2806, "lng": 103.8505, "tag": "Victorian octagonal cast-iron pavilion pitstop", "vibe": "kopi_shops"},
    {"name": "Albert Centre Market & Food Centre", "type": "hawker", "lat": 1.3010, "lng": 103.8543, "tag": "Classic local iced kopi & traditional snacks", "vibe": "kopi_shops"},
    {"name": "Funan Underground Craft & Tech Alley", "type": "shops", "lat": 1.2913, "lng": 103.8499, "tag": "Air-con design boutiques, local brands & PPP Coffee", "vibe": "kopi_shops"},
    {"name": "Jubilee Bridge Skyline Lookout", "type": "viewpoint", "lat": 1.2873, "lng": 103.8551, "tag": "360° Marina Bay Sands, ArtScience & Merlion panorama", "vibe": "views"},
    {"name": "Cavenagh Suspension Bridge (1869)", "type": "viewpoint", "lat": 1.2865, "lng": 103.8524, "tag": "Singapore's oldest river bridge & Fullerton heritage view", "vibe": "views"},
    {"name": "Fort Canning Tree Tunnel & Sang Nila Utama Garden", "type": "viewpoint", "lat": 1.2973, "lng": 103.8465, "tag": "Lush Bali-inspired Javanese split gates & rain-tree canopy", "vibe": "views"},
    {"name": "National Gallery Ng Teng Fong Roof Garden", "type": "viewpoint", "lat": 1.2903, "lng": 103.8515, "tag": "Free air-con lift access to Civic District skyline garden", "vibe": "views"},
    {"name": "BooksActually / Woods in the Books (Yong Siak St)", "type": "shops", "lat": 1.2832, "lng": 103.8306, "tag": "beloved independent picture-book & lifestyle store", "vibe": "kopi_shops"},
    {"name": "Tiong Bahru Bakery Safari / Tanglin Halia Kiosk", "type": "cafe", "lat": 1.3078, "lng": 103.8188, "tag": "Botanical iced ginger latte & lush Tanglin Gate greenery", "vibe": "kopi_shops"},
    {"name": "ION Orchard Turn Underground Patisserie Alley", "type": "shops", "lat": 1.3040, "lng": 103.8318, "tag": "23°C air-con Bacha Coffee, patisseries & indie gifts", "vibe": "kopi_shops"},
    {"name": "Sentosa Boardwalk Keppel Bay Lookout Pods", "type": "viewpoint", "lat": 1.2602, "lng": 103.8235, "tag": "Breezy over-water viewing deck framing cable cars & yachts", "vibe": "views"},
    {"name": "VivoCity Sky Park & Amphitheatre Sea Deck", "type": "viewpoint", "lat": 1.2638, "lng": 103.8224, "tag": "Open-air rooftop water courts & Sentosa channel breeze", "vibe": "views"},
    {"name": "Stadium Riverside Walk & Tanjong Rhu Lookout", "type": "viewpoint", "lat": 1.3016, "lng": 103.8712, "tag": "Panoramic Kallang Basin dragon-boat & National Stadium view", "vibe": "views"},
    {"name": "Chin Mee Chin Confectionery & Joo Chiat Kopi", "type": "kopi", "lat": 1.3092, "lng": 103.9024, "tag": "Heritage charcoal-toasted kaya buns, iced kopi & Peranakan tarts", "vibe": "kopi_shops"},
    {"name": "Haig Road Market & Geylang Serai Teh Tarik", "type": "hawker", "lat": 1.3152, "lng": 103.8958, "tag": "Traditional putu piring, frothy teh tarik & shaded hawker tables", "vibe": "kopi_shops"},
    {"name": "Tekka Centre Masala Chai & Little India Arcade", "type": "hawker", "lat": 1.3063, "lng": 103.8508, "tag": "Freshly pulled ginger masala bru coffee & traditional sweets", "vibe": "kopi_shops"},
    {"name": "Chye Seng Huat Hardware (Jalan Besar Roastery)", "type": "cafe", "lat": 1.3116, "lng": 103.8604, "tag": "Art Deco courtyard specialty coffee roastery & cold brew bar", "vibe": "kopi_shops"},
    {"name": "Satay by the Bay & Marina Barrage Skyline Deck", "type": "hawker", "lat": 1.2812, "lng": 103.8686, "tag": "Breezy waterfront satay pavilion & kite-flying skyline lawn", "vibe": "kopi_shops"},
]
