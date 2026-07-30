"""厂商适配器模块"""
from .base import BaseAdapter, get_adapter, register_adapter
from .deepseek import DeepSeekAdapter
from .generic import GenericAdapter
from .glm import GLMAdapter
from .minimax import MiniMaxAdapter

__all__ = [
    "BaseAdapter",
    "get_adapter",
    "register_adapter",
    "DeepSeekAdapter",
    "GLMAdapter",
    "MiniMaxAdapter",
    "GenericAdapter",
]
