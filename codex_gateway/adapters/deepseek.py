"""DeepSeek 厂商适配器"""
from typing import Optional
from .base import BaseAdapter, register_adapter


DEEPSEEK_REASONING_EFFORT_MAP = {
    "minimal": "high",
    "low": "high",
    "medium": "high",
    "high": "high",
    "xhigh": "max",
    "max": "max",
}


class DeepSeekAdapter(BaseAdapter):
    name = "deepseek"
    supported_models = ("deepseek-v4-flash", "deepseek-v4-pro")

    def apply_options(
        self,
        chat_body: dict,
        extra: dict,
        reasoning_effort: Optional[str] = None
    ) -> None:
        # 处理 thinking 参数
        thinking = extra.pop("thinking", None)
        if thinking is not None:
            chat_body["thinking"] = thinking
        elif reasoning_effort:
            chat_body["thinking"] = {"type": "enabled"}

        # 处理 reasoning_effort 映射
        if reasoning_effort:
            effort = DEEPSEEK_REASONING_EFFORT_MAP.get(str(reasoning_effort).lower())
            if effort:
                chat_body["reasoning_effort"] = effort

        # 处理 user_id
        if "user_id" in extra:
            chat_body["user_id"] = extra.pop("user_id")
        elif "user" in chat_body:
            chat_body["user_id"] = chat_body.pop("user")

        # DeepSeek 直接接收扩展字段
        for key, value in list(extra.items()):
            chat_body.setdefault(key, value)
            extra.pop(key, None)


register_adapter("deepseek", DeepSeekAdapter)