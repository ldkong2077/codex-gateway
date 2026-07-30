"""Base adapter class"""


class BaseAdapter:
    """厂商适配器基类（带默认实现，子类按需覆盖钩子方法）"""
    name: str = "base"
    supported_models: tuple = ()

    def apply_options(
        self,
        chat_body: dict,
        extra: dict,
        reasoning_effort: str | None = None
    ) -> None:
        """在转换前修改 chat_body，注入厂商特定参数"""
        pass

    def process_response(
        self,
        chat_response: dict,
        show_reasoning: bool
    ) -> dict:
        """在转换后处理响应（非流式路径）"""
        return chat_response

    def process_chunk(
        self,
        delta: dict,
        show_reasoning: bool
    ) -> dict:
        """处理流式响应的每个 delta（流式路径），返回修改后的 delta。

        默认原样透传。厂商适配器可覆盖此方法做字段映射/内容修正，
        与非流式的 process_response 形成对称的归一化入口。
        """
        return delta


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
