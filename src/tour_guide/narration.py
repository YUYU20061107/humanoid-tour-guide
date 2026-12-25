"""讲解内容生成：模板引擎 + 可插拔 LLM 接口（无 key 时本地模板）。"""
from __future__ import annotations


class NarrationEngine:
    """llm_fn: 可选回调 (prompt:str)->str。未注入或调用失败时回退本地模板，保证离线可用。"""

    def __init__(self, llm_fn=None, style="formal"):
        self.llm_fn = llm_fn
        self.style = style

    def narrate(self, node, audience="visitor"):
        base = node.script or f"这里是{node.name}。"
        if self.llm_fn:
            try:
                out = self.llm_fn(f"为{audience}讲解{node.name}（{node.floor}楼）：{base}")
                if out and out.strip():
                    return out.strip()
            except Exception:
                pass  # 回退模板，不中断导览
        return f"各位好，现在到达{node.name}。{base}"

    def answer(self, question, smap):
        """问答：先在语义地图里按关键词检索展点，命中则用其讲解稿作答；未命中给兜底话术。"""
        for token in _tokens(question):
            hits = smap.find_by_keyword(token)
            if hits:
                n = hits[0]
                return f"您问的应该是{n.name}（{n.floor}楼）。{n.script}"
        if self.llm_fn:
            try:
                out = self.llm_fn(question)
                if out and out.strip():
                    return out.strip()
            except Exception:
                pass
        return "这个问题我暂时答不上来，您可以换个说法，或问我某个实验室、展点的位置与介绍。"


def _tokens(text):
    # 简易中文关键词切分：2-4 字滑窗，供地图检索
    s = "".join(ch for ch in text if ch.isalnum() or "\u4e00" <= ch <= "\u9fff")
    return [s[i:i + n] for n in (4, 3, 2) for i in range(len(s) - n + 1)]
