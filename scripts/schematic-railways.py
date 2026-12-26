#!/usr/bin/env python3
"""Build schematic suburban railway lines: one smooth corridor per direction."""

from __future__ import annotations

import json
import math
from collections import defaultdict
from pathlib import Path

import numpy as np
from shapely.geometry import LineString, MultiLineString, Point, mapping, shape
from shapely.ops import linemerge, nearest_points, substring, unary_union
from shapely.strtree import STRtree

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"

LAT0 = 55.75
MX = 111320 * math.cos(math.radians(LAT0))
MY = 110540
PIX = 28.0
# Keep suburban corridors through the added neighbour cities, without running on to Vyazma or Tula's far approaches.
RAIL_WINDOW = (54.08, 34.92, 56.99, 40.50)
DESTINATION_TERMINALS = {
    "Горьковское направление": (40.41999, 56.12953),
    "Смоленское направление": (34.98542, 55.54370),
    "Курское направление": (37.57726, 54.19985),
}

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
DIRECTION_KEYS = (
    ("ленинград", "Ленинградское направление"),
    ("октябрьск", "Ленинградское направление"),
    ("савелов", "Савёловское направление"),
    ("ярослав", "Ярославское направление"),
    ("горьков", "Горьковское направление"),
    ("московско-казанский", "Рязанское направление"),
    ("московcко-казанский", "Рязанское направление"),
    ("казан", "Казанское направление"),
    ("рязан", "Рязанское направление"),
    ("голутвин", "Рязанское направление"),
    ("раменск", "Рязанское направление"),
    ("озёр", "Рязанское направление"),
    ("озер", "Рязанское направление"),
    ("павелец", "Павелецкое направление"),
    ("курск", "Курское направление"),
    ("киев", "Киевское направление"),
    ("смоленск", "Смоленское направление"),
    ("белорус", "Смоленское направление"),
    ("усов", "Смоленское направление"),
    ("риж", "Рижское направление"),
    ("дрезн", "Горьковское направление"),
)
DROP_MARKERS = (
    "малое кольцо",
    "большое кольцо",
    "московское центральное кольцо",
    "мцк",
    "бмо",
    "алексеевск",
    "соединительная линия",
    "соединительная ветвь",
    "соединительная ветка",
    "мцд",
    "ссв ",
    "патриот",
    "промжелдортранс",
    "южный порт",
    "ореховская петля",
    "неверовский мост",
    "калуга - тула",
    "калуга — тула",
    "тула-сухиничи",
    "калуга-ряжск",
    "ивановский ход",
)
LENINGRAD_SEEDS = ((37.6543, 55.7774), (37.454, 55.894), (36.987, 56.191), (36.697, 56.342))
DIRECTION_SEEDS = {
    "Ленинградское направление": LENINGRAD_SEEDS,
    "Савёловское направление": ((37.589, 55.796), (37.520, 56.010), (37.510, 56.338)),
    "Ярославское направление": ((37.657, 55.778), (37.762, 55.915), (37.839, 56.012), (38.137, 56.302)),
    "Горьковское направление": ((37.663, 55.758), (37.680, 55.748), (37.730, 55.733), (37.795, 55.740), (38.202, 55.730), (38.465, 55.732), (38.674, 55.776)),
    "Казанское направление": ((37.660, 55.774), (37.705, 55.781), (37.722, 55.750), (37.741, 55.745), (37.764, 55.736), (37.897, 55.682), (37.933, 55.673), (38.446, 55.609), (40.005, 55.542)),
    "Рязанское направление": ((37.660, 55.774), (37.705, 55.781), (37.722, 55.750), (37.741, 55.745), (37.764, 55.736), (37.897, 55.682), (37.955, 55.655), (38.226, 55.565), (38.56134, 55.42673), (38.65597, 55.40589), (38.70194, 55.31299), (38.805, 55.086), (39.713, 54.634)),
    "Павелецкое направление": ((37.641, 55.729), (37.770, 55.430), (37.850, 55.150)),
    "Курское направление": ((37.663, 55.758), (37.610, 55.430), (37.452, 54.935)),
    "Киевское направление": ((37.563, 55.742), (37.450, 55.650), (37.280, 55.620)),
    "Смоленское направление": ((37.580, 55.776), (37.282, 55.672), (36.033, 55.494)),
    "Рижское направление": ((37.632, 55.795), (37.520, 55.812), (37.185, 55.842), (35.936, 55.994)),
}
DIRECTION_WAYPOINTS = {
    "Ленинградское направление": ((37.6543, 55.7774), (37.6406, 55.7926), (37.6032, 55.8175), (37.5788, 55.83735), (37.454, 55.894), (36.712, 56.331), (35.667, 56.987)),
    "Савёловское направление": ((37.589, 55.796), (37.510, 56.338), (37.597, 57.038)),
    "Ярославское направление": ((37.657, 55.778), (37.652, 55.802), (37.663, 55.814), (37.683, 55.863), (37.762, 55.915), (37.839, 56.012), (37.931, 56.137), (38.137, 56.302), (38.703, 56.397), (39.301, 57.052)),
    "Горьковское направление": ((37.663, 55.758), (37.680, 55.748), (37.730, 55.733), (37.764, 55.734), (37.795, 55.740), (37.856, 55.752), (38.121, 55.753), (38.202, 55.730), (38.347, 55.721), (38.465, 55.732), (38.674, 55.776), (38.976, 55.795), (40.184, 56.062), (40.420, 56.130)),
    "Казанское направление": ((37.660, 55.774), (37.705, 55.781), (37.721, 55.764), (37.722, 55.750), (37.741, 55.745), (37.764, 55.736), (37.817, 55.716), (37.897, 55.682), (37.933, 55.673), (38.001, 55.668), (38.446, 55.609), (38.922, 55.573), (40.005, 55.542)),
    "Рязанское направление": ((37.660, 55.774), (37.705, 55.781), (37.721, 55.764), (37.722, 55.750), (37.741, 55.745), (37.764, 55.736), (37.817, 55.716), (37.897, 55.682), (37.923, 55.669), (37.955, 55.655), (38.226, 55.565), (38.56134, 55.42673), (38.65597, 55.40589), (38.70194, 55.31299), (38.805, 55.086), (39.713, 54.634)),
    "Павелецкое направление": ((37.641, 55.729), (37.770, 55.430), (38.191, 54.141)),
    "Курское направление": ((37.663, 55.758), (37.565, 55.432), (37.452, 54.935), (37.686, 54.187), (37.577, 54.200)),
    "Киевское направление": ((37.563, 55.742), (37.450, 55.650), (35.373, 54.122)),
    "Смоленское направление": ((37.580, 55.776), (37.282, 55.672), (36.033, 55.494), (35.064, 55.531), (34.985, 55.544)),
    "Рижское направление": ((37.632, 55.795), (37.185, 55.842), (35.936, 55.994), (35.076, 56.107)),
}
BRANCH_WAYPOINTS = {
    "Ярославское направление": (
        ((37.762, 55.915), (37.861, 55.926), (38.063, 55.897), (38.198, 55.843), (38.234, 55.813), (38.274, 55.780), (38.363, 55.754), (38.465, 55.732)),
        ((37.861, 55.926), (37.900, 55.948), (37.939, 55.965), (38.044, 55.963)),
        ((37.931, 56.137), (38.136, 56.109)),
    ),
    "Горьковское направление": (
        ((38.465, 55.732), (38.469, 55.769), (38.461, 55.787), (38.455, 55.801), (38.444, 55.851), (38.468, 55.872)),
        ((38.465, 55.732), (38.854, 55.748)),
        ((38.674, 55.776), (38.788, 55.883)),
    ),
    "Казанское направление": (
        ((38.92156, 55.57314), (38.91712, 55.47823), (38.94332, 55.44413), (39.00895, 55.39074), (39.03191, 55.37486)),
    ),
    "Рязанское направление": (
        ((38.805, 55.086), (38.567, 54.861)),
        ((38.70194, 55.31299), (38.81121, 55.34007), (38.88893, 55.33902), (39.00895, 55.39074), (39.03191, 55.37486)),
    ),
    "Киевское направление": (
        ((36.481, 55.008), (36.319, 54.807), (36.152, 54.641), (36.279, 54.533)),
    ),
}
APPROACH_CORRIDORS = {
    "Ленинградское направление": (
        (37.6543, 55.7774),
        (37.6406, 55.7926),
        (37.6032, 55.8175),
        (37.5788, 55.83735),
        (37.454, 55.894),
    ),
    "Ярославское направление": (
        (37.657, 55.778),
        (37.663, 55.814),
        (37.683, 55.863),
        (37.725, 55.889),
        (37.762, 55.915),
        (37.839, 56.012),
    ),
    "Рязанское направление": (
        (37.660, 55.774),
        (37.705, 55.781),
        (37.721, 55.764),
        (37.722, 55.750),
        (37.741, 55.745),
        (37.764, 55.736),
        (37.817, 55.716),
        (37.897, 55.682),
        (37.955, 55.655),
        (38.226, 55.565),
        (38.56134, 55.42673),
        (38.65597, 55.40589),
        (38.70194, 55.31299),
        (38.805, 55.086),
        (39.200, 54.780),
        (39.713, 54.634),
    ),
    "Казанское направление": (
        (37.660, 55.774),
        (37.705, 55.781),
        (37.721, 55.764),
        (37.722, 55.750),
        (37.741, 55.745),
        (37.764, 55.736),
        (37.897, 55.682),
        (37.933, 55.673),
        (38.001, 55.668),
        (38.446, 55.609),
        (38.922, 55.573),
        (40.005, 55.542),
    ),
    "Горьковское направление": (
        (37.663, 55.758),
        (37.680, 55.748),
        (37.730, 55.733),
        (37.764, 55.734),
        (37.795, 55.740),
        (37.900, 55.745),
        (38.121, 55.753),
        (38.202, 55.730),
        (38.347, 55.721),
        (38.465, 55.732),
        (38.674, 55.776),
    ),
    "Савёловское направление": (
        (37.588, 55.794),
        (37.575, 55.830),
        (37.560, 55.870),
        (37.545, 55.900),
    ),
}
GROW_MARKERS = (
    "путь",
    "ветвь",
    "ветка",
    "на москву",
    "съезд",
    "транссиб",
)
SEED_GEOJSON = Path("/tmp/railways-prev.geojson")


def normalize_name(value: str) -> str:
    return (value or "").lower().replace("ё", "е").strip()


def feature(geom, properties: dict) -> dict:
    return {"type": "Feature", "properties": properties, "geometry": mapping(geom)}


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


def to_meters(line: LineString) -> LineString:
    return LineString([(x * MX, y * MY) for x, y in line.coords])


def to_degrees(line: LineString) -> LineString:
    return LineString([(x / MX, y / MY) for x, y in line.coords])


def length_m(line: LineString) -> float:
    return to_meters(line).length


def ways_to_named_lines(elements: list[dict]) -> list[tuple[str, LineString]]:
    items = []
    for el in elements:
        if el.get("type") != "way":
            continue
        geom = el.get("geometry") or []
        if len(geom) < 2:
            continue
        coords = [(pt["lon"], pt["lat"]) for pt in geom]
        line = LineString(coords)
        if line.length == 0:
            continue
        tags = el.get("tags") or {}
        name = tags.get("name") or tags.get("ref") or ""
        items.append((name, line))
    return items


def dropped_name(name: str) -> bool:
    lowered = normalize_name(name)
    return any(marker in lowered for marker in DROP_MARKERS)


def named_direction(name: str) -> str | None:
    lowered = normalize_name(name)
    if not lowered or dropped_name(name):
        return None
    for key, direction in DIRECTION_KEYS:
        if key in lowered:
            return direction
    return None


def growable_name(name: str) -> bool:
    lowered = normalize_name(name)
    if dropped_name(name):
        return False
    if named_direction(name):
        return False
    if lowered in {"", "железная дорога", "1", "2", "4"}:
        return True
    return any(marker in lowered for marker in GROW_MARKERS)


def load_seed_lines() -> dict[str, list[LineString]]:
    seeds = {name: [] for name in DIRECTION_COLORS}
    if SEED_GEOJSON.exists():
        data = json.loads(SEED_GEOJSON.read_text(encoding="utf-8"))
        for feat in data.get("features", []):
            name = (feat.get("properties") or {}).get("name")
            if name in seeds:
                seeds[name].extend(line_parts(shape(feat["geometry"])))
    for name, points in DIRECTION_SEEDS.items():
        terminal = Point(points[0])
        if seeds[name]:
            union = unary_union(seeds[name])
            nearest = union.interpolate(union.project(terminal))
            if terminal.distance(nearest) > 0.01:
                seeds[name].append(LineString([(terminal.x, terminal.y), (nearest.x, nearest.y)]))
        for lon, lat in points:
            seeds[name].append(LineString([(lon, lat), (lon + 0.0003, lat + 0.0003)]))
    for name, coords in APPROACH_CORRIDORS.items():
        seeds[name].append(LineString(coords))
    return seeds


def track_samples(line: LineString, count: int = 7) -> list[Point]:
    if line.length == 0:
        return [Point(line.coords[0])]
    return [line.interpolate(i / (count - 1), normalized=True) for i in range(count)]


def corridor_distance(line: LineString, corridor) -> float:
    return max(point.distance(corridor) for point in track_samples(line))


def clip_rail_elements(elements: list[dict]) -> list[dict]:
    south, west, north, east = RAIL_WINDOW
    clipped = []
    for el in elements:
        geom = el.get("geometry") or []
        if any(west <= pt["lon"] <= east and south <= pt["lat"] <= north for pt in geom):
            clipped.append(el)
    return clipped


def group_direction_lines(elements: list[dict], seed_lines: dict[str, list[LineString]] | None = None) -> dict[str, list[LineString]]:
    elements = clip_rail_elements(elements)
    named: dict[str, list[LineString]] = {name: [] for name in DIRECTION_COLORS}
    candidates: list[tuple[str, LineString]] = []
    for name, line in ways_to_named_lines(elements):
        if dropped_name(name):
            continue
        direction = named_direction(name)
        if direction:
            named[direction].append(line)
        candidates.append((name, line))

    seeds = seed_lines or load_seed_lines()
    corridors = {}
    for name in DIRECTION_COLORS:
        parts = list(seeds.get(name) or []) + named[name]
        if parts:
            corridors[name] = unary_union(parts)
    # Старые линии Горьковского направления местами захватывают Ярославский ход у вокзала.
    if "Горьковское направление" in corridors:
        approach = LineString(APPROACH_CORRIDORS["Ярославское направление"])
        cleaned = [
            line
            for line in (seeds.get("Горьковское направление") or [])
            if corridor_distance(line, approach) > 0.0045
        ]
        named["Горьковское направление"] = [
            line
            for line in named["Горьковское направление"]
            if corridor_distance(line, approach) > 0.0045
        ]
        cleaned = [line for line in cleaned if line.centroid.y <= 56.18]
        named["Горьковское направление"] = [
            line for line in named["Горьковское направление"] if line.centroid.y <= 56.18
        ]
        corridors["Горьковское направление"] = unary_union(cleaned + named["Горьковское направление"])

    assigned = {name: [] for name in DIRECTION_COLORS}
    for raw_name, line in candidates:
        hinted = named_direction(raw_name)
        best_name = None
        best_distance = 1e9
        for name, corridor in corridors.items():
            distance = corridor_distance(line, corridor)
            if distance < best_distance:
                best_distance = distance
                best_name = name
        if hinted and (best_name is None or corridor_distance(line, corridors.get(hinted, corridors[hinted])) <= 0.004 or best_distance > 0.0024):
            assigned[hinted].append(line)
            continue
        if best_name and best_distance <= 0.0024:
            assigned[best_name].append(line)

    # Fill short corridor holes, such as junction tracks named only as path numbers.
    for name, lines in assigned.items():
        if not lines:
            continue
        union = unary_union(lines)
        extra = []
        for raw_name, line in candidates:
            if line in lines:
                continue
            if line.distance(union) > 0.012:
                continue
            if corridor_distance(line, union) > 0.012:
                continue
            nearer_other = False
            for other, corridor in corridors.items():
                if other == name:
                    continue
                if corridor_distance(line, corridor) + 0.0004 < corridor_distance(line, union):
                    nearer_other = True
                    break
            if not nearer_other:
                extra.append(line)
        assigned[name].extend(extra)

    pending = []
    claimed = {id(line) for lines in assigned.values() for line in lines}
    for raw_name, line in candidates:
        if id(line) in claimed:
            continue
        if growable_name(raw_name) or named_direction(raw_name) is None:
            pending.append(line)
    for _ in range(16):
        unions = {name: unary_union(lines) for name, lines in assigned.items() if lines}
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
            if best_name and best_distance <= 0.0016:
                assigned[best_name].append(line)
                attached = True
            else:
                next_pending.append(line)
        pending = next_pending
        if not attached:
            break

    # Севернее 56.18° Транссиб и безымянные пути относятся к Ярославскому ходу, а не к Горьковскому.
    yar = assigned.setdefault("Ярославское направление", [])
    gor = assigned.get("Горьковское направление", [])
    moved = []
    kept_gor = []
    for line in gor:
        if line.centroid.y > 56.18 and line.centroid.x > 37.75:
            moved.append(line)
        else:
            kept_gor.append(line)
    assigned["Горьковское направление"] = kept_gor
    yar.extend(moved)
    claimed = {id(line) for lines in assigned.values() for line in lines}
    for raw_name, line in candidates:
        if id(line) in claimed:
            continue
        if line.centroid.y > 56.18 and line.centroid.x > 37.75 and (growable_name(raw_name) or named_direction(raw_name) is None):
            yar.append(line)

    reclaim_yaroslavl(assigned, candidates)
    reclaim_monino_fryazevo(assigned, candidates)
    attach_terminal_tracks(assigned, candidates)
    split_kazan_ryazan(assigned, candidates)
    grow_direction_along(
        assigned,
        candidates,
        "Рязанское направление",
        LineString(
            (
                (38.805, 55.086),
                (39.079, 54.974),
                (39.250, 54.870),
                (39.450, 54.760),
                (39.713, 54.634),
            )
        ),
    )
    grow_direction_along(
        assigned,
        candidates,
        "Рязанское направление",
        LineString(((38.805, 55.086), (38.700, 54.980), (38.567, 54.861))),
    )
    trim_ozery_terminal(assigned)
    trim_zaraysk_branch(assigned)
    grow_direction_along(
        assigned,
        candidates,
        "Казанское направление",
        LineString(((37.897, 55.682), (37.933, 55.673), (38.001, 55.668))),
    )
    attach_yegoryevsk_branches(assigned, elements)
    return {name: lines for name, lines in assigned.items() if lines}


YEGORYEVSK_KAZAN = (
    (38.92156, 55.57314),
    (38.91712, 55.47823),
    (38.94332, 55.44413),
    (39.00895, 55.39074),
    (39.03191, 55.37486),
)
YEGORYEVSK_RYAZAN = (
    (38.70194, 55.31299),
    (38.81121, 55.34007),
    (38.88893, 55.33902),
    (39.00895, 55.39074),
    (39.03191, 55.37486),
)


def attach_yegoryevsk_branches(assigned: dict[str, list[LineString]], elements: list[dict]) -> None:
    kazan_branch = LineString(YEGORYEVSK_KAZAN)
    ryazan_branch = LineString(YEGORYEVSK_RYAZAN)
    kazan_main = LineString(DIRECTION_WAYPOINTS["Казанское направление"])
    ryazan_main = LineString(DIRECTION_WAYPOINTS["Рязанское направление"])
    terminal = Point(39.03191, 55.37486)
    kazan = assigned.setdefault("Казанское направление", [])
    ryazan = assigned.setdefault("Рязанское направление", [])
    berendino = Point(38.80928, 55.41037)
    for _name, line in ways_to_named_lines(elements):
        on_kazan = corridor_distance(line, kazan_branch) <= 0.014
        on_ryazan = corridor_distance(line, ryazan_branch) <= 0.014
        if not on_kazan and not on_ryazan:
            continue
        near_terminal = line.distance(terminal) <= 0.02
        kazan_branch_dist = corridor_distance(line, kazan_branch)
        ryazan_branch_dist = corridor_distance(line, ryazan_branch)
        west_of_voskresensk = line.centroid.x < 38.69 and line.centroid.y > 55.33
        if west_of_voskresensk:
            continue
        nearer_berendino = line.distance(berendino) + 0.004 < line.distance(ryazan_branch)
        if on_kazan and (near_terminal or kazan_branch_dist + 0.001 < corridor_distance(line, kazan_main)):
            kazan.append(line)
        if on_ryazan and nearer_berendino:
            continue
        if on_ryazan and (near_terminal or ryazan_branch_dist + 0.001 < corridor_distance(line, ryazan_main)):
            ryazan.append(line)


def trim_ozery_terminal(assigned: dict[str, list[LineString]]) -> None:
    ozery = Point(38.56691, 54.86107)
    continuation = LineString(
        (
            (38.56691, 54.86107),
            (38.48918, 54.69717),
            (38.62010, 54.54510),
            (38.72330, 54.45861),
            (39.01490, 54.22247),
            (39.08080, 54.08784),
        )
    )
    main = LineString(DIRECTION_WAYPOINTS["Рязанское направление"])
    kept = []
    for line in assigned.get("Рязанское направление", []):
        south_of_ozery = line.centroid.y < ozery.y - 0.004
        on_continuation = corridor_distance(line, continuation) <= 0.02
        nearer_continuation = corridor_distance(line, continuation) + 0.002 < corridor_distance(line, main)
        if south_of_ozery and on_continuation and nearer_continuation:
            continue
        kept.append(line)
    assigned["Рязанское направление"] = kept


def trim_zaraysk_branch(assigned: dict[str, list[LineString]]) -> None:
    branch = LineString(
        (
            (39.03335, 54.98429),
            (38.98000, 54.93000),
            (38.93000, 54.86000),
            (38.90319, 54.79902),
            (38.88318, 54.76856),
        )
    )
    main = LineString(DIRECTION_WAYPOINTS["Рязанское направление"])
    kept = []
    for line in assigned.get("Рязанское направление", []):
        on_branch = corridor_distance(line, branch) <= 0.018
        nearer_branch = corridor_distance(line, branch) + 0.002 < corridor_distance(line, main)
        if on_branch and nearer_branch:
            continue
        kept.append(line)
    assigned["Рязанское направление"] = kept


def grow_direction_along(assigned, candidates, direction: str, corridor: LineString, max_dist=0.018) -> None:
    lines = assigned.setdefault(direction, [])
    line_ids = {id(line) for line in lines}
    owners = {}
    for other, group in assigned.items():
        for line in group:
            owners[id(line)] = other
    pool = []
    seen = set()
    for raw_name, line in candidates:
        if id(line) in seen or dropped_name(raw_name):
            continue
        if line.distance(corridor) <= max_dist or corridor_distance(line, corridor) <= max_dist:
            pool.append(line)
            seen.add(id(line))
    changed = True
    guard = 0
    while changed and guard < 20:
        guard += 1
        changed = False
        union = unary_union(lines) if lines else corridor
        for line in pool:
            if id(line) in line_ids:
                continue
            if line.distance(union) > 0.012 and line.distance(corridor) > 0.008:
                continue
            owner = owners.get(id(line))
            if owner and owner not in {direction, "Горьковское направление", "Казанское направление"}:
                continue
            lines.append(line)
            line_ids.add(id(line))
            if owner and owner != direction:
                assigned[owner] = [item for item in assigned[owner] if item is not line]
            owners[id(line)] = direction
            changed = True


def attach_terminal_tracks(assigned: dict[str, list[LineString]], candidates: list[tuple[str, LineString]]) -> None:
    for direction, seeds in DIRECTION_SEEDS.items():
        terminal = Point(seeds[0])
        lines = assigned.setdefault(direction, [])
        ids = {id(line) for line in lines}
        for raw_name, line in candidates:
            if dropped_name(raw_name) or id(line) in ids:
                continue
            if line.distance(terminal) <= 0.012:
                lines.append(line)
                ids.add(id(line))
    fryazevo = Point(38.46504, 55.73234)
    yar = assigned.setdefault("Ярославское направление", [])
    yar_ids = {id(line) for line in yar}
    for raw_name, line in candidates:
        if dropped_name(raw_name) or id(line) in yar_ids:
            continue
        if line.distance(fryazevo) <= 0.008:
            yar.append(line)
            yar_ids.add(id(line))


def reclaim_monino_fryazevo(assigned: dict[str, list[LineString]], candidates: list[tuple[str, LineString]]) -> None:
    corridor = LineString(
        (
            (38.198, 55.843),
            (38.234, 55.813),
            (38.274, 55.780),
            (38.363, 55.754),
            (38.465, 55.732),
        )
    )
    gorky_main = LineString(
        (
            (38.121, 55.753),
            (38.202, 55.730),
            (38.347, 55.721),
            (38.465, 55.732),
        )
    )
    yar = assigned.setdefault("Ярославское направление", [])
    yar_ids = {id(line) for line in yar}
    for raw_name, line in candidates:
        if dropped_name(raw_name) or id(line) in yar_ids:
            continue
        if corridor_distance(line, corridor) > 0.012:
            continue
        if corridor_distance(line, gorky_main) + 0.001 < corridor_distance(line, corridor):
            continue
        hinted = named_direction(raw_name)
        if hinted not in {None, "Ярославское направление", "Горьковское направление"}:
            continue
        yar.append(line)
        yar_ids.add(id(line))
        for other, group in assigned.items():
            if other == "Ярославское направление":
                continue
            assigned[other] = [item for item in group if item is not line]


def reclaim_yaroslavl(assigned: dict[str, list[LineString]], candidates: list[tuple[str, LineString]]) -> None:
    corridors = [
        LineString(DIRECTION_WAYPOINTS["Ярославское направление"]),
        *[LineString(branch) for branch in BRANCH_WAYPOINTS["Ярославское направление"]],
        LineString(((37.762, 55.915), (37.800, 55.960), (37.839, 56.012))),
    ]
    corridor = unary_union(corridors)
    yar = assigned.setdefault("Ярославское направление", [])
    yar_ids = {id(line) for line in yar}
    for raw_name, line in candidates:
        if id(line) in yar_ids:
            continue
        if min(line.distance(geom) for geom in corridors) > 0.016 and corridor_distance(line, corridor) > 0.02:
            continue
        hinted = named_direction(raw_name)
        if hinted not in {None, "Ярославское направление"}:
            continue
        if dropped_name(raw_name):
            continue
        yar.append(line)
        yar_ids.add(id(line))
        for other, group in assigned.items():
            if other == "Ярославское направление":
                continue
            assigned[other] = [item for item in group if item is not line]


def split_kazan_ryazan(assigned: dict[str, list[LineString]], candidates: list[tuple[str, LineString]]) -> None:
    shared = LineString(
        (
            (37.660, 55.774),
            (37.705, 55.781),
            (37.721, 55.764),
            (37.722, 55.750),
            (37.741, 55.745),
            (37.764, 55.736),
            (37.817, 55.716),
            (37.897, 55.682),
        )
    )
    kazan_after = LineString(APPROACH_CORRIDORS["Казанское направление"][1:])
    ryazan_after = LineString(
        (
            (37.897, 55.682),
            (37.923, 55.669),
            (37.955, 55.655),
            (38.226, 55.565),
            (38.56134, 55.42673),
            (38.65597, 55.40589),
            (38.70194, 55.31299),
            (38.805, 55.086),
            (39.713, 54.634),
        )
    )
    ozery = LineString(((38.805, 55.086), (38.567, 54.861)))
    pool = []
    seen = set()
    for line in assigned.get("Казанское направление", []) + assigned.get("Рязанское направление", []):
        if id(line) not in seen:
            pool.append(line)
            seen.add(id(line))
    for raw_name, line in candidates:
        if id(line) in seen:
            continue
        near = min(
            line.distance(shared),
            line.distance(kazan_after),
            line.distance(ryazan_after),
            line.distance(ozery),
        )
        if near <= 0.03:
            pool.append(line)
            seen.add(id(line))

    kazan_ids = {id(line) for line in assigned.get("Казанское направление", [])}
    ryazan_ids = {id(line) for line in assigned.get("Рязанское направление", [])}
    kazan = []
    ryazan = []
    for line in pool:
        d_shared = corridor_distance(line, shared)
        d_kazan = corridor_distance(line, kazan_after)
        d_ryazan = min(corridor_distance(line, ryazan_after), corridor_distance(line, ozery))
        on_shared = d_shared <= 0.012 and line.centroid.x <= 37.93 and line.centroid.y >= 55.66
        if on_shared and d_shared <= d_kazan + 0.004 and d_shared <= d_ryazan + 0.004:
            kazan.append(line)
            ryazan.append(line)
            continue
        if d_kazan + 0.0015 < d_ryazan and d_kazan <= 0.028:
            kazan.append(line)
            continue
        if d_ryazan <= 0.032:
            ryazan.append(line)
            continue
        if id(line) in kazan_ids:
            kazan.append(line)
        if id(line) in ryazan_ids:
            ryazan.append(line)
    assigned["Казанское направление"] = kazan
    assigned["Рязанское направление"] = ryazan


def chaikin(coords, iterations=2):
    pts = list(coords)
    for _ in range(iterations):
        if len(pts) < 3:
            break
        nxt = [pts[0]]
        for a, b in zip(pts, pts[1:]):
            nxt.append((0.75 * a[0] + 0.25 * b[0], 0.75 * a[1] + 0.25 * b[1]))
            nxt.append((0.25 * a[0] + 0.75 * b[0], 0.25 * a[1] + 0.75 * b[1]))
        nxt.append(pts[-1])
        pts = nxt
    return pts


def resample(coords, step):
    if len(coords) < 2:
        return list(coords)
    line = LineString(coords)
    if line.length <= step:
        return [coords[0], coords[-1]]
    count = max(2, int(math.ceil(line.length / step)) + 1)
    return [line.interpolate(i / (count - 1), normalized=True).coords[0] for i in range(count)]


def smooth_coords(coords, step=45.0, passes=3):
    pts = resample(coords, step)
    for _ in range(passes):
        if len(pts) < 3:
            break
        nxt = [pts[0]]
        for i in range(1, len(pts) - 1):
            nxt.append(
                (
                    0.25 * pts[i - 1][0] + 0.5 * pts[i][0] + 0.25 * pts[i + 1][0],
                    0.25 * pts[i - 1][1] + 0.5 * pts[i][1] + 0.25 * pts[i + 1][1],
                )
            )
        nxt.append(pts[-1])
        pts = nxt
    return chaikin(pts, 2)


def zhang_suen(img):
    img = img.copy().astype(np.uint8)
    for it in range(48):
        changed = False
        for step in (0, 1):
            padded = np.pad(img, 1)
            p2 = padded[:-2, 1:-1]
            p3 = padded[:-2, 2:]
            p4 = padded[1:-1, 2:]
            p5 = padded[2:, 2:]
            p6 = padded[2:, 1:-1]
            p7 = padded[2:, :-2]
            p8 = padded[1:-1, :-2]
            p9 = padded[:-2, :-2]
            neighbors = [p2, p3, p4, p5, p6, p7, p8, p9]
            breadth = sum(neighbors)
            seq = neighbors + [p2]
            transitions = sum(((seq[i] == 0) & (seq[i + 1] == 1)).astype(np.uint8) for i in range(8))
            if step == 0:
                cond = (img == 1) & (breadth >= 2) & (breadth <= 6) & (transitions == 1) & (p2 * p4 * p6 == 0) & (p4 * p6 * p8 == 0)
            else:
                cond = (img == 1) & (breadth >= 2) & (breadth <= 6) & (transitions == 1) & (p2 * p4 * p8 == 0) & (p2 * p6 * p8 == 0)
            if cond.any():
                img[cond] = 0
                changed = True
        if not changed:
            return img
    return img


def pixel_neighbors(y, x, pts):
    out = []
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            if dy == 0 and dx == 0:
                continue
            other = (y + dy, x + dx)
            if other in pts:
                out.append(other)
    return out


def clean_adjacency(pts):
    adj = {p: set(pixel_neighbors(*p, pts)) for p in pts}
    for p in pts:
        nbs = list(adj[p])
        for i, a in enumerate(nbs):
            for b in nbs[i + 1 :]:
                if b not in adj.get(a, ()):
                    continue
                for u, v in ((p, a), (p, b), (a, b)):
                    if abs(u[0] - v[0]) == 1 and abs(u[1] - v[1]) == 1:
                        adj[u].discard(v)
                        adj[v].discard(u)
    return adj


def prune_spurs(pts, max_len=28):
    pts = set(pts)
    for _ in range(24):
        ends = [p for p in pts if len(pixel_neighbors(*p, pts)) == 1]
        removed = False
        for end in ends:
            if end not in pts:
                continue
            path = [end]
            prev = None
            cur = end
            while True:
                nbs = [q for q in pixel_neighbors(*cur, pts) if q != prev]
                if len(nbs) != 1:
                    break
                prev, cur = cur, nbs[0]
                path.append(cur)
                if len(pixel_neighbors(*cur, pts)) != 2:
                    break
            if 1 < len(path) <= max_len:
                for p in path[:-1]:
                    pts.discard(p)
                    removed = True
        if not removed:
            break
    return pts


def trace_paths(pts):
    adj = clean_adjacency(pts)
    nodes = [p for p, nbs in adj.items() if len(nbs) != 2]
    if not nodes and pts:
        nodes = [next(iter(pts))]
    visited = set()

    def edge(a, b):
        return (a, b) if a <= b else (b, a)

    paths = []
    for start in nodes:
        for nb in adj[start]:
            e = edge(start, nb)
            if e in visited:
                continue
            path = [start, nb]
            visited.add(e)
            prev, cur = start, nb
            guard = 0
            while len(adj[cur]) == 2 and guard < 250000:
                guard += 1
                nxt = next((q for q in adj[cur] if q != prev), None)
                if nxt is None or edge(cur, nxt) in visited:
                    break
                visited.add(edge(cur, nxt))
                path.append(nxt)
                prev, cur = cur, nxt
            paths.append(path)
    for p, nbs in adj.items():
        for nb in nbs:
            e = edge(p, nb)
            if e in visited:
                continue
            path = [p, nb]
            visited.add(e)
            prev, cur = p, nb
            guard = 0
            while guard < 250000:
                guard += 1
                nxt = next((q for q in adj[cur] if q != prev and edge(cur, q) not in visited), None)
                if nxt is None:
                    break
                visited.add(edge(cur, nxt))
                path.append(nxt)
                prev, cur = cur, nxt
                if cur == p:
                    break
            paths.append(path)
    return paths


def raster_skeleton(lines: list[LineString], buffer_m=90.0):
    geoms = [to_meters(g) for g in lines]
    union = unary_union(geoms)
    minx, miny, maxx, maxy = union.bounds
    pad = buffer_m + PIX * 3
    minx -= pad
    miny -= pad
    maxx += pad
    maxy += pad
    width = int(math.ceil((maxx - minx) / PIX)) + 1
    height = int(math.ceil((maxy - miny) / PIX)) + 1
    grid = np.zeros((height, width), dtype=np.uint8)
    rad = max(1, int(round(buffer_m / PIX)))
    yy, xx = np.ogrid[-rad : rad + 1, -rad : rad + 1]
    mask = xx * xx + yy * yy <= rad * rad
    for geom in geoms:
        count = max(2, int(geom.length / (PIX * 0.55)) + 1)
        for i in range(count):
            point = geom.interpolate(i / (count - 1), normalized=True)
            cx = int(round((point.x - minx) / PIX))
            cy = int(round((maxy - point.y) / PIX))
            y0, y1 = max(0, cy - rad), min(height, cy + rad + 1)
            x0, x1 = max(0, cx - rad), min(width, cx + rad + 1)
            my0, mx0 = y0 - (cy - rad), x0 - (cx - rad)
            grid[y0:y1, x0:x1][mask[my0 : my0 + (y1 - y0), mx0 : mx0 + (x1 - x0)]] = 1
    skeleton = zhang_suen(grid)
    pts = {(int(y), int(x)) for y, x in zip(*np.nonzero(skeleton))}
    pts = prune_spurs(pts)
    paths = trace_paths(pts)
    lines_out = []
    for path in paths:
        coords = [(minx + x * PIX, maxy - y * PIX) for y, x in path]
        if len(coords) < 2:
            continue
        line = LineString(coords)
        if line.length < 220:
            continue
        smoothed = LineString(smooth_coords(coords))
        if smoothed.geom_type == "LineString" and smoothed.length >= 200:
            lines_out.append(smoothed)
    return lines_out


def heading(a, b):
    return math.atan2(b[1] - a[1], b[0] - a[0])


def angle_diff(a, b):
    diff = abs(a - b) % (2 * math.pi)
    return min(diff, 2 * math.pi - diff)


def strip_self_overlap(line: LineString, tol=80.0) -> LineString:
    coords = resample(list(line.coords), 35.0)
    if len(coords) < 8:
        return line
    keep = [coords[0]]
    i = 1
    while i < len(coords):
        point = coords[i]
        jumped = False
        if len(keep) > 12:
            for j in range(0, len(keep) - 10):
                dx = point[0] - keep[j][0]
                dy = point[1] - keep[j][1]
                if dx * dx + dy * dy > tol * tol:
                    continue
                ahead = coords[min(len(coords) - 1, i + 4)]
                back = keep[max(0, j - 4)]
                if angle_diff(heading(point, ahead), heading(keep[j], back)) < math.radians(50):
                    keep = keep[: j + 1]
                    jumped = True
                    break
        if not jumped:
            keep.append(point)
        i += 1
    if len(keep) < 2:
        return line
    return LineString(keep)


def pull_to_corridor(line: LineString, corridor, max_m=220.0) -> LineString:
    coords = []
    for x, y in line.coords:
        point = Point(x, y)
        if corridor.distance(point) <= max_m:
            coords.append((x, y))
            continue
        nearest = nearest_points(point, corridor)[1]
        coords.append((nearest.x, nearest.y))
    if len(coords) < 2:
        return line
    return LineString(coords)


def snap_endpoints(lines: list[LineString], snap_m: float) -> list[LineString]:
    if not lines:
        return []
    ends = []
    for i, geom in enumerate(lines):
        coords = list(geom.coords)
        ends.append([i, 0, list(coords[0])])
        ends.append([i, -1, list(coords[-1])])
    parent = list(range(len(ends)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i in range(len(ends)):
        for j in range(i + 1, len(ends)):
            if ends[i][0] == ends[j][0]:
                continue
            dx = ends[i][2][0] - ends[j][2][0]
            dy = ends[i][2][1] - ends[j][2][1]
            if dx * dx + dy * dy <= snap_m * snap_m:
                parent[find(j)] = find(i)
    groups = defaultdict(list)
    for i, end in enumerate(ends):
        groups[find(i)].append(end)
    for members in groups.values():
        mx = sum(m[2][0] for m in members) / len(members)
        my = sum(m[2][1] for m in members) / len(members)
        for member in members:
            member[2][0] = mx
            member[2][1] = my
    rebuilt = []
    by_i = {i: {} for i in range(len(lines))}
    for i, which, pt in ends:
        by_i[i][which] = tuple(pt)
    for i, geom in enumerate(lines):
        coords = list(geom.coords)
        coords[0] = by_i[i][0]
        coords[-1] = by_i[i][-1]
        rebuilt.append(LineString(coords))
    return rebuilt


def attach_endpoints(lines: list[LineString], snap_m: float) -> list[LineString]:
    if len(lines) < 2:
        return lines
    tree = STRtree(lines)
    rebuilt = []
    for i, geom in enumerate(lines):
        coords = list(geom.coords)
        for end_index in (0, -1):
            point = Point(coords[end_index])
            best = None
            for idx in tree.query(point.buffer(snap_m)):
                if idx == i:
                    continue
                other = lines[idx]
                dist = point.distance(other)
                if dist <= snap_m and (best is None or dist < best[0]):
                    nearest = nearest_points(point, other)[1]
                    best = (dist, (nearest.x, nearest.y))
            if best and best[0] > 1:
                coords[end_index] = best[1]
        rebuilt.append(LineString(coords))
    return rebuilt


def corridor_bridge(start, end, corridor_lines: list[LineString], max_m: float):
    start_pt = Point(start)
    end_pt = Point(end)
    gap = start_pt.distance(end_pt)
    if gap < 1 or gap > max_m:
        return None
    nearby = [line for line in corridor_lines if line.distance(start_pt) < 180 and line.distance(end_pt) < 180]
    if not nearby:
        nearby = corridor_lines
    union = unary_union(nearby)
    parts = line_parts(union)
    best = None
    for part in parts:
        if part.distance(start_pt) > 160 or part.distance(end_pt) > 160:
            continue
        a = part.project(start_pt)
        b = part.project(end_pt)
        if abs(a - b) < 1:
            continue
        piece = substring(part, min(a, b), max(a, b))
        if piece.is_empty or piece.geom_type != "LineString":
            continue
        if piece.length > gap * 1.8 + 250:
            continue
        coords = list(piece.coords)
        if Point(coords[0]).distance(start_pt) > Point(coords[-1]).distance(start_pt):
            coords = coords[::-1]
        if best is None or piece.length < best.length:
            best = LineString(coords)
    if best is not None:
        return best
    chord = LineString([start, end])
    samples = [chord.interpolate(i / 8, normalized=True) for i in range(9)]
    if max(unary_union(corridor_lines).distance(pt) for pt in samples) <= 220:
        return chord
    return None


def bridge_gaps(lines: list[LineString], corridor_lines: list[LineString], max_m: float) -> list[LineString]:
    lines = list(lines)
    changed = True
    while changed and len(lines) > 1:
        changed = False
        ends = []
        for i, geom in enumerate(lines):
            coords = list(geom.coords)
            ends.append((i, 0, coords[0]))
            ends.append((i, 1, coords[-1]))
        best = None
        for a in range(len(ends)):
            for b in range(a + 1, len(ends)):
                if ends[a][0] == ends[b][0]:
                    continue
                dist = Point(ends[a][2]).distance(Point(ends[b][2]))
                if dist <= max_m and (best is None or dist < best[0]):
                    best = (dist, a, b)
        if best is None:
            break
        _, a, b = best
        ia, ea, pa = ends[a]
        ib, eb, pb = ends[b]
        bridge = corridor_bridge(pa, pb, corridor_lines, max_m)
        if bridge is None:
            # Skip this pair by temporarily treating it as too far: connect only if another pair exists.
            # Fall back to a short straight join when the gap is under 450 m.
            if best[0] > 450:
                break
            bridge = LineString([pa, pb])
        ga = list(lines[ia].coords)
        gb = list(lines[ib].coords)
        if ea == 0:
            ga = ga[::-1]
        if eb == 1:
            gb = gb[::-1]
        mid = list(bridge.coords)[1:-1]
        lines[ia] = LineString(ga + mid + gb)
        del lines[ib]
        changed = True
    return lines


def merge_lines(lines: list[LineString]) -> list[LineString]:
    if not lines:
        return []
    merged = linemerge(MultiLineString(lines)) if len(lines) > 1 else lines[0]
    return [geom for geom in line_parts(merged) if geom.length > 0]


def drop_minor_pieces(lines: list[LineString], min_m=7000.0) -> list[LineString]:
    if not lines:
        return []
    ranked = sorted(lines, key=lambda geom: geom.length, reverse=True)
    kept = [ranked[0]]
    for geom in ranked[1:]:
        if geom.is_ring and geom.length < 12000:
            continue
        if geom.length >= min_m:
            kept.append(geom)
    return kept


def build_corridor_graph(lines: list[LineString], step=90.0, snap=75.0):
    nodes: list[tuple[float, float]] = []
    buckets: dict[tuple[int, int], list[int]] = defaultdict(list)
    adj: dict[int, list[tuple[int, float]]] = defaultdict(list)

    def node_id(x, y):
        gx, gy = int(x // snap), int(y // snap)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for idx in buckets.get((gx + dx, gy + dy), []):
                    nx, ny = nodes[idx]
                    if (nx - x) ** 2 + (ny - y) ** 2 <= snap * snap:
                        return idx
        idx = len(nodes)
        nodes.append((x, y))
        buckets[(gx, gy)].append(idx)
        return idx

    def add_edge(a, b):
        if a == b:
            return
        dist = math.hypot(nodes[a][0] - nodes[b][0], nodes[a][1] - nodes[b][1])
        if dist <= 0:
            return
        adj[a].append((b, dist))
        adj[b].append((a, dist))

    for line in lines:
        prev = None
        for x, y in resample(list(line.coords), step):
            idx = node_id(x, y)
            if prev is not None:
                add_edge(prev, idx)
            prev = idx
    return nodes, adj


def nearest_graph_node(nodes, point, max_m=220.0):
    best = None
    px, py = point
    for idx, (x, y) in enumerate(nodes):
        dist = math.hypot(x - px, y - py)
        if dist <= max_m and (best is None or dist < best[0]):
            best = (dist, idx)
    return None if best is None else best[1]


def shortest_corridor_path(nodes, adj, start, end, max_m=30000.0):
    import heapq

    start_id = nearest_graph_node(nodes, start)
    end_id = nearest_graph_node(nodes, end)
    if start_id is None or end_id is None:
        return None
    if start_id == end_id:
        return LineString([start, end])
    dist = {start_id: 0.0}
    prev = {}
    heap = [(0.0, start_id)]
    while heap:
        cost, node = heapq.heappop(heap)
        if cost > dist.get(node, 1e18):
            continue
        if node == end_id:
            break
        if cost > max_m:
            continue
        for nxt, weight in adj.get(node, []):
            nxt_cost = cost + weight
            if nxt_cost < dist.get(nxt, 1e18) and nxt_cost <= max_m:
                dist[nxt] = nxt_cost
                prev[nxt] = node
                heapq.heappush(heap, (nxt_cost, nxt))
    if end_id not in dist:
        return None
    path = [end_id]
    while path[-1] != start_id:
        path.append(prev[path[-1]])
    path.reverse()
    coords = [start] + [nodes[i] for i in path] + [end]
    return LineString(coords)


def connect_via_corridor(lines: list[LineString], corridor: list[LineString], max_m=28000.0) -> list[LineString]:
    if len(lines) < 2:
        return lines
    nodes, adj = build_corridor_graph(corridor, snap=160.0)
    lines = list(lines)
    guard = 0
    while len(lines) > 1 and guard < 80:
        guard += 1
        best = None
        for i, left in enumerate(lines):
            for j, right in enumerate(lines):
                if j <= i:
                    continue
                for a_end in (left.coords[0], left.coords[-1]):
                    for b_end in (right.coords[0], right.coords[-1]):
                        euclid = math.hypot(a_end[0] - b_end[0], a_end[1] - b_end[1])
                        if euclid > max_m:
                            continue
                        path = shortest_corridor_path(nodes, adj, a_end, b_end, max_m=max_m)
                        if path is None:
                            continue
                        if best is None or path.length < best[0]:
                            best = (path.length, i, j, a_end, b_end, path)
        if best is None:
            break
        _, i, j, a_end, b_end, path = best
        left = list(lines[i].coords)
        right = list(lines[j].coords)
        if left[0] == a_end:
            left = left[::-1]
        if right[-1] == b_end:
            right = right[::-1]
        mid = list(path.coords)[1:-1]
        lines[i] = LineString(left + mid + right)
        del lines[j]
    return lines


def cut_loops(line: LineString, tol=110.0, min_along=1200.0) -> LineString:
    coords = resample(list(line.coords), 40.0)
    if len(coords) < 10:
        return line
    changed = True
    guard = 0
    while changed and guard < 30:
        guard += 1
        changed = False
        acc = [0.0]
        for a, b in zip(coords, coords[1:]):
            acc.append(acc[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
        for i in range(len(coords)):
            for j in range(i + 6, len(coords)):
                if acc[j] - acc[i] < min_along:
                    continue
                if math.hypot(coords[j][0] - coords[i][0], coords[j][1] - coords[i][1]) <= tol:
                    coords = coords[: i + 1] + coords[j:]
                    changed = True
                    break
            if changed:
                break
    return LineString(coords) if len(coords) >= 2 else line


def uncovered_corridor_paths(existing: list[LineString], corridor: list[LineString], min_m=8000.0) -> list[LineString]:
    nodes, adj = build_corridor_graph(corridor, snap=160.0)
    covered = set()
    for line in existing:
        for x, y in resample(list(line.coords), 80.0):
            idx = nearest_graph_node(nodes, (x, y), 180.0)
            if idx is not None:
                covered.add(idx)
    leftover = [i for i in range(len(nodes)) if i not in covered]
    seen = set()
    extras = []
    leftover_set = set(leftover)
    for start in leftover:
        if start in seen:
            continue
        stack = [start]
        seen.add(start)
        comp = []
        while stack:
            node = stack.pop()
            comp.append(node)
            for nxt, _ in adj.get(node, []):
                if nxt in leftover_set and nxt not in seen:
                    seen.add(nxt)
                    stack.append(nxt)
        if len(comp) < 8:
            continue
        # Longest path inside the uncovered component via double sweep.
        def farthest(src):
            dist = {src: 0.0}
            prev = {}
            stack2 = [src]
            while stack2:
                node = stack2.pop()
                for nxt, weight in adj.get(node, []):
                    if nxt not in leftover_set:
                        continue
                    cand = dist[node] + weight
                    if cand < dist.get(nxt, 1e18) and nxt not in dist:
                        dist[nxt] = cand
                        prev[nxt] = node
                        stack2.append(nxt)
            end = max(dist, key=dist.get)
            return end, dist[end], prev

        a, _, _ = farthest(comp[0])
        b, length, prev = farthest(a)
        if length < min_m:
            continue
        path = [b]
        while path[-1] != a:
            path.append(prev[path[-1]])
        extras.append(LineString([nodes[i] for i in path]))
    return extras


def bridge_graph_components(nodes, adj, max_gap=2500.0):
    parent = list(range(len(nodes)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i in range(len(nodes)):
        for nxt, _ in adj.get(i, []):
            parent[find(nxt)] = find(i)
    changed = True
    guard = 0
    while changed and guard < 40:
        guard += 1
        changed = False
        best = None
        for i, (x, y) in enumerate(nodes):
            for j in range(i + 1, len(nodes)):
                if find(i) == find(j):
                    continue
                dist = math.hypot(x - nodes[j][0], y - nodes[j][1])
                if dist <= max_gap and (best is None or dist < best[0]):
                    best = (dist, i, j)
        if best is None:
            break
        dist, i, j = best
        adj[i].append((j, dist))
        adj[j].append((i, dist))
        parent[find(j)] = find(i)
        changed = True


def dijkstra_graph(adj, src):
    import heapq

    dist = {src: 0.0}
    prev = {}
    heap = [(0.0, src)]
    while heap:
        cost, node = heapq.heappop(heap)
        if cost > dist.get(node, 1e18):
            continue
        for nxt, weight in adj.get(node, []):
            cand = cost + weight
            if cand < dist.get(nxt, 1e18):
                dist[nxt] = cand
                prev[nxt] = node
                heapq.heappush(heap, (cand, nxt))
    return dist, prev


def path_from_prev(prev, src, end):
    path = [end]
    while path[-1] != src:
        path.append(prev[path[-1]])
    path.reverse()
    return path


def close_corridor_gaps(nodes, adj, max_gap=9000.0):
    if not nodes:
        return
    cell = max_gap
    buckets = {}
    for idx, (x, y) in enumerate(nodes):
        buckets.setdefault((int(x // cell), int(y // cell)), []).append(idx)

    def nearby(i):
        x, y = nodes[i]
        gx, gy = int(x // cell), int(y // cell)
        found = []
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for j in buckets.get((gx + dx, gy + dy), []):
                    if j <= i:
                        continue
                    dist = math.hypot(nodes[j][0] - x, nodes[j][1] - y)
                    if 250.0 <= dist <= max_gap:
                        found.append((dist, j))
        return found

    for i in range(len(nodes)):
        candidates = nearby(i)
        if not candidates:
            continue
        dist_map, _ = dijkstra_graph(adj, i)
        for euclid, j in candidates:
            graph_dist = dist_map.get(j)
            if graph_dist is None or graph_dist > euclid * 1.85 + 500:
                adj[i].append((j, euclid))
                adj[j].append((i, euclid))


def lonlat_m(lon: float, lat: float) -> tuple[float, float]:
    return (lon * MX, lat * MY)


def nearest_reachable_node(nodes, dist_map, point, max_m=4500.0):
    best = None
    px, py = point
    for idx in dist_map:
        dist = math.hypot(nodes[idx][0] - px, nodes[idx][1] - py)
        if dist <= max_m and (best is None or dist < best[0]):
            best = (dist, idx)
    return None if best is None else best[1]


def route_through_waypoints(nodes, adj, waypoints: tuple[tuple[float, float], ...]) -> list[int]:
    if not waypoints or not nodes:
        return []
    start = nearest_graph_node(nodes, lonlat_m(*waypoints[0]), 6000.0)
    if start is None:
        start = min(
            range(len(nodes)),
            key=lambda i: math.hypot(nodes[i][0] - waypoints[0][0] * MX, nodes[i][1] - waypoints[0][1] * MY),
        )
    path = [start]
    current = start
    for lon, lat in waypoints[1:]:
        dist, prev = dijkstra_graph(adj, current)
        nxt = nearest_reachable_node(nodes, dist, lonlat_m(lon, lat), 900.0)
        if nxt is None:
            nxt = nearest_reachable_node(nodes, dist, lonlat_m(lon, lat), 1600.0)
        if nxt is None or nxt == current:
            continue
        path.extend(path_from_prev(prev, current, nxt)[1:])
        current = nxt
    return path


def continue_beyond(nodes, adj, path: list[int], target: tuple[float, float] | None = None) -> list[int]:
    if len(path) < 2:
        return path
    current = path[-1]
    dist, prev = dijkstra_graph(adj, current)
    if target is not None:
        end = nearest_graph_node(nodes, (target[0] * MX, target[1] * MY), 8000.0)
        if end is None or end not in dist or dist[end] < 800:
            return path
        return path + path_from_prev(prev, current, end)[1:]
    moscow = lonlat_m(37.62, 55.75)
    current_far = math.hypot(nodes[current][0] - moscow[0], nodes[current][1] - moscow[1])
    ahead = [
        idx
        for idx in dist
        if math.hypot(nodes[idx][0] - moscow[0], nodes[idx][1] - moscow[1]) > current_far + 2500
    ]
    if not ahead:
        return path
    end = max(ahead, key=lambda idx: math.hypot(nodes[idx][0] - moscow[0], nodes[idx][1] - moscow[1]))
    if dist[end] < 3000:
        return path
    return path + path_from_prev(prev, current, end)[1:]


def graph_centerlines(
    lines: list[LineString],
    terminal: tuple[float, float] | None,
    direction: str | None = None,
) -> list[LineString]:
    corridor = [to_meters(line) for line in lines]
    nodes, adj = build_corridor_graph(corridor, step=80.0, snap=190.0)
    if not nodes:
        return []
    bridge_graph_components(nodes, adj, 4000.0)
    close_corridor_gaps(nodes, adj, 9000.0)
    bridge_graph_components(nodes, adj, 18000.0)
    waypoints = DIRECTION_WAYPOINTS.get(direction or "")
    if waypoints:
        main = route_through_waypoints(nodes, adj, waypoints)
        last = waypoints[-1]
        reached_last = bool(main) and math.hypot(
            nodes[main[-1]][0] - last[0] * MX,
            nodes[main[-1]][1] - last[1] * MY,
        ) <= 1800
        if not reached_last:
            main = continue_beyond(nodes, adj, main, last)
    else:
        main = []
    if len(main) < 2:
        if terminal is None:
            src = 0
        else:
            src = nearest_graph_node(nodes, (terminal[0] * MX, terminal[1] * MY), 6000.0)
            if src is None:
                src = min(range(len(nodes)), key=lambda i: math.hypot(nodes[i][0] - terminal[0] * MX, nodes[i][1] - terminal[1] * MY))
        dist, prev = dijkstra_graph(adj, src)
        if len(dist) < 2:
            return []
        moscow = lonlat_m(37.62, 55.75)
        end = max(dist, key=lambda idx: math.hypot(nodes[idx][0] - moscow[0], nodes[idx][1] - moscow[1]))
        main = path_from_prev(prev, src, end)
    covered = set(main)
    result = [LineString([nodes[i] for i in main])]

    for branch_waypoints in BRANCH_WAYPOINTS.get(direction or "", ()):
        branch = route_through_waypoints(nodes, adj, branch_waypoints)
        if len(branch) < 2:
            continue
        geom = LineString([nodes[i] for i in branch])
        if geom.length < 4000:
            continue
        result.append(geom)
        covered.update(branch)

    reachable, _ = dijkstra_graph(adj, main[0])
    leftover = [i for i in reachable if i not in covered]
    seen = set()
    leftover_set = set(leftover)
    for start in leftover:
        if start in seen:
            continue
        stack = [start]
        seen.add(start)
        comp = []
        while stack:
            node = stack.pop()
            comp.append(node)
            for nxt, _ in adj.get(node, []):
                if nxt in leftover_set and nxt not in seen:
                    seen.add(nxt)
                    stack.append(nxt)
        if len(comp) < 12:
            continue
        # Attach branch to the nearest covered node, then take the farthest leftover node.
        attach = None
        attach_dist = 1e18
        branch_start = None
        for node in comp:
            for nxt, weight in adj.get(node, []):
                if nxt in covered and weight < attach_dist:
                    attach = nxt
                    attach_dist = weight
                    branch_start = node
        if attach is None or branch_start is None:
            continue
        sub_dist, sub_prev = dijkstra_graph(adj, branch_start)
        far = max((n for n in comp if n in sub_dist), key=lambda n: sub_dist[n], default=None)
        if far is None or sub_dist[far] < 8000:
            continue
        branch = [attach] + path_from_prev(sub_prev, branch_start, far)
        result.append(LineString([nodes[i] for i in branch]))
        covered.update(branch)
    return result


def load_passenger_stations() -> list[dict]:
    path = DATA / "stations.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    raw_path = Path("/tmp/osm-stations.json")
    if not raw_path.exists():
        return []
    stations = []
    for el in json.loads(raw_path.read_text(encoding="utf-8")).get("elements", []):
        tags = el.get("tags") or {}
        name = tags.get("name")
        if not name or tags.get("railway") not in {"station", "halt"}:
            continue
        if tags.get("station") == "subway" or tags.get("subway") == "yes" or tags.get("train") == "no":
            continue
        stations.append({"name": name, "lon": el["lon"], "lat": el["lat"], "kind": tags.get("railway")})
    return stations


def snap_line_to_stations(line: LineString, stations: list[dict], tracks_union) -> LineString:
    if line.is_empty or not stations or tracks_union is None or tracks_union.is_empty:
        return line
    inserts = []
    for station in stations:
        point = Point(station["lon"] * MX, station["lat"] * MY)
        if point.distance(tracks_union) > 140:
            continue
        track_point = nearest_points(point, tracks_union)[1]
        if track_point.distance(line) > 380:
            continue
        inserts.append((line.project(track_point), (track_point.x, track_point.y)))
    if not inserts:
        return line
    inserts.sort(key=lambda item: item[0])
    coords = list(line.coords)
    rebuilt = [coords[0]]
    travelled = 0.0
    insert_idx = 0
    for start, end in zip(coords, coords[1:]):
        seg_len = math.hypot(end[0] - start[0], end[1] - start[1])
        while insert_idx < len(inserts) and inserts[insert_idx][0] <= travelled + seg_len + 1e-6:
            point = inserts[insert_idx][1]
            if math.hypot(point[0] - rebuilt[-1][0], point[1] - rebuilt[-1][1]) > 25:
                rebuilt.append(point)
            insert_idx += 1
        if math.hypot(end[0] - rebuilt[-1][0], end[1] - rebuilt[-1][1]) > 8:
            rebuilt.append(end)
        travelled += seg_len
    if len(rebuilt) < 2:
        return line
    snapped = LineString(rebuilt)
    return remove_spikes(snapped, max_turn=55.0)


def drop_endpoint_hook(coords: list[tuple[float, float]], at_start: bool) -> list[tuple[float, float]]:
    coords = list(coords)
    guard = 0
    while len(coords) >= 3 and guard < 8:
        guard += 1
        if at_start:
            short = math.hypot(coords[1][0] - coords[0][0], coords[1][1] - coords[0][1]) <= 320
            if turn_degrees(coords[0], coords[1], coords[2]) < 40 or not short:
                break
            del coords[1]
        else:
            short = math.hypot(coords[-1][0] - coords[-2][0], coords[-1][1] - coords[-2][1]) <= 320
            if turn_degrees(coords[-3], coords[-2], coords[-1]) < 40 or not short:
                break
            del coords[-2]
    return coords


def snap_terminal(line: LineString, terminal: tuple[float, float], tracks_union) -> LineString:
    coords = list(line.coords)
    if len(coords) < 2:
        return line
    terminal_pt = Point(terminal)
    start_d = math.hypot(coords[0][0] - terminal[0], coords[0][1] - terminal[1])
    end_d = math.hypot(coords[-1][0] - terminal[0], coords[-1][1] - terminal[1])
    if min(start_d, end_d) > 1400:
        return line
    track_point = nearest_points(terminal_pt, tracks_union)[1] if tracks_union is not None else terminal_pt
    target = (track_point.x, track_point.y)
    if start_d <= end_d:
        coords[0] = target
        coords = drop_endpoint_hook(coords, True)
    else:
        coords[-1] = target
        coords = drop_endpoint_hook(coords, False)
    return LineString(coords)


def turn_degrees(a, b, c) -> float:
    v1 = (b[0] - a[0], b[1] - a[1])
    v2 = (c[0] - b[0], c[1] - b[1])
    n1 = math.hypot(*v1)
    n2 = math.hypot(*v2)
    if n1 < 1e-6 or n2 < 1e-6:
        return 180.0
    cosine = max(-1.0, min(1.0, (v1[0] * v2[0] + v1[1] * v2[1]) / (n1 * n2)))
    return math.degrees(math.acos(cosine))


def remove_spikes(line: LineString, max_turn=48.0) -> LineString:
    coords = list(line.coords)
    changed = True
    guard = 0
    while changed and len(coords) >= 3 and guard < 40:
        guard += 1
        changed = False
        kept = [coords[0]]
        for i in range(1, len(coords) - 1):
            prev, cur, nxt = kept[-1], coords[i], coords[i + 1]
            turn = turn_degrees(prev, cur, nxt)
            detour = math.hypot(cur[0] - prev[0], cur[1] - prev[1]) + math.hypot(nxt[0] - cur[0], nxt[1] - cur[1])
            direct = math.hypot(nxt[0] - prev[0], nxt[1] - prev[1])
            if turn >= max_turn and direct < detour * 0.82:
                changed = True
                continue
            kept.append(cur)
        kept.append(coords[-1])
        coords = kept
    return LineString(coords) if len(coords) >= 2 else line


def remove_hairpins(line: LineString, back_m=700.0) -> LineString:
    coords = resample(list(line.coords), 45.0)
    if len(coords) < 8:
        return line
    changed = True
    guard = 0
    while changed and guard < 20:
        guard += 1
        changed = False
        for i in range(1, len(coords) - 2):
            if turn_degrees(coords[i - 1], coords[i], coords[i + 1]) < 105:
                continue
            for j in range(i + 3, len(coords)):
                if math.hypot(coords[j][0] - coords[i][0], coords[j][1] - coords[i][1]) > back_m:
                    continue
                # Keep the outbound point and skip the returning fold.
                coords = coords[: i + 1] + coords[j:]
                changed = True
                break
            if changed:
                break
    return LineString(coords) if len(coords) >= 2 else line


def mostly_overlaps(line: LineString, others: list[LineString], tol=420.0, frac=0.58) -> bool:
    if not others:
        return False
    union = unary_union(others)
    samples = resample(list(line.coords), 120.0)
    if len(samples) < 3:
        return False
    close = sum(1 for x, y in samples if Point(x, y).distance(union) <= tol)
    return close / len(samples) >= frac


def merge_continuations(lines: list[LineString], snap_m=280.0) -> list[LineString]:
    lines = list(lines)
    changed = True
    while changed and len(lines) > 1:
        changed = False
        best = None
        for i, left in enumerate(lines):
            for j, right in enumerate(lines):
                if j <= i:
                    continue
                for a_end, a_prev in ((left.coords[0], left.coords[1]), (left.coords[-1], left.coords[-2])):
                    for b_end, b_prev in ((right.coords[0], right.coords[1]), (right.coords[-1], right.coords[-2])):
                        dist = math.hypot(a_end[0] - b_end[0], a_end[1] - b_end[1])
                        if dist > snap_m:
                            continue
                        heading_a = math.atan2(a_end[1] - a_prev[1], a_end[0] - a_prev[0])
                        heading_b = math.atan2(b_prev[1] - b_end[1], b_prev[0] - b_end[0])
                        diff = abs(heading_a - heading_b) % (2 * math.pi)
                        diff = min(diff, 2 * math.pi - diff)
                        if diff > math.radians(55):
                            continue
                        if best is None or dist < best[0]:
                            best = (dist, i, j, a_end, b_end)
        if best is None:
            break
        _, i, j, a_end, b_end = best
        left = list(lines[i].coords)
        right = list(lines[j].coords)
        if left[0] == a_end:
            left = left[::-1]
        if right[-1] == b_end:
            right = right[::-1]
        lines[i] = LineString(left + right)
        del lines[j]
        changed = True
    return lines


def shortcut_detours(line: LineString, corridor: list[LineString]) -> LineString:
    nodes, adj = build_corridor_graph(corridor, step=80.0, snap=190.0)
    if len(nodes) < 2:
        return line
    bridge_graph_components(nodes, adj, 18000.0)
    coords = resample(list(line.coords), 180.0)
    if len(coords) < 6:
        return line
    changed = True
    guard = 0
    while changed and guard < 12:
        guard += 1
        changed = False
        i = 0
        while i < len(coords) - 4:
            best = None
            acc = 0.0
            for j in range(i + 1, len(coords)):
                acc += math.hypot(coords[j][0] - coords[j - 1][0], coords[j][1] - coords[j - 1][1])
                if acc < 2500:
                    continue
                path = shortest_corridor_path(nodes, adj, coords[i], coords[j], max_m=acc)
                if path is None:
                    continue
                if path.length + 1800 < acc and path.length < acc * 0.72:
                    if best is None or (acc - path.length) > best[0]:
                        best = (acc - path.length, j, path)
                if acc > 45000:
                    break
            if best is None:
                i += 1
                continue
            _, j, path = best
            coords = coords[:i] + list(path.coords) + coords[j + 1 :]
            changed = True
            break
    return LineString(coords) if len(coords) >= 2 else line


def trim_shared_runs(line: LineString, others: list[LineString], tol=420.0) -> LineString:
    if not others or line.length < 1000:
        return line
    union = unary_union(others)
    coords = resample(list(line.coords), 80.0)
    if len(coords) < 8:
        return line
    shared = [Point(x, y).distance(union) <= tol for x, y in coords]
    start = 0
    while start < len(shared) and shared[start]:
        start += 1
    end = len(shared) - 1
    while end > start and shared[end]:
        end -= 1
    if start == 0 and end == len(shared) - 1:
        return line
    start = max(0, start - 4)
    end = min(len(coords) - 1, end + 4)
    if end - start < 8:
        return line
    trimmed = LineString(coords[start : end + 1])
    return trimmed if trimmed.length >= 6000 else line


def drop_terminal_stubs(lines: list[LineString], terminal: tuple[float, float] | None, max_m=16000.0) -> list[LineString]:
    if not lines:
        return lines
    main = max(lines, key=lambda item: item.length)
    moscow = (37.62 * MX, 55.75 * MY)
    kept = []
    for geom in lines:
        if geom is main:
            kept.append(geom)
            continue
        in_moscow = all(math.hypot(x - moscow[0], y - moscow[1]) <= 30000 for x, y in geom.coords)
        if geom.length < max_m and in_moscow:
            continue
        if terminal is not None:
            tx, ty = terminal
            near_terminal = any(math.hypot(x - tx, y - ty) <= 4500 for x, y in (geom.coords[0], geom.coords[-1]))
            if near_terminal and geom.length < max_m:
                continue
        kept.append(geom)
    return kept


def polish_schematic(
    lines: list[LineString],
    corridor_union,
    corridor_lines: list[LineString] | None = None,
    terminal: tuple[float, float] | None = None,
) -> list[LineString]:
    polished = []
    for geom in lines:
        # Граф уже лежит на коридоре. Притяжка к ближайшему пути перескакивает на соседнюю колею и даёт изломы.
        cleaned = remove_hairpins(remove_spikes(geom))
        smoothed = LineString(smooth_coords(list(cleaned.coords), step=90.0, passes=4)).simplify(70, preserve_topology=True)
        smoothed = remove_spikes(remove_hairpins(smoothed, back_m=450.0), max_turn=38.0)
        if smoothed.geom_type == "LineString" and smoothed.length >= 6000:
            polished.append(smoothed)
    polished = merge_continuations(polished)
    polished = drop_terminal_stubs(polished, terminal)
    kept = []
    for geom in sorted(polished, key=lambda item: item.length, reverse=True):
        trimmed = trim_shared_runs(geom, kept) if kept else geom
        if trimmed.length < 6000:
            continue
        if kept and mostly_overlaps(trimmed, kept):
            continue
        kept.append(trimmed)
    return kept


def schematic_direction(
    lines: list[LineString],
    terminal: tuple[float, float] | None = None,
    direction: str | None = None,
) -> list[LineString]:
    if not lines:
        return []
    graph_lines = graph_centerlines(lines, terminal, direction)
    if graph_lines:
        corridor = [to_meters(line) for line in lines]
        corridor_union = unary_union(corridor)
        meter_terminal = None if terminal is None else (terminal[0] * MX, terminal[1] * MY)
        polished = polish_schematic(graph_lines, corridor_union, corridor, meter_terminal)
        stations = load_passenger_stations()
        polished = [snap_line_to_stations(geom, stations, corridor_union) for geom in polished]
        if meter_terminal is not None:
            polished = [snap_terminal(geom, meter_terminal, corridor_union) for geom in polished]
        polished = [remove_spikes(geom) for geom in polished]
        result = [to_degrees(geom) for geom in polished]
        if result and max(length_m(geom) for geom in result) >= 20000:
            return result
    corridor = [to_meters(line) for line in lines]
    raw = raster_skeleton(lines)
    cleaned = []
    corridor_union = unary_union(corridor)
    for line in raw:
        stripped = strip_self_overlap(line)
        pulled = pull_to_corridor(stripped, corridor_union)
        smoothed = LineString(smooth_coords(list(pulled.coords), step=50.0, passes=2)).simplify(28, preserve_topology=True)
        if smoothed.geom_type == "LineString" and smoothed.length >= 350:
            cleaned.append(smoothed)
    if not cleaned:
        return []
    snapped = snap_endpoints(cleaned, 160)
    attached = attach_endpoints(snapped, 180)
    merged = merge_lines(attached)
    connected = connect_via_corridor(merged, corridor)
    connected.extend(uncovered_corridor_paths(connected, corridor))
    connected = connect_via_corridor(connected, corridor)
    bridged = bridge_gaps(connected, corridor, 2800)
    merged = merge_lines(snap_endpoints(bridged, 120))
    smoothed = []
    for geom in merged:
        pulled = cut_loops(pull_to_corridor(geom, corridor_union))
        simple = LineString(smooth_coords(list(pulled.coords), step=55.0, passes=2)).simplify(30, preserve_topology=True)
        if simple.geom_type == "LineString" and simple.length >= 800:
            smoothed.append(simple)
    kept = drop_minor_pieces(smoothed, min_m=9000.0)
    result = []
    for geom in kept:
        simple = geom.simplify(24, preserve_topology=True)
        if simple.geom_type != "LineString" or simple.length < 800:
            continue
        result.append(to_degrees(simple))
    return result


def trim_at_destination(lines: list[LineString], terminal: tuple[float, float]) -> list[LineString]:
    if not lines:
        return lines
    dest = Point(terminal)
    moscow = Point(37.62, 55.75)
    main = max(lines, key=length_m)
    kept: list[LineString] = []
    for geom in lines:
        coords = list(geom.coords)
        if len(coords) < 2:
            continue
        nearest_i = min(range(len(coords)), key=lambda i: Point(coords[i]).distance(dest))
        near_dest = Point(coords[nearest_i]).distance(dest) <= 0.012
        if geom is main and near_dest:
            if Point(coords[0]).distance(moscow) <= Point(coords[-1]).distance(moscow):
                coords = coords[: nearest_i + 1]
            else:
                coords = coords[nearest_i :]
            if len(coords) >= 2:
                kept.append(LineString(coords))
            continue
        if geom is not main and geom.centroid.distance(moscow) > dest.distance(moscow) - 0.02:
            continue
        kept.append(geom)
    return kept or lines


def railways_feature_collection(grouped: dict[str, list[LineString]]) -> dict:
    features = []
    built: dict[str, list[LineString]] = {}
    for name, lines in grouped.items():
        if name not in DIRECTION_COLORS:
            continue
        terminal = DIRECTION_SEEDS.get(name, ((None, None),))[0]
        schematic = schematic_direction(lines, terminal if terminal[0] is not None else None, name)
        if name == "Рязанское направление" and built.get("Казанское направление"):
            kazan = [to_meters(geom) for geom in built["Казанское направление"]]
            main = max(schematic, key=length_m) if schematic else None
            schematic = [
                geom
                for geom in schematic
                if geom is main or not mostly_overlaps(to_meters(geom), kazan, tol=500.0, frac=0.72)
            ]
        if name == "Рязанское направление":
            uzunovo = Point(38.62010, 54.54510)
            zaraysk = Point(38.88318, 54.76856)
            schematic = [
                geom
                for geom in schematic
                if geom.distance(uzunovo) > 0.02 and geom.distance(zaraysk) > 0.03
            ]
        if name == "Казанское направление":
            konobeevo = Point(38.65597, 55.40589)
            schematic = [geom for geom in schematic if geom.distance(konobeevo) > 0.012]
        if name in DESTINATION_TERMINALS:
            schematic = trim_at_destination(schematic, DESTINATION_TERMINALS[name])
        if name == "Киевское направление" and schematic:
            main = max(schematic, key=length_m)
            schematic = [
                geom
                for geom in schematic
                if geom is main or geom.bounds[0] >= 35.20
            ]
        built[name] = schematic
        print(
            f"  {name}: tracks={len(lines)} schematic={len(schematic)} km={sum(length_m(g) for g in schematic) / 1000:.1f}",
            flush=True,
        )
    if built.get("Горьковское направление"):
        others = [
            to_meters(geom)
            for geom in built.get("Ярославское направление", []) + built.get("Казанское направление", [])
        ]
        gorky = built["Горьковское направление"]
        main = max(gorky, key=length_m) if gorky else None
        built["Горьковское направление"] = [
            geom
            for geom in gorky
            if geom is main or not mostly_overlaps(to_meters(geom), others, tol=400.0, frac=0.40)
        ]
    for name, schematic in built.items():
        for geom in schematic:
            rounded = LineString([(round(x, 5), round(y, 5)) for x, y in geom.coords])
            features.append(
                feature(
                    rounded,
                    {"name": name, "kind": "rail", "color": DIRECTION_COLORS[name]},
                )
            )
    print(f"Railway features: {len(features)}", flush=True)
    return {"type": "FeatureCollection", "features": features}


def write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"Wrote {path} ({path.stat().st_size} bytes)", flush=True)


def main() -> None:
    raw_path = Path("/tmp/osm-rails.json")
    if not raw_path.exists():
        raise SystemExit("Нет /tmp/osm-rails.json: сначала скачайте пути или запустите fetch-osm-data.py")
    data = json.loads(raw_path.read_text(encoding="utf-8"))
    grouped = group_direction_lines(data.get("elements", []))
    for name, lines in grouped.items():
        print(f"grouped {name}: {len(lines)} tracks, {sum(length_m(g) for g in lines) / 1000:.1f} km", flush=True)
    write_json(DATA / "railways.geojson", railways_feature_collection(grouped))


if __name__ == "__main__":
    main()
