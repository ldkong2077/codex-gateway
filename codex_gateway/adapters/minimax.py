"""MiniMax 厂商适配器"""
from .base import BaseAdapter, register_adapter


class MiniMaxAdapter(BaseAdapter):
    name = "minimax"
    supported_models = ()

    def apply_options(self, chat_body: dict, extra: dict, reasoning_effort: str = None) -> None:
        # MiniMax 要求 temperature >= 1.0
        if chat_body.get("temperature") == 0:
            chat_body["temperature"] = 1.0

        # 注入 reasoning_split
        if "reasoning_split" not in extra:
            extra["reasoning_split"] = True


register_adapter("minimax", MiniMaxAdapter)
