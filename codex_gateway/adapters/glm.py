"""GLM (智谱) 厂商适配器"""
from .base import BaseAdapter, register_adapter


class GLMAdapter(BaseAdapter):
    """GLM 适配器 - 通用 passthrough，无需特殊处理"""
    name = "glm"
    supported_models = ()


register_adapter("glm", GLMAdapter)
