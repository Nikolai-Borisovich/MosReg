#!/usr/bin/env python3
"""Download visitable place outlines, railways and region border from OSM."""

from __future__ import annotations

import importlib.machinery
import json
import math
import time
import urllib.request
from pathlib import Path

from shapely.geometry import LineString, MultiLineString, Point, Polygon, mapping, shape
from shapely.ops import linemerge, polygonize, unary_union
from shapely.validation import make_valid

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
USER_AGENT = "mo-city-ratings-map/1.0 (personal travel diary; GitHub Pages)"
OVERPASS_ENDPOINTS = [
    "https://overpass-api.de/api/interpreter",
    "https://lz4.overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
]
BBOX = (53.95, 34.85, 57.05, 40.75)

CITIES = [
    "Апрелевка",
    "Балашиха",
    "Белоозёрский",
    "Бронницы",
    "Верея",
    "Видное",
    "Волоколамск",
    "Воскресенск",
    "Высоковск",
    "Голицыно",
    "Дедовск",
    "Дзержинский",
    "Дмитров",
    "Долгопрудный",
    "Домодедово",
    "Дрезна",
    "Дубна",
    "Егорьевск",
    "Жуковский",
    "Зарайск",
    "Звенигород",
    "Ивантеевка",
    "Истра",
    "Кашира",
    "Клин",
    "Коломна",
    "Королёв",
    "Котельники",
    "Красноармейск",
    "Красногорск",
    "Краснозаводск",
    "Краснознаменск",
    "Кубинка",
    "Куровское",
    "Ликино-Дулёво",
    "Лобня",
    "Лосино-Петровский",
    "Луховицы",
    "Лыткарино",
    "Люберцы",
    "Можайск",
    "Мытищи",
    "Наро-Фоминск",
    "Ногинск",
    "Одинцово",
    "Озёры",
    "Орехово-Зуево",
    "Павловский Посад",
    "Пересвет",
    "Подольск",
    "Протвино",
    "Пушкино",
    "Пущино",
    "Раменское",
    "Реутов",
    "Рошаль",
    "Руза",
    "Сергиев Посад",
    "Серпухов",
    "Солнечногорск",
    "Старая Купавна",
    "Ступино",
    "Талдом",
    "Фрязино",
    "Химки",
    "Хотьково",
    "Черноголовка",
    "Чехов",
    "Шатура",
    "Щёлково",
    "Электрогорск",
    "Электросталь",
    "Электроугли",
    "Яхрома",
]

# Extra visitable places: Moscow settlements, Zelenograd/Troitsk, neighboring cities.
# OSM ids are pinned so namesakes such as hamlets called Покров are not picked.
EXTRA_PLACES = [
    {"id": "city-75", "name": "Тверь", "osm_type": "relation", "osm_id": 930950},
    {"id": "city-76", "name": "Кимры", "osm_type": "relation", "osm_id": 1836409},
    {"id": "city-77", "name": "Александров", "osm_type": "relation", "osm_id": 1430332},
    {"id": "city-78", "name": "Владимир", "osm_type": "relation", "osm_id": 1991003},
    {"id": "city-79", "name": "Киржач", "osm_type": "relation", "osm_id": 1426427},
    {"id": "city-80", "name": "Покров", "osm_type": "relation", "osm_id": 2426958},
    {"id": "city-81", "name": "Петушки", "osm_type": "relation", "osm_id": 2060245},
    {"id": "city-82", "name": "Рязань", "osm_type": "relation", "osm_id": 1782722},
    {"id": "city-83", "name": "Серебряные Пруды", "osm_type": "relation", "osm_id": 9964790},
    {"id": "city-84", "name": "Тула", "osm_type": "relation", "osm_id": 2538203},
    {"id": "city-85", "name": "Ясногорск", "osm_type": "relation", "osm_id": 2545078},
    {"id": "city-86", "name": "Таруса", "osm_type": "relation", "osm_id": 3401333},
    {"id": "city-87", "name": "Обнинск", "osm_type": "relation", "osm_id": 3396088},
    {"id": "city-88", "name": "Боровск", "osm_type": "relation", "osm_id": 4168132},
    {"id": "city-89", "name": "Калуга", "osm_type": "relation", "osm_id": 1926754},
    {"id": "city-90", "name": "Гагарин", "osm_type": "relation", "osm_id": 4481321},
    {"id": "city-91", "name": "Шаховская", "osm_type": "way", "osm_id": 39314829},
    {"id": "city-92", "name": "Лотошино", "osm_type": "relation", "osm_id": 1810495},
    {"id": "city-93", "name": "Зеленоград", "osm_type": "relation", "osm_id": 1988678},
    {"id": "city-94", "name": "Троицк", "osm_type": "relation", "osm_id": 184748},
    {"id": "city-95", "name": "Нахабино", "osm_type": "relation", "osm_id": 2357543},
    {"id": "city-96", "name": "Тучково", "osm_type": "relation", "osm_id": 17477668},
]
PLACE_COUNT = len(CITIES) + len(EXTRA_PLACES)

DIRECTION_COLORS = {
    "Ленинградское направление": "#2e7d32",
    "Савёловское направление": "#f9a825",
    "Ярославское направление": "#6d4c41",
    "Горьковское направление": "#c62828",
    "Казанское направление": "#ad1457",
    "Рязанское направление": "#6a1b9a",
    "Павелецкое направление": "#00838f",
    "Курское направление": "#ef6c00",
    "Киевское направление": "#1565c0",
    "Смоленское направление": "#283593",
    "Рижское направление": "#00897b",
}
DIRECTION_KEYS = {
    "ленинград": "Ленинградское направление",
    "октябрьск": "Ленинградское направление",
    "савелов": "Савёловское направление",
    "ярослав": "Ярославское направление",
    "горьков": "Горьковское направление",
    "транссиб": "Горьковское направление",
    "казан": "Казанское направление",
    "рязан": "Рязанское направление",
    "павелец": "Павелецкое направление",
    "курск": "Курское направление",
    "киев": "Киевское направление",
    "смоленск": "Смоленское направление",
    "белорус": "Смоленское направление",
    "усов": "Смоленское направление",
    "риж": "Рижское направление",
    "дрезн": "Горьковское направление",
}
DROP_RAIL_MARKERS = (
    "малое кольцо",
    "большое кольцо",
    "московское центральное кольцо",
    "мцк",
    "бмо",
    "алексеевск",
    "соединительная линия",
    "соединительная ветвь",
    "мцд",
    "ссв ",
)
LENINGRAD_SEEDS = ((37.448, 55.934), (36.987, 56.191), (36.697, 56.342))
SNAP_DEGREES = 0.007


def http_json(url: str, data: bytes | None = None, timeout: int = 90) -> dict:
    req = urllib.request.Request(url, data=data, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return json.loads(response.read().decode())


def overpass(query: str, timeout: int = 180) -> dict:
    last_error: Exception | None = None
    payload = query.encode()
    for attempt in range(4):
        for endpoint in OVERPASS_ENDPOINTS:
            try:
                print(f"Overpass {endpoint} attempt {attempt + 1}", flush=True)
                return http_json(endpoint, data=payload, timeout=timeout)
            except Exception as exc:  # noqa: BLE001
                last_error = exc
                print(f"  failed: {exc}", flush=True)
                time.sleep(3)
        time.sleep(8)
    raise RuntimeError(f"Overpass failed: {last_error}")


def normalize_name(value: str) -> str:
    return (value or "").lower().replace("ё", "е").strip()


def as_polygonal(geom):
    geom = make_valid(geom)
    if geom.is_empty:
        return geom
    if geom.geom_type in {"Polygon", "MultiPolygon"}:
        return geom
    if geom.geom_type == "GeometryCollection":
        parts = [part for part in geom.geoms if part.geom_type in {"Polygon", "MultiPolygon"}]
        if not parts:
            return Polygon()
        return unary_union(parts)
    return geom.buffer(0)


def circle_polygon(lon: float, lat: float, radius_km: float = 1.6) -> Polygon:
    coords = []
    lat_rad = math.radians(lat)
    dlat = radius_km / 111.32
    dlon = radius_km / (111.32 * max(math.cos(lat_rad), 0.2))
    for i in range(48):
        angle = 2 * math.pi * i / 48
        coords.append((lon + dlon * math.cos(angle), lat + dlat * math.sin(angle)))
    coords.append(coords[0])
    return Polygon(coords)


def simplify_geom(geom, tolerance: float):
    simplified = geom.simplify(tolerance, preserve_topology=True)
    if simplified.geom_type in {"Polygon", "MultiPolygon", "GeometryCollection"}:
        return as_polygonal(simplified)
    return simplified


def round_coords(obj, ndigits: int = 5):
    if isinstance(obj, (float, int)):
        return round(float(obj), ndigits)
    if isinstance(obj, (list, tuple)):
        return [round_coords(item, ndigits) for item in obj]
    return obj


def feature(geom, properties: dict) -> dict:
    geo = mapping(geom)
    geo["coordinates"] = round_coords(geo["coordinates"])
    return {"type": "Feature", "properties": properties, "geometry": geo}


def stitch_rings(ways: list[list[tuple[float, float]]]) -> list[list[tuple[float, float]]]:
    unused = [list(way) for way in ways if len(way) >= 2]
    rings: list[list[tuple[float, float]]] = []
    while unused:
        current = unused.pop(0)
        changed = True
        while changed:
            changed = True
            found = False
            for i, way in enumerate(unused):
                if current[-1] == way[0]:
                    current.extend(way[1:])
                elif current[-1] == way[-1]:
                    current.extend(reversed(way[:-1]))
                elif current[0] == way[-1]:
                    current = way[:-1] + current
                elif current[0] == way[0]:
                    current = list(reversed(way[1:])) + current
                else:
                    continue
                unused.pop(i)
                found = True
                break
            changed = found
        rings.append(current)
    return rings


def relation_to_polygons(rel: dict) -> list[Polygon]:
    outers: list[list[tuple[float, float]]] = []
    inners: list[list[tuple[float, float]]] = []
    for member in rel.get("members", []):
        if member.get("type") != "way" or "geometry" not in member:
            continue
        coords = [(pt["lon"], pt["lat"]) for pt in member["geometry"]]
        if len(coords) < 2:
            continue
        if member.get("role") == "inner":
            inners.append(coords)
        else:
            outers.append(coords)
    rings = stitch_rings(outers)
    holes = stitch_rings(inners)
    polygons = []
    for ring in rings:
        if ring[0] != ring[-1]:
            ring = ring + [ring[0]]
        if len(ring) < 4:
            continue
        hole_rings = []
        poly = Polygon(ring)
        for hole in holes:
            closed = hole if hole[0] == hole[-1] else hole + [hole[0]]
            if len(closed) >= 4 and poly.contains(Point(closed[0])):
                hole_rings.append(closed)
        polygons.append(as_polygonal(Polygon(ring, hole_rings)))
    if polygons:
        return [poly for poly in polygons if not poly.is_empty]
    lines = [LineString(way) for way in outers if len(way) >= 2]
    return [as_polygonal(poly) for poly in polygonize(lines)]


def way_to_polygon(way: dict):
    geom = way.get("geometry") or []
    coords = [(pt["lon"], pt["lat"]) for pt in geom]
    if len(coords) < 4:
        return Polygon()
    if coords[0] != coords[-1]:
        coords.append(coords[0])
    return as_polygonal(Polygon(coords))


def centroid_of(geom, fallback: tuple[float, float] | None = None) -> tuple[float, float]:
    if geom and not geom.is_empty:
        point = geom.representative_point()
        return point.x, point.y
    if fallback:
        return fallback
    raise RuntimeError("Cannot compute centroid")


def fetch_place_geometries() -> dict[str, dict]:
    south, west, north, east = BBOX
    query = f"""
    [out:json][timeout:180];
    (
      relation["place"~"city|town"]({south},{west},{north},{east});
      way["place"~"city|town"]({south},{west},{north},{east});
      node["place"~"city|town"]({south},{west},{north},{east});
    );
    out geom;
    """
    data = overpass(query)
    by_name: dict[str, dict] = {}
    nodes: dict[str, dict] = {}

    def consider(name: str, payload: dict) -> None:
        key = normalize_name(name)
        current = by_name.get(key)
        rank = {"relation": 3, "way": 2, "node": 1, "fallback-circle": 0}
        if current is None or rank[payload["source"]] > rank[current["source"]]:
            by_name[key] = payload
        elif current["source"] == payload["source"] and payload["geom"].area > current["geom"].area:
            by_name[key] = payload

    for el in data.get("elements", []):
        tags = el.get("tags") or {}
        name = tags.get("name")
        if not name:
            continue
        if el["type"] == "relation":
            polygons = relation_to_polygons(el)
            if not polygons:
                continue
            geom = as_polygonal(unary_union(polygons))
            lon, lat = centroid_of(geom)
            consider(name, {"name": name, "geom": geom, "lon": lon, "lat": lat, "source": "relation", "osm": f"relation/{el['id']}"})
        elif el["type"] == "way":
            geom = way_to_polygon(el)
            if geom.is_empty:
                continue
            lon, lat = centroid_of(geom)
            consider(name, {"name": name, "geom": geom, "lon": lon, "lat": lat, "source": "way", "osm": f"way/{el['id']}"})
        elif el["type"] == "node":
            nodes[normalize_name(name)] = {
                "name": name,
                "lon": float(el["lon"]),
                "lat": float(el["lat"]),
                "osm": f"node/{el['id']}",
            }
    for key, node in nodes.items():
        if key not in by_name:
            by_name[key] = {
                "name": node["name"],
                "geom": circle_polygon(node["lon"], node["lat"]),
                "lon": node["lon"],
                "lat": node["lat"],
                "source": "node",
                "osm": node["osm"],
            }
    print(
        "place geometries:",
        sum(1 for item in by_name.values() if item["source"] == "relation"),
        "relations,",
        sum(1 for item in by_name.values() if item["source"] == "way"),
        "ways,",
        sum(1 for item in by_name.values() if item["source"] == "node"),
        "nodes",
        flush=True,
    )
    return by_name


def geometry_from_element(el: dict, name: str) -> dict | None:
    tags = el.get("tags") or {}
    if el["type"] == "relation":
        polygons = relation_to_polygons(el)
        if not polygons:
            return None
        geom = as_polygonal(unary_union(polygons))
        lon, lat = centroid_of(geom)
        return {"name": name, "geom": geom, "lon": lon, "lat": lat, "source": "relation", "osm": f"relation/{el['id']}"}
    if el["type"] == "way":
        geom = way_to_polygon(el)
        if geom.is_empty:
            return None
        lon, lat = centroid_of(geom)
        return {"name": name, "geom": geom, "lon": lon, "lat": lat, "source": "way", "osm": f"way/{el['id']}"}
    if el["type"] == "node":
        lon, lat = float(el["lon"]), float(el["lat"])
        return {
            "name": name,
            "geom": circle_polygon(lon, lat),
            "lon": lon,
            "lat": lat,
            "source": "node",
            "osm": f"node/{el['id']}",
        }
    return None


def fetch_osm_element(osm_type: str, osm_id: int) -> dict:
    query = f"""
    [out:json][timeout:90];
    {osm_type}({osm_id});
    out geom;
    """
    data = overpass(query, timeout=90)
    elements = data.get("elements") or []
    if not elements:
        raise RuntimeError(f"OSM {osm_type}/{osm_id} not found")
    return elements[0]


def fetch_named_fallback(name: str) -> dict | None:
    south, west, north, east = BBOX
    query = f"""
    [out:json][timeout:90];
    (
      relation["name"="{name}"]["type"="multipolygon"]({south},{west},{north},{east});
      way["name"="{name}"]["place"~"city|town"]({south},{west},{north},{east});
      node["name"="{name}"]["place"~"city|town"]({south},{west},{north},{east});
    );
    out geom;
    """
    data = overpass(query, timeout=90)
    best = None
    for el in data.get("elements", []):
        tags = el.get("tags") or {}
        if el["type"] == "relation" and tags.get("type") == "multipolygon":
            polygons = relation_to_polygons(el)
            if not polygons:
                continue
            geom = as_polygonal(unary_union(polygons))
            lon, lat = centroid_of(geom)
            candidate = {"name": name, "geom": geom, "lon": lon, "lat": lat, "source": "relation", "osm": f"relation/{el['id']}"}
        elif el["type"] == "way":
            geom = way_to_polygon(el)
            if geom.is_empty:
                continue
            lon, lat = centroid_of(geom)
            candidate = {"name": name, "geom": geom, "lon": lon, "lat": lat, "source": "way", "osm": f"way/{el['id']}"}
        elif el["type"] == "node":
            lon, lat = float(el["lon"]), float(el["lat"])
            candidate = {
                "name": name,
                "geom": circle_polygon(lon, lat),
                "lon": lon,
                "lat": lat,
                "source": "node",
                "osm": f"node/{el['id']}",
            }
        else:
            continue
        if best is None or candidate["geom"].area > best["geom"].area:
            best = candidate
    return best


def resolve_overlaps(cities: list[dict]) -> list[dict]:
    changed = True
    rounds = 0
    while changed and rounds < 8:
        changed = False
        rounds += 1
        for i in range(len(cities)):
            for j in range(i + 1, len(cities)):
                a = cities[i]["geom"]
                b = cities[j]["geom"]
                if a.is_empty or b.is_empty or not a.intersects(b):
                    continue
                inter = a.intersection(b)
                if inter.is_empty or inter.area < 1e-10:
                    continue
                cut_a = as_polygonal(a.difference(b.buffer(0.00008)))
                cut_b = as_polygonal(b.difference(a.buffer(0.00008)))
                if cut_a.is_empty:
                    cut_a = circle_polygon(cities[i]["lon"], cities[i]["lat"], 1.1)
                    cities[i]["source"] = "fallback-circle"
                if cut_b.is_empty:
                    cut_b = circle_polygon(cities[j]["lon"], cities[j]["lat"], 1.1)
                    cities[j]["source"] = "fallback-circle"
                cities[i]["geom"] = simplify_geom(cut_a, 0.00012)
                cities[j]["geom"] = simplify_geom(cut_b, 0.00012)
                changed = True
                print(f"  resolved overlap: {cities[i]['name']} / {cities[j]['name']}", flush=True)
    leftovers = []
    for i in range(len(cities)):
        for j in range(i + 1, len(cities)):
            inter = cities[i]["geom"].intersection(cities[j]["geom"])
            if not inter.is_empty and inter.area >= 1e-10:
                leftovers.append((cities[i]["name"], cities[j]["name"], inter.area))
    if leftovers:
        raise RuntimeError(f"Overlaps remain: {leftovers}")
    print(f"Overlap check passed after {rounds} round(s)", flush=True)
    return cities


def fetch_cities() -> list[dict]:
    places = fetch_place_geometries()
    cities = []
    missing = []
    for index, name in enumerate(CITIES, start=1):
        item = places.get(normalize_name(name))
        if item is None:
            missing.append(name)
            continue
        geom = simplify_geom(item["geom"], 0.00025)
        source = item["source"] if item["source"] != "node" else "fallback-circle"
        cities.append(
            {
                "id": f"city-{index:02d}",
                "name": name,
                "lon": item["lon"],
                "lat": item["lat"],
                "source": source,
                "osm": item["osm"],
                "geom": geom,
            }
        )
        print(f"[{index:02d}/{len(CITIES)}] {name}: {source} {item['osm']}", flush=True)

    for name in missing:
        print(f"fallback lookup: {name}", flush=True)
        item = fetch_named_fallback(name)
        time.sleep(1)
        if item is None:
            raise RuntimeError(f"City geometry not found: {name}")
        index = CITIES.index(name) + 1
        source = item["source"] if item["source"] != "node" else "fallback-circle"
        cities.append(
            {
                "id": f"city-{index:02d}",
                "name": name,
                "lon": item["lon"],
                "lat": item["lat"],
                "source": source,
                "osm": item["osm"],
                "geom": simplify_geom(item["geom"], 0.00025),
            }
        )
        print(f"  {name}: {source} {item['osm']}", flush=True)

    for extra in EXTRA_PLACES:
        print(f"extra place: {extra['name']} {extra['osm_type']}/{extra['osm_id']}", flush=True)
        element = fetch_osm_element(extra["osm_type"], extra["osm_id"])
        time.sleep(1)
        item = geometry_from_element(element, extra["name"])
        if item is None:
            raise RuntimeError(f"Place geometry not found: {extra['name']}")
        source = item["source"] if item["source"] != "node" else "fallback-circle"
        cities.append(
            {
                "id": extra["id"],
                "name": extra["name"],
                "lon": item["lon"],
                "lat": item["lat"],
                "source": source,
                "osm": item["osm"],
                "geom": simplify_geom(item["geom"], 0.00025),
            }
        )
        print(f"  {extra['name']}: {source} {item['osm']}", flush=True)

    cities.sort(key=lambda city: city["id"])
    if len(cities) != PLACE_COUNT:
        raise RuntimeError(f"Expected {PLACE_COUNT} places, got {len(cities)}")
    return resolve_overlaps(cities)


def direction_color(name: str) -> str:
    return DIRECTION_COLORS.get(name, "#455a64")


def canonical_rail_name(name: str) -> str | None:
    lowered = normalize_name(name)
    if any(marker in lowered for marker in DROP_RAIL_MARKERS):
        return None
    if name in DIRECTION_COLORS:
        return name
    for key, direction in DIRECTION_KEYS.items():
        if key in lowered:
            return direction
    if lowered in {"", "железная дорога"}:
        return "Железная дорога"
    return "Железная дорога"


def line_parts(geom) -> list[LineString]:
    if geom is None or geom.is_empty:
        return []
    if geom.geom_type == "LineString":
        return [geom]
    if geom.geom_type == "MultiLineString":
        return [part for part in geom.geoms if not part.is_empty]
    if geom.geom_type == "GeometryCollection":
        parts: list[LineString] = []
        for part in geom.geoms:
            parts.extend(line_parts(part))
        return parts
    return []


def merge_rail_lines(lines: list[LineString]) -> list[LineString]:
    if not lines:
        return []
    merged = linemerge(MultiLineString(lines)) if len(lines) > 1 else lines[0]
    simplified = merged.simplify(0.0012, preserve_topology=True)
    return [geom for geom in line_parts(simplified) if geom.length >= 0.01]


def assign_unnamed_tracks(
    named: dict[str, list[LineString]],
    unnamed: list[LineString],
    ring_lines: list[LineString],
) -> dict[str, list[LineString]]:
    kept = {name: list(lines) for name, lines in named.items()}
    pending = list(unnamed)
    seeds = [Point(lon, lat) for lon, lat in LENINGRAD_SEEDS]
    leningrad_seeds = []
    rest = []
    for line in pending:
        if line.centroid.y > 55.88 and min(line.distance(seed) for seed in seeds) < 0.02:
            leningrad_seeds.append(line)
        else:
            rest.append(line)
    kept.setdefault("Ленинградское направление", []).extend(leningrad_seeds)
    pending = rest
    ring = unary_union(ring_lines) if ring_lines else None

    for _ in range(12):
        unions = {name: unary_union(lines) for name, lines in kept.items() if lines}
        next_pending = []
        attached = False
        for line in pending:
            best_name = None
            best_distance = 1e9
            for name, geom in unions.items():
                distance = line.distance(geom)
                if distance < best_distance:
                    best_distance = distance
                    best_name = name
            ring_distance = line.distance(ring) if ring is not None else 1e9
            if best_name and best_distance <= SNAP_DEGREES and best_distance <= ring_distance + 0.001:
                kept.setdefault(best_name, []).append(line)
                attached = True
            else:
                next_pending.append(line)
        pending = next_pending
        if not attached:
            break
    return kept


def railways_from_named_lines(grouped: dict[str, list[LineString]]) -> dict:
    named: dict[str, list[LineString]] = {name: [] for name in DIRECTION_COLORS}
    unnamed: list[LineString] = []
    rings: list[LineString] = []
    for raw_name, lines in grouped.items():
        canonical = canonical_rail_name(raw_name)
        if canonical is None:
            rings.extend(lines)
            continue
        if canonical == "Железная дорога":
            unnamed.extend(lines)
            continue
        named.setdefault(canonical, []).extend(lines)

    assigned = assign_unnamed_tracks(named, unnamed, rings)
    features = []
    for name, lines in assigned.items():
        if name not in DIRECTION_COLORS:
            continue
        for geom in merge_rail_lines(lines):
            features.append(feature(geom, {"name": name, "kind": "rail", "color": DIRECTION_COLORS[name]}))
    print(f"Railway features: {len(features)}", flush=True)
    return {"type": "FeatureCollection", "features": features}


def ways_to_lines(elements: list[dict]) -> list[LineString]:
    lines = []
    for el in elements:
        if el.get("type") != "way":
            continue
        geom = el.get("geometry") or []
        if len(geom) < 2:
            continue
        coords = [(pt["lon"], pt["lat"]) for pt in geom]
        line = LineString(coords)
        if line.length > 0:
            lines.append(line)
    return lines


def relation_to_polygons_safe(rel: dict):
    polygons = relation_to_polygons(rel)
    if not polygons:
        raise RuntimeError(f"Failed to build polygon for relation {rel.get('id')}")
    return unary_union(polygons)


def fetch_region() -> dict:
    query = """
    [out:json][timeout:180];
    relation["boundary"="administrative"]["admin_level"="4"]["name"="Московская область"];
    out geom;
    """
    data = overpass(query)
    geom = simplify_geom(as_polygonal(relation_to_polygons_safe(data["elements"][0])), 0.001)
    moscow_query = """
    [out:json][timeout:180];
    relation["boundary"="administrative"]["admin_level"="4"]["name"="Москва"];
    out geom;
    """
    moscow_data = overpass(moscow_query)
    moscow = simplify_geom(as_polygonal(relation_to_polygons_safe(moscow_data["elements"][0])), 0.001)
    return {
        "type": "FeatureCollection",
        "features": [
            feature(geom, {"name": "Московская область", "kind": "region"}),
            feature(moscow, {"name": "Москва", "kind": "moscow"}),
        ],
    }


def fetch_stations() -> list[dict]:
    south, west, north, east = BBOX
    query = f"""
    [out:json][timeout:180];
    (
      node["railway"="station"]({south},{west},{north},{east});
      node["railway"="halt"]({south},{west},{north},{east});
    );
    out;
    """
    data = overpass(query, timeout=180)
    Path("/tmp/osm-stations.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    stations = []
    for el in data.get("elements", []):
        tags = el.get("tags") or {}
        name = tags.get("name")
        if not name or tags.get("railway") not in {"station", "halt"}:
            continue
        if tags.get("station") == "subway" or tags.get("subway") == "yes" or tags.get("train") == "no":
            continue
        stations.append(
            {
                "name": name,
                "lon": round(el["lon"], 5),
                "lat": round(el["lat"], 5),
                "kind": tags.get("railway"),
            }
        )
    stations.sort(key=lambda item: (item["name"], item["lat"], item["lon"]))
    return stations


def fetch_railways() -> dict:
    south, west, north, east = BBOX
    query = f"""
    [out:json][timeout:180];
    (
      way["railway"="rail"]["usage"~"main|branch"]["service"!~"."]({south},{west},{north},{east});
    );
    out geom tags;
    """
    data = overpass(query, timeout=180)
    raw_path = Path("/tmp/osm-rails.json")
    raw_path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    schematic = importlib.machinery.SourceFileLoader(
        "schematic_railways",
        str(ROOT / "scripts" / "schematic-railways.py"),
    ).load_module()
    grouped = schematic.group_direction_lines(data.get("elements", []))
    return schematic.railways_feature_collection(grouped)


def write_json(path: Path, payload: dict | list) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"Wrote {path} ({path.stat().st_size} bytes)", flush=True)


def main() -> None:
    DATA.mkdir(parents=True, exist_ok=True)
    cities = fetch_cities()
    city_fc = {
        "type": "FeatureCollection",
        "features": [
            feature(
                city["geom"],
                {
                    "id": city["id"],
                    "name": city["name"],
                    "lon": round(city["lon"], 5),
                    "lat": round(city["lat"], 5),
                    "source": city["source"],
                    "osm": city["osm"],
                },
            )
            for city in cities
        ],
    }
    write_json(DATA / "cities.geojson", city_fc)
    write_json(DATA / "region.geojson", fetch_region())
    write_json(DATA / "stations.json", fetch_stations())
    write_json(DATA / "railways.geojson", fetch_railways())


if __name__ == "__main__":
    main()
