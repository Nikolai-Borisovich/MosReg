#!/usr/bin/env python3
"""Download Moscow Oblast city outlines, railways and region border from OSM."""

from __future__ import annotations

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
BBOX = (54.20, 35.10, 56.98, 40.25)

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

DIRECTION_COLORS = {
    "ленинград": "#2e7d32",
    "савёлов": "#f9a825",
    "савелов": "#f9a825",
    "ярослав": "#6d4c41",
    "горьков": "#c62828",
    "казан": "#ad1457",
    "рязан": "#6a1b9a",
    "павелец": "#00838f",
    "курск": "#ef6c00",
    "киев": "#1565c0",
    "смоленск": "#283593",
    "белорус": "#283593",
    "риж": "#00897b",
}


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

    cities.sort(key=lambda city: city["id"])
    if len(cities) != 74:
        raise RuntimeError(f"Expected 74 cities, got {len(cities)}")
    return resolve_overlaps(cities)


def direction_color(name: str) -> str:
    lowered = normalize_name(name)
    for key, color in DIRECTION_COLORS.items():
        if key in lowered:
            return color
    return "#455a64"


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
    grouped: dict[str, list[LineString]] = {}
    for el in data.get("elements", []):
        tags = el.get("tags") or {}
        name = tags.get("name") or tags.get("ref") or "Железная дорога"
        grouped.setdefault(name, []).extend(ways_to_lines([el]))

    features = []
    for name, lines in grouped.items():
        merged = linemerge(MultiLineString(lines)) if len(lines) > 1 else lines[0]
        simplified = merged.simplify(0.0012, preserve_topology=True)
        geoms = [simplified] if simplified.geom_type == "LineString" else list(getattr(simplified, "geoms", []))
        for geom in geoms:
            if geom.is_empty or geom.length < 0.01:
                continue
            features.append(feature(geom, {"name": name, "kind": "rail", "color": direction_color(name)}))
    print(f"Railway features: {len(features)}", flush=True)
    return {"type": "FeatureCollection", "features": features}


def write_json(path: Path, payload: dict) -> None:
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
    write_json(DATA / "railways.geojson", fetch_railways())


if __name__ == "__main__":
    main()
