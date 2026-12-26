"""真实室内地图验证：SlugTrails 1.1（CC BY 4.0）CAD 平面图 → 节点图 → 批量导览。

数据源：Hugging Face Head-inthe-Cloud/SlugTrails，3 栋校园建筑 6 层 CAD 平面图。
本脚本只用 maps/ 子集（流通空间多边形 + 门/电梯/楼梯线段，约 0.46 MB），
原始文件缓存在 data/real/slugtrails_maps/，缺失时自动下载。
构建方法：流通多边形 0.5 m 栅格化 → 3 m 间距走廊路点（净空≥0.6 m）→
视线连通边（线段采样全程位于流通空间内）；门洞线段聚类为展点代理节点，
电梯/楼梯线段聚类为垂直交通节点；BE 楼 0/1/2 层以电梯边（cost_m=8）合并。
展点为门洞代理（源数据无房间名），讲解稿为占位文本——验证对象是真实拓扑
规模下的规划与状态机，不是讲解内容。纯标准库。
"""
import csv, json, math, random, statistics, sys, urllib.request
from collections import deque
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from tour_guide import SemanticMap, NarrationEngine, TextSpeech, TourGuide, plan_path

HF = "https://huggingface.co/datasets/Head-inthe-Cloud/SlugTrails/resolve/main/"
STEMS = ["BE_0", "BE_1", "BE_2", "E2_2", "E2_3", "PS_2"]
MAP_DIR = ROOT / "data" / "real" / "slugtrails_maps"
CELL = 0.5


def ensure_data():
    need = ["maps/README.md"] + [f"maps/{s}/{n}" for s in STEMS for n in
            ("SCENE.json", "circulation_vector.geojson", "circulation_meta.json",
             "doors.csv", "elevators.csv", "stairs.csv", "outline.json")]
    total = 0
    for rel in need:
        out = MAP_DIR.parent / rel.replace("maps/", "slugtrails_maps/", 1)
        if not out.exists():
            out.parent.mkdir(parents=True, exist_ok=True)
            data = urllib.request.urlopen(HF + rel, timeout=60).read()
            out.write_bytes(data)
        total += out.stat().st_size
    return total


def load_segments(path):
    rows = []
    for r in csv.reader(open(path, encoding="utf-8")):
        if len(r) >= 4:
            try:
                rows.append(tuple(map(float, r[:4])))
            except ValueError:
                pass
    return rows


class CircGrid:
    """流通多边形栅格（扫描线填充，含洞）+ 净空距离变换。"""

    def __init__(self, geojson_path):
        gj = json.loads(Path(geojson_path).read_text(encoding="utf-8"))
        polys = [f["geometry"]["coordinates"] for f in gj["features"]]
        xs = [c[0] for p in polys for ring in p for c in ring]
        ys = [c[1] for p in polys for ring in p for c in ring]
        self.x0, self.y0 = math.floor(min(xs)), math.floor(min(ys))
        self.w = int((max(xs) - self.x0) / CELL) + 2
        self.h = int((max(ys) - self.y0) / CELL) + 2
        self.grid = [bytearray(self.w) for _ in range(self.h)]
        for rings in polys:
            edges = [(ring[i], ring[i + 1]) for ring in rings
                     for i in range(len(ring) - 1)]
            for row in range(self.h):
                y = self.y0 + (row + 0.5) * CELL
                hits = []
                for (ax, ay), (bx, by) in edges:
                    if (ay <= y < by) or (by <= y < ay):
                        hits.append(ax + (y - ay) * (bx - ax) / (by - ay))
                hits.sort()
                for i in range(0, len(hits) - 1, 2):
                    c0 = max(0, int((hits[i] - self.x0) / CELL))
                    c1 = min(self.w - 1, int((hits[i + 1] - self.x0) / CELL))
                    for c in range(c0, c1 + 1):
                        self.grid[row][c] = 1
        self.clear = self._distance_transform()

    def _distance_transform(self):
        dist = [[-1] * self.w for _ in range(self.h)]
        q = deque()
        for r in range(self.h):
            for c in range(self.w):
                if not self.grid[r][c]:
                    dist[r][c] = 0
                    q.append((r, c))
        while q:
            r, c = q.popleft()
            for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nr, nc = r + dr, c + dc
                if 0 <= nr < self.h and 0 <= nc < self.w and dist[nr][nc] < 0:
                    dist[nr][nc] = dist[r][c] + 1
                    q.append((nr, nc))
        return dist

    def cell_of(self, x, y):
        return int((y - self.y0) / CELL), int((x - self.x0) / CELL)

    def inside(self, x, y):
        r, c = self.cell_of(x, y)
        return 0 <= r < self.h and 0 <= c < self.w and bool(self.grid[r][c])

    def clearance(self, x, y):
        r, c = self.cell_of(x, y)
        if not (0 <= r < self.h and 0 <= c < self.w):
            return 0.0
        return self.clear[r][c] * CELL

    def los(self, a, b):
        d = math.hypot(b[0] - a[0], b[1] - a[1])
        n = max(2, int(d / 0.25))
        return all(self.inside(a[0] + (b[0] - a[0]) * i / n,
                               a[1] + (b[1] - a[1]) * i / n) for i in range(n + 1))

    def snap(self, x, y, max_r=2.0):
        if self.inside(x, y):
            return (x, y)
        best, bd = None, max_r
        r0, c0 = self.cell_of(x, y)
        R = int(max_r / CELL) + 1
        for r in range(r0 - R, r0 + R + 1):
            for c in range(c0 - R, c0 + R + 1):
                if 0 <= r < self.h and 0 <= c < self.w and self.grid[r][c]:
                    cx, cy = self.x0 + (c + 0.5) * CELL, self.y0 + (r + 0.5) * CELL
                    d = math.hypot(cx - x, cy - y)
                    if d < bd:
                        best, bd = (cx, cy), d
        return best


def cluster_points(points, radius):
    """贪心聚类：与已有簇心距离 < radius 并入，否则新簇。返回簇心与成员数。"""
    clusters = []  # [sx, sy, n]
    for x, y in points:
        for cl in clusters:
            if math.hypot(x - cl[0] / cl[2], y - cl[1] / cl[2]) < radius:
                cl[0] += x; cl[1] += y; cl[2] += 1
                break
        else:
            clusters.append([x, y, 1])
    return [(sx / n, sy / n, n) for sx, sy, n in clusters]


def build_floor(stem):
    """单层真实节点图。返回 (nodes, edges, stats)。"""
    scene = MAP_DIR / stem
    meta = json.loads((scene / "SCENE.json").read_text(encoding="utf-8"))
    building, floor = meta["building"], int(meta["floor"])
    grid = CircGrid(scene / "circulation_vector.geojson")
    nodes, edges, seen = [], [], set()

    def add_node(nid, name, x, y, kind, script=""):
        nodes.append({"id": nid, "name": name, "floor": floor, "x": round(x, 2),
                      "y": round(y, 2), "kind": kind, "tags": [building, stem],
                      "script": script})

    def add_edge(a, b, width):
        key = frozenset((a, b))
        if a != b and key not in seen:
            seen.add(key)
            edges.append({"a": a, "b": b, "width_m": round(width, 2)})

    # 走廊路点：3 m 间距、净空 ≥0.6 m
    waypoints = []
    x = grid.x0 + 1.5
    while x < grid.x0 + grid.w * CELL:
        y = grid.y0 + 1.5
        while y < grid.y0 + grid.h * CELL:
            if grid.inside(x, y) and grid.clearance(x, y) >= 0.6:
                nid = f"{stem}_w{len(waypoints)}"
                add_node(nid, f"{stem} 走廊路点{len(waypoints)}", x, y, "corridor")
                waypoints.append((nid, x, y))
            y += 3.0
        x += 3.0
    for i, (a, ax, ay) in enumerate(waypoints):
        for b, bx, by in waypoints[i + 1:]:
            if math.hypot(ax - bx, ay - by) <= 6.5 and grid.los((ax, ay), (bx, by)):
                width = min(4.0, 2 * grid.clearance((ax + bx) / 2, (ay + by) / 2))
                add_edge(a, b, max(width, 0.8))

    wp_cell = {}
    for wid, wx, wy in waypoints:
        wp_cell.setdefault(grid.cell_of(wx, wy), []).append(wid)

    def connect(nid, x, y):
        """流通栅格 BFS 到最近 3 个路点，边代价 = 真实步行距离（不穿墙）。"""
        start = grid.cell_of(x, y)
        dist = {start: 0}
        q = deque([start])
        found = []
        while q and len(found) < 3:
            r, c = q.popleft()
            if (r, c) in wp_cell and (r, c) != start:
                found.append((wp_cell[(r, c)][0], dist[(r, c)] * CELL))
                if len(found) >= 3:
                    break
            for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nr, nc = r + dr, c + dc
                if (0 <= nr < grid.h and 0 <= nc < grid.w and grid.grid[nr][nc]
                        and (nr, nc) not in dist):
                    dist[(nr, nc)] = dist[(r, c)] + 1
                    q.append((nr, nc))
        for wid, d in found:
            key = frozenset((nid, wid))
            if key not in seen:
                seen.add(key)
                edges.append({"a": nid, "b": wid, "width_m": 1.2,
                              "cost_m": round(max(d, 0.5), 2),
                              "note": "门洞/垂直节点至路点的流通栅格步行距离"})
        return bool(found)

    stats = {"stem": stem, "building": building, "floor": floor,
             "waypoints": len(waypoints), "unconnected_nodes": 0}
    # 门洞 → 展点代理
    doors = load_segments(scene / "doors.csv")
    mids = [((a + c) / 2, (b + d) / 2) for a, b, c, d in doors]
    stops = []
    for cx, cy, n in cluster_points(mids, 2.0):
        snapped = grid.snap(cx, cy)
        if snapped is None:
            continue
        nid = f"{stem}_door{len(stops)}"
        add_node(nid, f"{building} 楼 {floor} 层门洞展点{len(stops)}",
                 snapped[0], snapped[1], "exhibit",
                 script=f"这里是 {building} 楼 {floor} 层的一处门洞展点（真实平面图门洞位置，讲解稿待人工编写）。")
        if not connect(nid, *snapped):
            stats["unconnected_nodes"] += 1
        stops.append(nid)
    stats["door_segments"] = len(doors)
    stats["door_stops"] = len(stops)
    # 电梯 / 楼梯 → 垂直交通节点
    for cls, kind, label in (("elevators", "elevator", "电梯"), ("stairs", "stairs", "楼梯")):
        segs = load_segments(scene / f"{cls}.csv")
        mids = [((a + c) / 2, (b + d) / 2) for a, b, c, d in segs]
        kept = []
        for cx, cy, n in cluster_points(mids, 4.0):
            if n < 3:
                continue
            snapped = grid.snap(cx, cy, max_r=4.0)
            if snapped is None:
                continue
            nid = f"{stem}_{kind}{len(kept)}"
            add_node(nid, f"{building} 楼 {floor} 层{label}{len(kept)}",
                     snapped[0], snapped[1], kind)
            if not connect(nid, *snapped):
                stats["unconnected_nodes"] += 1
            kept.append(nid)
        stats[f"{kind}_nodes"] = len(kept)
        stats[f"{kind}_ids"] = kept
    stats["nodes"] = len(nodes)
    stats["edges"] = len(edges)
    # 连通分量（无向）
    adj = {n["id"]: [] for n in nodes}
    for e in edges:
        adj[e["a"]].append(e["b"]); adj[e["b"]].append(e["a"])
    comp, sizes = set(), []
    for nid in adj:
        if nid not in comp:
            stack, size = [nid], 0
            while stack:
                cur = stack.pop()
                if cur not in comp:
                    comp.add(cur); size += 1; stack += adj[cur]
            sizes.append(size)
    stats["components"] = len(sizes)
    stats["largest_component"] = max(sizes) if sizes else 0
    stats["stop_ids"] = stops
    return nodes, edges, stats


def main():
    downloaded = ensure_data()
    floors = {}
    for stem in STEMS:
        floors[stem] = build_floor(stem)
        s = floors[stem][2]
        print(f"{stem}: nodes={s['nodes']} edges={s['edges']} waypoints={s['waypoints']} "
              f"door_stops={s['door_stops']} elev={s['elevator_nodes']} stairs={s['stairs_nodes']} "
              f"components={s['components']} largest={s['largest_component']} unconnected={s['unconnected_nodes']}")

    # BE 楼三层合并：电梯边跨层（各层坐标系独立，cost_m 显式给定）
    nodes, edges = [], []
    for stem in ("BE_0", "BE_1", "BE_2"):
        nodes += floors[stem][0]
        edges += floors[stem][1]
    vertical = 0
    for lo, hi in (("BE_0", "BE_1"), ("BE_1", "BE_2")):
        for a in floors[lo][2]["elevator_ids"]:
            for b in floors[hi][2]["elevator_ids"]:
                edges.append({"a": a, "b": b, "cost_m": 8.0,
                              "note": "电梯跨层（各层平面坐标系独立，显式等效代价）"})
                vertical += 1
    # 入口：BE_0 最南门洞展点改作仿真起点（源数据无入口标注，如实声明）
    be0_doors = [n for n in nodes if n["id"].startswith("BE_0_door")]
    entrance = min(be0_doors, key=lambda n: n["y"])
    entrance["kind"] = "entrance"
    entrance["name"] = "BE 楼地面层入口（最南门洞，仿真起点）"
    graph = {"building": "SlugTrails BE 楼（真实 CAD 平面图 0/1/2 层，CC BY 4.0）",
             "floors": [0, 1, 2], "nodes": nodes, "edges": edges}
    out_map = ROOT / "data" / "real_building_map.json"
    out_map.write_text(json.dumps(graph, ensure_ascii=False, indent=1), encoding="utf-8")

    smap = SemanticMap.from_json(out_map)
    exhibits = [n.id for n in smap.exhibits()]
    # 入口可达展点（主连通分量内）
    reachable = [e for e in exhibits if plan_path(smap, entrance["id"], e).ok]

    def batch(trials, obstacle_prob, seed0):
        ok_tours = visited = planned = replans = 0
        costs = []
        for t in range(trials):
            rng = random.Random(seed0 + t)
            route = rng.sample(reachable, k=rng.randint(2, 5))
            g = TourGuide(smap, NarrationEngine(), TextSpeech(),
                          start=entrance["id"], rng=rng)
            log = g.run_tour(route, obstacle_prob=obstacle_prob)
            ok_tours += log.success
            visited += sum(1 for s in route if s in log.trajectory)
            planned += len(route)
            replans += log.replans
            costs.append(log.total_cost_m)
        return {"trials": trials, "obstacle_prob": obstacle_prob,
                "tour_success_rate": ok_tours / trials,
                "stop_visit_rate": round(visited / planned, 4),
                "mean_cost_m": round(statistics.mean(costs), 2),
                "median_cost_m": round(statistics.median(costs), 2),
                "total_replans": replans}

    # 规划耗时：可达展点随机抽样点对
    rng = random.Random(7)
    pairs = [(rng.choice(reachable), rng.choice(reachable)) for _ in range(500)]
    times, pcosts, expanded = [], [], []
    for a, b in pairs:
        if a == b:
            continue
        r = plan_path(smap, a, b)
        times.append(r.elapsed_ms); pcosts.append(r.cost_m); expanded.append(r.expanded)

    result = {
        "source": {"dataset": "SlugTrails 1.1 (Head-inthe-Cloud/SlugTrails)",
                   "license": "CC BY 4.0",
                   "url": "https://huggingface.co/datasets/Head-inthe-Cloud/SlugTrails",
                   "subset_bytes": downloaded,
                   "buildings_floors": "3 buildings / 6 floors (BE 0-2, E2 2-3, PS 2)",
                   "citation": "Cheng & Manduchi, SlugTrails (2026), arXiv:2609.19876"},
        "method": {"raster_cell_m": CELL, "waypoint_spacing_m": 3.0,
                   "waypoint_min_clearance_m": 0.6, "edge_rule": "line-of-sight within circulation polygon",
                   "stops": "door-segment clusters (2 m) snapped to circulation; proxy exhibits, no room names in source",
                   "vertical": "elevator nodes linked across BE floors with explicit cost_m=8.0 (per-floor frames)",
                   "entrance": "southernmost BE_0 door cluster (source has no entrance label)"},
        "floors": {s: {k: v for k, v in floors[s][2].items()
                       if k not in ("stop_ids", "elevator_ids", "stairs_ids")}
                   for s in STEMS},
        "be_graph": {"nodes": len(nodes), "edges": len(edges),
                     "vertical_elevator_edges": vertical,
                     "exhibits": len(exhibits), "reachable_exhibits": len(reachable)},
        "batch_no_obstacle": batch(200, 0.0, 5000),
        "batch_obstacle_0.4": batch(200, 0.4, 1000),
        "planning_sample": {"pairs": len(times),
                            "mean_ms": round(statistics.mean(times), 4),
                            "max_ms": round(max(times), 4),
                            "mean_cost_m": round(statistics.mean(pcosts), 2),
                            "mean_expanded": round(statistics.mean(expanded), 1)},
    }
    out = ROOT / "results" / "real_data.json"
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result["be_graph"], ensure_ascii=False))
    print(json.dumps(result["batch_no_obstacle"], ensure_ascii=False))
    print(json.dumps(result["batch_obstacle_0.4"], ensure_ascii=False))
    print(json.dumps(result["planning_sample"], ensure_ascii=False))
    print("wrote", out, out_map)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
