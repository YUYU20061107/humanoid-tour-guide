import random, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))
from tour_guide import SemanticMap, NarrationEngine, TextSpeech, TourGuide, plan_path
from tour_guide.planner import replan_avoiding
from tour_guide.speech import StubASRTTS
import unittest

ROOT = Path(__file__).parent.parent


def smap():
    return SemanticMap.from_json(ROOT / "data" / "building_map.json")


def test_map_loads():
    smap_ = smap()
    assert len(smap_.nodes) == 9
    assert smap_.nodes["entrance"].floor == 1


def test_astar_finds_path():
    smap_ = smap()
    r = plan_path(smap_, "entrance", "roof_garden")
    assert r.ok and r.path[0] == "entrance" and r.path[-1] == "roof_garden" and r.cost_m > 0


def test_astar_same_node():
    smap_ = smap()
    r = plan_path(smap_, "entrance", "entrance")
    assert r.ok and r.path == ["entrance"] and r.cost_m == 0


def test_astar_unknown_node():
    smap_ = smap()
    assert not plan_path(smap_, "entrance", "nope").ok


def test_replan_avoids_blocked():
    smap_ = smap()
    r0 = plan_path(smap_, "entrance", "lab_gis")
    blocked = [(r0.path[0], r0.path[1])]
    r1, ok = replan_avoiding(smap_, "entrance", "lab_gis", blocked)
    assert ok and (r1.path[0], r1.path[1]) != blocked[0]


def test_full_tour_success():
    smap_ = smap()
    g = TourGuide(smap_, NarrationEngine(), TextSpeech(), rng=random.Random(1))
    log = g.run_tour(["hall_display", "lab_robot"], ["机器人实验室在哪"])
    assert log.success and log.trajectory[-1] == "entrance"
    states = [e["state"] for e in log.events]
    assert states[0] == "迎宾" and states[-1] == "送别"


def test_unknown_stop_is_handled():
    smap_ = smap()
    g = TourGuide(smap_, NarrationEngine(), TextSpeech())
    log = g.run_tour(["不存在的展点"])
    assert not log.success  # 异常被兜底记录而非崩溃
    assert any(e["state"] == "异常" for e in log.events)


def test_narration_template_and_llm_fallback():
    smap_ = smap()
    node = smap_.nodes["lab_robot"]
    assert "机器人" in NarrationEngine().narrate(node)
    bad = NarrationEngine(llm_fn=lambda p: (_ for _ in ()).throw(RuntimeError("no key")))
    assert "机器人" in bad.narrate(node)  # LLM 失败回退模板


def test_qa_keyword_and_fallback():
    smap_ = smap()
    eng = NarrationEngine()
    assert "极地" in eng.answer("极地遥感研究什么", smap_)
    assert "答不上来" in eng.answer("食堂几点开门", smap_)


def test_speech_stub_raises():
    try:
        StubASRTTS().say("hi"); raise AssertionError("should raise")
    except RuntimeError:
        pass


def test_skipped_stop_is_not_success():
    smap_ = smap()
    for nb, _ in list(smap_.adj["lab_robot"]):
        smap_.block_edge("lab_robot", nb)  # 展点孤立：跳点但流程走完
    g = TourGuide(smap_, NarrationEngine(), TextSpeech())
    log = g.run_tour(["lab_robot", "hall_display"])
    assert log.completed and not log.success
    assert log.skipped_stops == ["lab_robot"] and log.visited_stops == ["hall_display"]
    assert log.returned_to_start


def test_persistent_block_survives_replan():
    smap_ = smap()
    r0 = plan_path(smap_, "entrance", "lab_gis")
    smap_.block_edge(r0.path[0], r0.path[1])  # 持久封边
    r1, ok = replan_avoiding(smap_, "entrance", "lab_gis",
                             [(r0.path[-2], r0.path[-1])])
    assert frozenset((r0.path[0], r0.path[1])) in smap_.blocked  # 未被清掉
    assert frozenset((r0.path[-2], r0.path[-1])) not in smap_.blocked  # 临时边已解除


def test_return_failure_is_not_success():
    smap_ = smap()
    # 先到展点再封入口全部入边不可行（导览中途封边需外部钩子），
    # 改测：入口孤立时出发即失败、跳点且返程判定如实
    for nb, _ in list(smap_.adj["entrance"]):
        smap_.block_edge("entrance", nb)
    g = TourGuide(smap_, NarrationEngine(), TextSpeech())
    log = g.run_tour(["hall_display"])
    assert log.completed and not log.success and log.skipped_stops == ["hall_display"]


def test_mid_route_discovery_counts_sunk_cost():
    smap_ = smap()
    g = TourGuide(smap_, NarrationEngine(), TextSpeech(), rng=random.Random(3))
    log = g.run_tour(["roof_garden"], obstacle_prob=1.0, obstacle_discovery="mid")
    assert log.success and log.replans >= 1 and log.total_cost_m > 0
    assert log.trajectory[-1] == "entrance"


if __name__ == "__main__":
    fns = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_")]
    failed = 0
    for n, f in fns:
        try:
            f(); print(f"PASS {n}")
        except Exception as e:
            failed += 1; print(f"FAIL {n}: {e}")
    print(f"{len(fns)-failed}/{len(fns)} passed")
    raise SystemExit(1 if failed else 0)
