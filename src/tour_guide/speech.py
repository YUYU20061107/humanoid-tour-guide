"""语音接口抽象：ASR/TTS stub + 文本模式。真机接入时替换实现即可，上层状态机不变。"""
from __future__ import annotations
from dataclasses import dataclass, field


@dataclass
class SpeechIO:
    """接口契约：say(text) 播报；listen() 返回识别文本（无输入返回 None）。"""
    def say(self, text): raise NotImplementedError
    def listen(self): raise NotImplementedError


@dataclass
class TextSpeech(SpeechIO):
    """文本模式：播报记入日志，输入来自预置队列（仿真/测试用）。"""
    inputs: list = field(default_factory=list)
    spoken: list = field(default_factory=list)

    def say(self, text):
        self.spoken.append(text)
        return text

    def listen(self):
        return self.inputs.pop(0) if self.inputs else None


class StubASRTTS(SpeechIO):
    """真机占位：明确报错而非假装可用，提醒接入具体 SDK（讯飞/Whisper/ Piper 等）。"""
    def say(self, text):
        raise RuntimeError("TTS 未接入：请注入具体 TTS 实现或使用 TextSpeech 文本模式")

    def listen(self):
        raise RuntimeError("ASR 未接入：请注入具体 ASR 实现或使用 TextSpeech 文本模式")
