"""导览状态机：迎宾→选点→导航→讲解→问答→送别，含异常处理与避障重规划。"""
from __future__ import annotations
import enum, random
from dataclasses import dataclass, field
from .planner import plan_path, replan_avoiding


class TourState(enum.Enum):
    GREET = "迎宾"
    SELECT = "选点"
    NAVIGATE = "导航"
    NARRATE = "讲解"
    QA = "问答"
    FAREWELL = "送别"
    ERROR = "异常"


@dataclass
class TourLog:
    events: list = field(default_factory=list)
    trajectory: list = field(default_factory=list)   # 实际经过节点序列
    total_cost_m: float = 0.0
    replans: int = 0
    success: bool = False

    def add(self, state, msg):
        self.events.append({"state": state.value, "msg": msg})


class TourGuide:
    def __init__(self, smap, narration, speech, start="entrance", speed_mps=0.6, rng=None):
        self.smap, self.narration, self.speech = smap, narration, speech
        self.start, self.speed = start, speed_mps
        self.rng = rng or random.Random()
        self.state = TourState.GREET
        self.current = start

    def _say(self, log, state, text):
        self.state = state
        self.speech.say(text)
        log.add(state, text)

    def run_tour(self, stops, questions=None, obstacle_prob=0.0):
        """完整导览：stops 为展点 id 序列；obstacle_prob 仿真途中随机封边触发重规划。"""
        log = TourLog()
        log.trajectory.append(self.current)
        try:
            self._say(log, TourState.GREET, "您好，我是学院楼导览机器人，很高兴为您服务。")
            self._say(log, TourState.SELECT, f"本次导览共 {len(stops)} 个展点，我们出发。")
            for stop in stops:
                if stop not in self.smap.nodes:
                    raise ValueError(f"未知展点: {stop}")
                if not self._navigate(log, stop, obstacle_prob):
                    self._say(log, TourState.ERROR, f"前往{self.smap.nodes[stop].name}的路线暂时不通，已跳过该展点。")
                    continue
                node = self.smap.nodes[stop]
                self._say(log, TourState.NARRATE, self.narration.narrate(node))
            for q in (questions or []):
                self._say(log, TourState.QA, f"问：{q}")
                self._say(log, TourState.QA, self.narration.answer(q, self.smap))
            # 返回入口送别
            self._navigate(log, self.start, obstacle_prob)
            self._say(log, TourState.FAREWELL, "导览结束，感谢参观，祝您愉快！")
            log.success = True
        except Exception as exc:  # 异常兜底：记录并安全结束，不崩溃
            self.state = TourState.ERROR
            log.add(TourState.ERROR, f"异常终止：{exc}")
        return log

    def _navigate(self, log, goal, obstacle_prob):
        res = plan_path(self.smap, self.current, goal)
        if not res.ok:
            return False
        # 仿真：以 obstacle_prob 概率封锁路径中段一条边，触发重规划
        if obstacle_prob and len(res.path) > 2 and self.rng.random() < obstacle_prob:
            i = self.rng.randrange(len(res.path) - 1)
            blocked = [(res.path[i], res.path[i + 1])]
            log.add(TourState.NAVIGATE, f"检测到通道受阻：{blocked[0][0]}→{blocked[0][1]}，正在重规划。")
            res2, ok = replan_avoiding(self.smap, self.current, goal, blocked)
            log.replans += 1
            if ok:
                res = res2
            else:
                return False
        names = " → ".join(self.smap.nodes[n].name for n in res.path)
        eta = res.cost_m / self.speed
        log.add(TourState.NAVIGATE, f"路线：{names}；等效距离 {res.cost_m:.1f} m，预计 {eta:.0f} s。")
        log.total_cost_m += res.cost_m
        log.trajectory.extend(res.path[1:])
        self.current = goal
        return True
