"""Base adapter abstract class"""
from abc import ABC, abstractmethod
from typing import Optional


class BaseAdapter(ABC):
    """厂商适配器基类"""
    name: str = "base"
    supported_models: tuple = ()

    def apply_options(
        self,
        chat_body: dict,
        extra: dict,
        reasoning_effort: Optional[str] = None
    ) -> None:
        """在转换前修改 chat_body，注入厂商特定参数"""
        pass

    def process_response(
        self,
        chat_response: dict,
        show_reasoning: bool
    ) -> dict:
        """在转换后处理响应"""
        return chat_response


# 适配器注册表
_ADAPTERS: dict[str, type[BaseAdapter]] = {}


def register_adapter(name: str, adapter_class: type[BaseAdapter]) -> None:
    """注册适配器"""
    _ADAPTERS[name.lower()] = adapter_class


def get_adapter(name: str) -> BaseAdapter:
    """获取适配器实例"""
    adapter_class = _ADAPTERS.get(name.lower())
    if adapter_class is None:
        from .generic import GenericAdapter
        adapter_class = GenericAdapter
    return adapter_class()