"""通用 OpenAI 兼容适配器 - 用于 Ollama, LM Studio, Jan 等本地模型"""
from .base import BaseAdapter, register_adapter


class GenericAdapter(BaseAdapter):
    """通用适配器，支持任何 OpenAI 兼容接口"""
    name = "generic"
    supported_models = ()


register_adapter("generic", GenericAdapter)
