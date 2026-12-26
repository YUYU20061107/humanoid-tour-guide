"""A* 路径规划 + 避障重规划。"""
from __future__ import annotations
import heapq, time
from dataclasses import dataclass


@dataclass
class PlanResult:
    path: list          # 节点 id 序列，失败为空
    cost_m: float       # 等效距离代价（米）
    expanded: int       # 展开节点数
    elapsed_ms: float
    ok: bool


def plan_path(smap, start, goal):
    t0 = time.perf_counter()
    if start not in smap.nodes or goal not in smap.nodes:
        return PlanResult([], float("inf"), 0, 0.0, False)
    open_heap = [(smap.heuristic(start, goal), 0.0, start)]
    came, gscore, expanded = {}, {start: 0.0}, 0
    while open_heap:
        _, g, cur = heapq.heappop(open_heap)
        if g > gscore.get(cur, float("inf")):
            continue
        expanded += 1
        if cur == goal:
            path = [cur]
            while cur in came:
                cur = came[cur]
                path.append(cur)
            path.reverse()
            return PlanResult(path, g, expanded, (time.perf_counter() - t0) * 1000, True)
        for nb, w in smap.neighbors(cur):
            ng = g + w
            if ng < gscore.get(nb, float("inf")):
                gscore[nb] = ng
                came[nb] = cur
                heapq.heappush(open_heap, (ng + smap.heuristic(nb, goal), ng, nb))
    return PlanResult([], float("inf"), expanded, (time.perf_counter() - t0) * 1000, False)


def replan_avoiding(smap, start, goal, blocked_edges):
    """把障碍边临时封锁后重规划，返回 (PlanResult, 是否绕行成功)。"""
    prior = set(smap.blocked)  # 持久封边（如施工封闭）不得被一次重规划清掉
    for a, b in blocked_edges:
        smap.block_edge(a, b)
    try:
        res = plan_path(smap, start, goal)
    finally:
        smap.blocked = prior
    return res, res.ok
