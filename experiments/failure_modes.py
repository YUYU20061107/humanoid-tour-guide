"""失败模式压力实验：在 SlugTrails BE 真实图上量化导览何时真正失败。

原批量实验的障碍模型是「每段以 p=0.4 封路径上一条边、出发前发现」，
且旧 success 语义下跳点/返程失败仍记成功，成功率 1.0 近乎定义性。
本实验用严格成功语义（全展点到访 + 返回入口）测五类更真实的失败：
1. pre / mid：单边受阻出发前发现 vs 走到边前才发现（已付路程不退）；
2. persistent_k：整场导览持续封闭 k 条随机边（施工/活动管制）；
3. elevator_outage：8 条跨层电梯边全封（楼层隔离，楼梯未配对跨层）；
4. stop_isolated：首个展点全部入边封闭（展点搬迁/房间上锁）。
每条件 200 次随机 2–5 展点导览，种子固定。纯标准库。
输出 results/failure_modes.json。
"""
import json, random, statistics, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from tour_guide import SemanticMap, NarrationEngine, TextSpeech, TourGuide

TRIALS = 200


def load():
    smap = SemanticMap.from_json(ROOT / "data" / "real_building_map.json")
    entrance = next(n.id for n in smap.nodes.values() if n.kind == "entrance")
    exhibits = [n.id for n in smap.exhibits()]
    edges = sorted({tuple(sorted((a, b))) for a in smap.adj for b, _ in smap.adj[a]})
    vertical = [(a, b) for a, b in edges
                if smap.nodes[a].floor != smap.nodes[b].floor]
    return smap, entrance, exhibits, edges, vertical


def run_condition(name, setup, obstacle_prob=0.0, discovery="pre", seed0=20000):
    """setup(smap, rng, route) 在每场导览前施加持久封边；场后清除。"""
    smap, entrance, exhibits, edges, vertical = load()
    strict = completed = visited = planned = returned = replans = 0
    costs, skipped_per_tour = [], []
    for t in range(TRIALS):
        rng = random.Random(seed0 + t)
        route = rng.sample(exhibits, k=rng.randint(2, 5))
        setup(smap, rng, route, edges, vertical)
        g = TourGuide(smap, NarrationEngine(), TextSpeech(),
                      start=entrance, rng=rng)
        log = g.run_tour(route, obstacle_prob=obstacle_prob,
                         obstacle_discovery=discovery)
        smap.unblock_all()
        strict += log.success
        completed += log.completed
        visited += len(log.visited_stops)
        planned += len(route)
        returned += log.returned_to_start
        replans += log.replans
        costs.append(log.total_cost_m)
        skipped_per_tour.append(len(log.skipped_stops))
    return {
        "condition": name, "trials": TRIALS,
        "strict_success_rate": round(strict / TRIALS, 4),
        "completed_rate": round(completed / TRIALS, 4),
        "stop_visit_rate": round(visited / planned, 4),
        "return_rate": round(returned / TRIALS, 4),
        "mean_skipped_per_tour": round(statistics.mean(skipped_per_tour), 3),
        "mean_cost_m": round(statistics.mean(costs), 2),
        "total_replans": replans,
    }


def main():
    noop = lambda smap, rng, route, edges, vertical: None

    def persistent(k):
        def setup(smap, rng, route, edges, vertical):
            for a, b in rng.sample(edges, k=k):
                smap.block_edge(a, b)
        return setup

    def elevator_outage(smap, rng, route, edges, vertical):
        for a, b in vertical:
            smap.block_edge(a, b)

    def stop_isolated(smap, rng, route, edges, vertical):
        for nb, _ in smap.adj[route[0]]:
            smap.block_edge(route[0], nb)

    conditions = [
        run_condition("baseline_no_obstacle", noop),
        run_condition("single_edge_pre_p0.4", noop, obstacle_prob=0.4,
                      discovery="pre"),
        run_condition("single_edge_mid_p0.4", noop, obstacle_prob=0.4,
                      discovery="mid"),
        run_condition("single_edge_mid_p1.0", noop, obstacle_prob=1.0,
                      discovery="mid"),
    ]
    for k in (5, 20, 50, 100, 200):
        conditions.append(run_condition(f"persistent_{k}_edges", persistent(k)))
    conditions.append(run_condition("elevator_outage_all_vertical", elevator_outage))
    conditions.append(run_condition("first_stop_isolated", stop_isolated))

    smap, entrance, exhibits, edges, vertical = load()
    result = {
        "graph": {"nodes": len(smap.nodes), "edges": len(edges),
                  "exhibits": len(exhibits), "vertical_edges": len(vertical),
                  "entrance": entrance},
        "success_definition": "strict: all stops visited AND returned to entrance; "
                              "completed: flow finished without exception (skips allowed)",
        "conditions": conditions,
    }
    out = ROOT / "results" / "failure_modes.json"
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    for c in conditions:
        print(f"{c['condition']:32s} strict={c['strict_success_rate']:.3f} "
              f"visit={c['stop_visit_rate']:.3f} return={c['return_rate']:.3f} "
              f"skip/tour={c['mean_skipped_per_tour']:.2f} "
              f"cost={c['mean_cost_m']:.1f} replans={c['total_replans']}")
    print("wrote", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
