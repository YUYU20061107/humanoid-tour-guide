"""导览状态机：迎宾→选点→导航→讲解→问答→送别，含异常处理与避障重规划。

成功语义（严格）：全部展点实际到访且成功返回起点才记 success；
流程未崩溃但有展点跳过/返程失败只记 completed，不冒充任务成功。
"""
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
    success: bool = False          # 严格成功：全展点到访 + 返回起点
    completed: bool = False        # 流程走完未崩溃（可含跳点/返程失败）
    visited_stops: list = field(default_factory=list)
    skipped_stops: list = field(default_factory=list)
    returned_to_start: bool = False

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

    def run_tour(self, stops, questions=None, obstacle_prob=0.0,
                 obstacle_discovery="pre"):
        """完整导览：stops 为展点 id 序列。

        obstacle_prob 仿真途中随机封边触发重规划；obstacle_discovery="pre"
        为出发前发现（原模型），"mid" 为已走完路径前段、抵达受阻边前才发现，
        已付出的路程计入总代价且只能从中间节点重规划（更接近真机感知）。
        地图上预先 block_edge 的持久封边在整场导览中持续生效。
        """
        if obstacle_discovery not in ("pre", "mid"):
            raise ValueError(f"未知 obstacle_discovery: {obstacle_discovery}")
        log = TourLog()
        log.trajectory.append(self.current)
        try:
            self._say(log, TourState.GREET, "您好，我是学院楼导览机器人，很高兴为您服务。")
            self._say(log, TourState.SELECT, f"本次导览共 {len(stops)} 个展点，我们出发。")
            for stop in stops:
                if stop not in self.smap.nodes:
                    raise ValueError(f"未知展点: {stop}")
                if not self._navigate(log, stop, obstacle_prob, obstacle_discovery):
                    log.skipped_stops.append(stop)
                    self._say(log, TourState.ERROR, f"前往{self.smap.nodes[stop].name}的路线暂时不通，已跳过该展点。")
                    continue
                log.visited_stops.append(stop)
                node = self.smap.nodes[stop]
                self._say(log, TourState.NARRATE, self.narration.narrate(node))
            for q in (questions or []):
                self._say(log, TourState.QA, f"问：{q}")
                self._say(log, TourState.QA, self.narration.answer(q, self.smap))
            # 返回入口送别：返程失败如实记账，不冒充成功
            log.returned_to_start = self._navigate(
                log, self.start, obstacle_prob, obstacle_discovery)
            if log.returned_to_start:
                self._say(log, TourState.FAREWELL, "导览结束，感谢参观，祝您愉快！")
            else:
                self._say(log, TourState.ERROR, "返回入口的路线暂时不通，导览在此结束，请工作人员协助。")
            log.completed = True
            log.success = (not log.skipped_stops) and log.returned_to_start
        except Exception as exc:  # 异常兜底：记录并安全结束，不崩溃
            self.state = TourState.ERROR
            log.add(TourState.ERROR, f"异常终止：{exc}")
        return log

    def _edge_cost(self, a, b):
        for nb, w in self.smap.adj[a]:
            if nb == b:
                return w
        raise KeyError(f"无边 {a}-{b}")

    def _traverse(self, log, path):
        """沿 path 实际行走：累加代价、记轨迹、更新当前位置。"""
        for a, b in zip(path, path[1:]):
            log.total_cost_m += self._edge_cost(a, b)
        log.trajectory.extend(path[1:])
        if path:
            self.current = path[-1]

    def _navigate(self, log, goal, obstacle_prob, obstacle_discovery="pre"):
        res = plan_path(self.smap, self.current, goal)
        if not res.ok:
            return False
        # 仿真：以 obstacle_prob 概率封锁路径中一条边，触发重规划
        if obstacle_prob and len(res.path) > 2 and self.rng.random() < obstacle_prob:
            i = self.rng.randrange(len(res.path) - 1)
            blocked = [(res.path[i], res.path[i + 1])]
            log.add(TourState.NAVIGATE, f"检测到通道受阻：{blocked[0][0]}→{blocked[0][1]}，正在重规划。")
            log.replans += 1
            if obstacle_discovery == "mid" and i > 0:
                # 已走到受阻边前：前段路程已付出，只能从中间节点绕行；
                # 绕行失败时机器人停在中间节点（current 随之更新），不瞬移回起点。
                self._traverse(log, res.path[:i + 1])
                res2, ok = replan_avoiding(self.smap, self.current, goal, blocked)
                if not ok:
                    return False
                self._traverse(log, res2.path)
                return True
            res2, ok = replan_avoiding(self.smap, self.current, goal, blocked)
            if ok:
                res = res2
            else:
                return False
        names = " → ".join(self.smap.nodes[n].name for n in res.path)
        eta = res.cost_m / self.speed
        log.add(TourState.NAVIGATE, f"路线：{names}；等效距离 {res.cost_m:.1f} m，预计 {eta:.0f} s。")
        self._traverse(log, res.path)
        return True
