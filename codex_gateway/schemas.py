"""Pydantic 请求模型 — 端点入参校验与 OpenAPI schema"""

from pydantic import BaseModel, Field

# 本地推理服务不强制要求 API Key
LOCAL_PROVIDERS = ("ollama", "lmstudio", "jan")


class ModelCreate(BaseModel):
    """新增模型配置"""
    remark: str = Field(min_length=1, max_length=200, description="显示名称")
    model: str = Field(min_length=1, max_length=200, description="API 模型名")
    api_url: str = Field(min_length=1, max_length=2000, description="后端 Chat Completions 地址")
    api_key: str = Field(default="", max_length=2000, description="API Key（支持 $ENV_VAR / env:ENV_VAR）")
    provider: str = Field(default="deepseek", max_length=50, description="厂商适配器")
    system_prompt: str = Field(default="", max_length=20000, description="自定义系统提示词")
    show_reasoning: bool = Field(default=False, description="是否显示思考过程")

    def require_api_key(self) -> bool:
        return self.provider not in LOCAL_PROVIDERS


class ModelUpdate(ModelCreate):
    """更新模型配置：api_key 为空/None/脱敏值时保留原 Key"""
    api_key: str | None = Field(default=None, max_length=2000, description="留空则保留原 Key")


class ImportPayload(BaseModel):
    """导入配置请求体"""
    data: dict = Field(default_factory=dict, description="export 导出的配置数据")
    api_keys: dict = Field(default_factory=dict, description="{index: api_key} 映射")
