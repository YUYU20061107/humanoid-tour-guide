"""一键 demo：仿真完整导览 + 批量成功率实验，输出日志与指标 JSON。"""
import json, random, statistics, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent / "src"))
from tour_guide import SemanticMap, NarrationEngine, TextSpeech, TourGuide, plan_path

ROOT = Path(__file__).parent


def main():
    smap = SemanticMap.from_json(ROOT / "data" / "building_map.json")
    stops = ["hall_display", "lab_remote", "lab_photo", "lab_gis", "lab_robot", "roof_garden"]
    questions = ["机器人实验室在哪", "极地遥感是做什么的", "食堂几点开门"]
    guide = TourGuide(smap, NarrationEngine(), TextSpeech(), rng=random.Random(42))
    log = guide.run_tour(stops, questions, obstacle_prob=0.5)
    print(f"=== 仿真导览（{smap.building}）===")
    for e in log.events:
        print(f"[{e['state']}] {e['msg']}")
    print(f"\n轨迹节点数={len(log.trajectory)} 总等效距离={log.total_cost_m:.1f} m 重规划={log.replans} 成功={log.success}")

    # 批量实验：随机展点组合 × 障碍概率，测任务成功率
    exhibits = [n.id for n in smap.exhibits()]
    trials, ok_count, costs, replans = 200, 0, [], 0
    for t in range(trials):
        rng = random.Random(1000 + t)
        route = rng.sample(exhibits, k=rng.randint(2, 5))
        g = TourGuide(smap, NarrationEngine(), TextSpeech(), rng=rng)
        lg = g.run_tour(route, obstacle_prob=0.4)
        ok_count += lg.success
        costs.append(lg.total_cost_m)
        replans += lg.replans
    # 规划耗时：全点对
    times = []
    for a in smap.nodes:
        for b in smap.nodes:
            if a != b:
                times.append(plan_path(smap, a, b).elapsed_ms)
    metrics = {
        "demo_success": log.success, "demo_cost_m": round(log.total_cost_m, 2),
        "demo_replans": log.replans, "demo_trajectory_nodes": len(log.trajectory),
        "batch_trials": trials, "batch_success_rate": ok_count / trials,
        "batch_mean_cost_m": round(statistics.mean(costs), 2),
        "batch_total_replans": replans,
        "plan_pairs": len(times), "plan_mean_ms": round(statistics.mean(times), 4),
        "plan_max_ms": round(max(times), 4),
        "map_nodes": len(smap.nodes),
    }
    print("\n=== 指标 ===")
    print(json.dumps(metrics, ensure_ascii=False, indent=2))
    (ROOT / "results").mkdir(exist_ok=True)
    (ROOT / "results" / "metrics.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")
    (ROOT / "results" / "demo_log.json").write_text(json.dumps(
        {"events": log.events, "trajectory": log.trajectory}, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0 if log.success else 1


if __name__ == "__main__":
    raise SystemExit(main())
