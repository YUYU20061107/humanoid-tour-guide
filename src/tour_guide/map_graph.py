"""室内语义地图：楼层/房间/展点节点图（JSON 数据驱动）。"""
from __future__ import annotations
import json, math
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Node:
    id: str
    name: str
    floor: int
    x: float
    y: float
    kind: str = "room"
    tags: list = field(default_factory=list)
    script: str = ""


class SemanticMap:
    """节点-边语义图。边代价 = 平面距离 + 跨层惩罚；窄通道加罚，体现人形机器人通行偏好。"""

    FLOOR_PENALTY_M = 8.0      # 每跨一层的等效距离代价（楼梯/电梯等待与风险）
    NARROW_WIDTH_M = 1.4       # 窄于此宽度的通道加罚
    NARROW_PENALTY = 1.5

    def __init__(self, nodes, edges, building=""):
        self.building = building
        self.nodes = {n.id: n for n in nodes}
        self.adj = {nid: [] for nid in self.nodes}
        self.blocked = set()   # frozenset({a,b}) 动态障碍边
        for e in edges:
            a, b = e["a"], e["b"]
            if a not in self.nodes or b not in self.nodes:
                raise ValueError(f"edge references unknown node: {a}-{b}")
            # cost_m 显式覆盖：跨层电梯边等平面坐标不可比的边直接给定等效代价
            w = e["cost_m"] if "cost_m" in e else self._edge_cost(
                self.nodes[a], self.nodes[b], e.get("width_m", 2.0))
            self.adj[a].append((b, w))
            self.adj[b].append((a, w))

    def _edge_cost(self, na: Node, nb: Node, width_m: float) -> float:
        d = math.hypot(na.x - nb.x, na.y - nb.y)
        d += self.FLOOR_PENALTY_M * abs(na.floor - nb.floor)
        if width_m < self.NARROW_WIDTH_M:
            d *= self.NARROW_PENALTY
        return d

    @classmethod
    def from_json(cls, path):
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        nodes = [Node(**n) for n in data["nodes"]]
        return cls(nodes, data["edges"], data.get("building", ""))

    def block_edge(self, a, b):
        self.blocked.add(frozenset((a, b)))

    def unblock_edge(self, a, b):
        self.blocked.discard(frozenset((a, b)))

    def unblock_all(self):
        self.blocked.clear()

    def neighbors(self, nid):
        return [(nb, w) for nb, w in self.adj[nid] if frozenset((nid, nb)) not in self.blocked]

    def heuristic(self, a, b):
        na, nb = self.nodes[a], self.nodes[b]
        if na.floor != nb.floor:
            return 0.0  # 跨层边代价可被 cost_m 覆盖，平面距离不再保证可采纳
        return math.hypot(na.x - nb.x, na.y - nb.y)  # 可采纳：不含跨层惩罚

    def find_by_keyword(self, keyword):
        kw = keyword.strip()
        hits = [n for n in self.nodes.values() if kw in n.name or any(kw in t for t in n.tags)]
        return hits

    def exhibits(self):
        return [n for n in self.nodes.values() if n.kind in ("exhibit", "lab")]
