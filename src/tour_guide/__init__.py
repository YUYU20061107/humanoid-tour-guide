"""人形机器人室内导览系统（仿真优先，纯标准库）。"""
from .map_graph import SemanticMap, Node
from .planner import plan_path, PlanResult
from .guide import TourGuide, TourState
from .narration import NarrationEngine
from .speech import TextSpeech, SpeechIO

__all__ = ["SemanticMap", "Node", "plan_path", "PlanResult", "TourGuide", "TourState", "NarrationEngine", "TextSpeech", "SpeechIO"]
__version__ = "0.1.0"
