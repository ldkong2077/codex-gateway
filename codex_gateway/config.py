import json
import os
import re
from dataclasses import dataclass, asdict
from datetime import datetime

CONFIG_DIR = os.path.abspath(
    os.environ.get(
        "CODEX_GATEWAY_CONFIG_DIR",
        os.path.join(os.path.expanduser("~"), ".config", "codex-gateway"),
    )
)
CONFIG_FILE = os.path.abspath(os.environ.get("CODEX_GATEWAY_CONFIG_FILE", os.path.join(CONFIG_DIR, "models.json")))
DEFAULT_PORT = int(os.environ.get("GATEWAY_PORT", "8899"))
DEFAULT_DEEPSEEK_API_BASE = "https://api.deepseek.com"
PROVIDER_PRESETS = {
    "deepseek": {
        "name": "DeepSeek",
        "default_api_base": DEFAULT_DEEPSEEK_API_BASE,
        "models": ("deepseek-v4-flash", "deepseek-v4-pro"),
    },
    "minimax": {
        "name": "MiniMax",
        "default_api_base": "https://api.minimaxi.com",
        "models": (),
    },
    "glm": {
        "name": "GLM",
        "default_api_base": "https://open.bigmodel.cn/api/paas",
        "models": (),
    },
    "generic": {
        "name": "OpenAI 兼容",
        "default_api_base": "",
        "models": (),
    },
    "ollama": {
        "name": "Ollama",
        "default_api_base": "http://localhost:11434/v1/chat/completions",
        "models": (),
    },
    "lmstudio": {
        "name": "LM Studio",
        "default_api_base": "http://localhost:1234/v1/chat/completions",
        "models": (),
    },
    "jan": {
        "name": "Jan",
        "default_api_base": "http://localhost:1337/v1/chat/completions",
        "models": (),
    },
}
SUPPORTED_MODELS = PROVIDER_PRESETS["deepseek"]["models"]
SUPPORTED_PROVIDERS = tuple(PROVIDER_PRESETS.keys())

# 全局统计和日志（内存中）
stats = {
    "total_requests": 0,
    "total_input_tokens": 0,
    "total_output_tokens": 0,
    "active_index": -1,
}

# 最近的请求日志（最多存100条）
logs = []
LOG_MAX = 100


def add_log(time: str, model: str, msg: str, error: bool = False):
    logs.insert(0, {"time": time, "model": model, "msg": msg, "error": error})
    while len(logs) > LOG_MAX:
        logs.pop()


def get_stats() -> dict:
    return stats.copy()


def update_stats(input_tokens: int = 0, output_tokens: int = 0):
    stats["total_requests"] += 1
    stats["total_input_tokens"] += input_tokens
    stats["total_output_tokens"] += output_tokens


def reset_stats():
    """重置统计数据"""
    stats["total_requests"] = 0
    stats["total_input_tokens"] = 0
    stats["total_output_tokens"] = 0


def get_logs() -> list:
    return logs


def resolve_api_key(raw_key: str) -> str:
    """解析 API Key，支持 $ENV_VAR 或 env:ENV_VAR 引用环境变量"""
    if not raw_key:
        return raw_key
    m = re.match(r'^(?:\$|env:)([A-Za-z_][A-Za-z0-9_]*)', raw_key)
    if m:
        return os.environ.get(m.group(1), raw_key)
    return raw_key


def mask_api_key(raw_key: str) -> str:
    """脱敏显示 API Key"""
    if not raw_key:
        return ""
    if re.match(r'^(?:\$|env:)', raw_key):
        return raw_key
    if len(raw_key) <= 8:
        return "***"
    return raw_key[:4] + "***" + raw_key[-4:]


@dataclass
class ModelConfig:
    remark: str              # 显示名称
    model: str               # API 用的模型名
    api_url: str             # 后端 Chat Completions 地址
    api_key: str             # API Key
    provider: str = "deepseek"  # 厂商适配器
    system_prompt: str = ""  # 自定义系统提示词（留空则使用原样）
    show_reasoning: bool = False  # 是否显示思考过程


def load_models() -> list[ModelConfig]:
    if not os.path.exists(CONFIG_FILE):
        return []
    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        # 兼容旧格式
        model_list = data.get("models", [])
        result = []
        active_source_index = data.get("active_index", -1)
        active_result_index = -1
        for source_index, m in enumerate(model_list):
            if isinstance(m, dict):
                config = _model_from_dict(m)
            else:
                config = ModelConfig(
                    remark=m.get("remark", m.get("name", "未知")),
                    model=m.get("model", ""),
                    api_url=m.get("api_url", ""),
                    api_key=m.get("api_key", ""),
                    provider=_infer_provider(m.get("model", ""), m.get("api_url", "")),
                    system_prompt=m.get("system_prompt", ""),
                    show_reasoning=m.get("show_reasoning", False),
                )
            result.append(config)
            if source_index == active_source_index:
                active_result_index = len(result) - 1
        if result and active_result_index == -1:
            active_result_index = 0
        stats["active_index"] = active_result_index
        return result
    except (json.JSONDecodeError, KeyError, TypeError):
        return []


def save_models(models: list[ModelConfig]) -> None:
    os.makedirs(CONFIG_DIR, exist_ok=True)
    data = {
        "models": [asdict(m) for m in models],
        "active_index": stats.get("active_index", -1),
    }
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def save_active_index(idx: int):
    if not os.path.exists(CONFIG_FILE):
        return
    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        data["active_index"] = idx
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        stats["active_index"] = idx
    except Exception:
        pass


def _model_from_dict(data: dict) -> ModelConfig:
    provider = _normalize_provider(data.get("provider") or _infer_provider(data.get("model", ""), data.get("api_url", "")))
    return ModelConfig(
        remark=data.get("remark", data.get("name", "未知")),
        model=data.get("model", ""),
        api_url=data.get("api_url", ""),
        api_key=data.get("api_key", ""),
        provider=provider,
        system_prompt=data.get("system_prompt", ""),
        show_reasoning=data.get("show_reasoning", False),
    )


def _infer_provider(model: str, api_url: str) -> str:
    text = f"{model} {api_url}".lower()
    if "deepseek" in text:
        return "deepseek"
    if "minimax" in text or "minimaxi" in text:
        return "minimax"
    if "glm" in text or "bigmodel" in text or "zhipu" in text:
        return "glm"
    return "generic"


def _normalize_provider(provider: str) -> str:
    provider = (provider or "generic").strip().lower()
    if provider not in SUPPORTED_PROVIDERS:
        raise ValueError(f"不支持的厂商类型: {provider}")
    return provider


def _normalize_api_url(api_url: str, provider: str = "deepseek") -> str:
    provider = _normalize_provider(provider)
    default_base = PROVIDER_PRESETS[provider]["default_api_base"]
    api_url = (api_url or default_base).rstrip("/")
    if api_url.endswith("/v1/chat/completions"):
        return api_url
    if api_url.endswith("/v1"):
        return api_url + "/chat/completions"
    return api_url + "/v1/chat/completions"


def _validate_model_name(model: str, provider: str = "deepseek") -> str:
    provider = _normalize_provider(provider)
    model = (model or "").strip()
    if not model:
        raise ValueError("模型名称不能为空")
    if provider == "deepseek" and model not in SUPPORTED_MODELS:
        supported = ", ".join(SUPPORTED_MODELS)
        raise ValueError(f"仅支持 DeepSeek 模型: {supported}")
    return model


def add_model(remark: str, model: str, api_url: str, api_key: str, provider: str = "deepseek", system_prompt: str = "", show_reasoning: bool = False) -> ModelConfig:
    models = load_models()
    provider = _normalize_provider(provider)
    model = _validate_model_name(model, provider)
    api_url = _normalize_api_url(api_url, provider)
    new_model = ModelConfig(remark=remark, model=model, api_url=api_url, api_key=api_key, provider=provider, system_prompt=system_prompt, show_reasoning=show_reasoning)
    models.append(new_model)
    save_models(models)
    # 如果是第一个模型，自动选中
    if len(models) == 1:
        save_active_index(0)
    return new_model


def update_model(index: int, remark: str, model: str, api_url: str, api_key: str, provider: str = "deepseek", system_prompt: str = "", show_reasoning: bool = False) -> ModelConfig | None:
    models = load_models()
    if 0 <= index < len(models):
        provider = _normalize_provider(provider)
        model = _validate_model_name(model, provider)
        api_url = _normalize_api_url(api_url, provider) if api_url else models[index].api_url
        models[index] = ModelConfig(remark=remark, model=model, api_url=api_url, api_key=api_key, provider=provider, system_prompt=system_prompt, show_reasoning=show_reasoning)
        save_models(models)
        return models[index]
    return None


def delete_model(index: int) -> bool:
    models = load_models()
    if 0 <= index < len(models):
        models.pop(index)
        save_models(models)
        # 如果删了当前选中的，调整 active_index
        if stats.get("active_index", -1) >= len(models):
            stats["active_index"] = len(models) - 1
            save_active_index(stats["active_index"])
        return True
    return False


def export_models() -> dict:
    """导出所有模型配置（不含真实 API Key）"""
    models = load_models()
    return {
        "version": "1.0",
        "exported_at": datetime.now().isoformat(),
        "models": [
            {
                "remark": m.remark,
                "model": m.model,
                "api_url": m.api_url,
                "provider": m.provider,
                "system_prompt": m.system_prompt,
                "show_reasoning": m.show_reasoning,
                # 不导出 api_key
            }
            for m in models
        ]
    }


def import_models(data: dict, api_keys: dict) -> int:
    """导入模型配置，api_keys 是 {index: "api_key"} 映射"""
    imported = 0
    for i, m in enumerate(data.get("models", [])):
        api_key = api_keys.get(i, "")
        add_model(
            remark=m.get("remark", ""),
            model=m.get("model", ""),
            api_url=m.get("api_url", ""),
            api_key=api_key,
            provider=m.get("provider", "generic"),
            system_prompt=m.get("system_prompt", ""),
            show_reasoning=m.get("show_reasoning", False),
        )
        imported += 1
    return imported
