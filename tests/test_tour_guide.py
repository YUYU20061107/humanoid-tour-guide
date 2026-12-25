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
