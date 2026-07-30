import json
import os
import re
import threading
import uuid
from dataclasses import asdict, dataclass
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
        "default_api_base": "https://api.minimaxi.com/v1",
        "models": ("MiniMax-M2", "MiniMax-M2.1", "MiniMax-M2.5", "MiniMax-M2.7"),
    },
    "glm": {
        "name": "GLM",
        "default_api_base": "https://open.bigmodel.cn/api/paas/v4",
        "models": ("glm-4.6", "glm-4.5", "glm-4.5-air", "glm-4.5-flash", "glm-5", "glm-5-air"),
    },
    "kimi": {
        "name": "Kimi / Moonshot",
        "default_api_base": "https://api.moonshot.cn/v1",
        "models": ("kimi-k2.6", "kimi-k2.5", "kimi-k2-0905-preview", "kimi-latest"),
    },
    "mimo": {
        "name": "Xiaomi MiMo",
        "default_api_base": "https://api.xiaomimimo.com/v1",
        "models": ("mimo-v2.5-pro", "mimo-v2.5", "mimo-v2-omni", "xiaomi/mimo-v2.5-pro"),
    },
    "qwen": {
        "name": "Qwen / DashScope",
        "default_api_base": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "models": ("qwen3-coder-plus", "qwen3-max", "qwen3-plus", "qwen3-turbo"),
    },
    "doubao": {
        "name": "Doubao / Volcengine",
        "default_api_base": "https://ark.cn-beijing.volces.com/api/v3",
        "models": (),
    },
    "ernie": {
        "name": "ERNIE / Qianfan",
        "default_api_base": "https://qianfan.baidubce.com/v2",
        "models": ("ernie-5.0", "ernie-4.5-turbo-vl", "ernie-x1-turbo"),
    },
    "hunyuan": {
        "name": "Hunyuan / Tencent",
        "default_api_base": "https://api.hunyuan.cloud.tencent.com/v1",
        "models": ("hunyuan-turbos-latest", "hunyuan-t1-latest"),
    },
    "siliconflow": {
        "name": "SiliconFlow",
        "default_api_base": "https://api.siliconflow.cn/v1",
        "models": ("deepseek-ai/DeepSeek-V3.2", "Qwen/Qwen3-Coder-480B-A35B-Instruct"),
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
PROVIDER_HINTS = {
    "deepseek": ("deepseek",),
    "minimax": ("minimax", "minimaxi"),
    "glm": ("glm", "bigmodel", "zhipu"),
    "kimi": ("kimi", "moonshot"),
    "mimo": ("mimo", "xiaomi"),
    "qwen": ("qwen", "dashscope", "aliyun"),
    "doubao": ("doubao", "volces", "volcengine", "ark.cn"),
    "ernie": ("ernie", "qianfan", "baidubce"),
    "hunyuan": ("hunyuan", "tencent"),
    "siliconflow": ("siliconflow",),
    "ollama": ("ollama", "11434"),
    "lmstudio": ("lmstudio", "lm-studio", "1234"),
    "jan": ("jan", "1337"),
}
_CONFIG_LOCK = threading.RLock()

# 全局统计和日志。
# 注意：设计上假定网关以单进程运行（uvicorn 单 worker）。多 worker 部署时
# 内存计数各自独立，stats.json 为最后写入者覆盖；logs.jsonl 追加写入基本安全。
stats = {
    "total_requests": 0,
    "total_input_tokens": 0,
    "total_output_tokens": 0,
    "active_index": -1,
}

# 最近的请求日志（最多存100条）
logs = []
LOG_MAX = 100
_LOGS_FILE_MAX_BYTES = 512 * 1024


def _stats_file() -> str:
    return os.path.join(CONFIG_DIR, "stats.json")


def _logs_file() -> str:
    return os.path.join(CONFIG_DIR, "logs.jsonl")


def _persist_stats() -> None:
    """将统计计数原子写入 stats.json（失败不影响请求链路）"""
    try:
        _atomic_write_json(_stats_file(), {
            "total_requests": stats["total_requests"],
            "total_input_tokens": stats["total_input_tokens"],
            "total_output_tokens": stats["total_output_tokens"],
        })
    except OSError:
        pass


def _persist_log_entry(entry: dict) -> None:
    """将日志条目以 JSONL 追加写入 logs.jsonl，超限时裁剪为最近 LOG_MAX 条"""
    try:
        path = _logs_file()
        os.makedirs(CONFIG_DIR, exist_ok=True)
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        if os.path.getsize(path) > _LOGS_FILE_MAX_BYTES:
            with open(path, encoding="utf-8") as f:
                lines = f.readlines()[-LOG_MAX:]
            tmp = path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                f.writelines(lines)
            os.replace(tmp, path)
    except OSError:
        pass


def load_persisted_state() -> None:
    """启动时从磁盘恢复统计计数和最近日志"""
    with _CONFIG_LOCK:
        try:
            with open(_stats_file(), encoding="utf-8") as f:
                saved = json.load(f)
            for key in ("total_requests", "total_input_tokens", "total_output_tokens"):
                value = saved.get(key)
                if isinstance(value, int) and value >= 0:
                    stats[key] = value
        except (OSError, json.JSONDecodeError, TypeError):
            pass
        try:
            with open(_logs_file(), encoding="utf-8") as f:
                lines = f.readlines()[-LOG_MAX:]
            restored = []
            for line in lines:
                try:
                    entry = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if isinstance(entry, dict):
                    restored.append(entry)
            logs.clear()
            logs.extend(reversed(restored))
        except OSError:
            pass


def add_log(time: str, model: str, msg: str, error: bool = False):
    with _CONFIG_LOCK:
        entry = {"time": time, "model": model, "msg": msg, "error": error}
        logs.insert(0, entry)
        while len(logs) > LOG_MAX:
            logs.pop()
        _persist_log_entry(entry)


def get_stats() -> dict:
    with _CONFIG_LOCK:
        return stats.copy()


def update_stats(input_tokens: int = 0, output_tokens: int = 0):
    with _CONFIG_LOCK:
        stats["total_requests"] += 1
        stats["total_input_tokens"] += input_tokens
        stats["total_output_tokens"] += output_tokens
        _persist_stats()


def reset_stats():
    """重置统计数据"""
    with _CONFIG_LOCK:
        stats["total_requests"] = 0
        stats["total_input_tokens"] = 0
        stats["total_output_tokens"] = 0
        _persist_stats()


def get_logs() -> list:
    with _CONFIG_LOCK:
        return list(logs)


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


def is_masked_api_key(value: str) -> bool:
    """判断前端提交的值是否只是脱敏展示值。"""
    return bool(value) and "***" in value and not re.match(r'^(?:\$|env:)', value)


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
    with _CONFIG_LOCK:
        if not os.path.exists(CONFIG_FILE):
            return []
        try:
            with open(CONFIG_FILE, encoding="utf-8") as f:
                data = json.load(f)
            model_list = data.get("models", [])
            result = []
            active_source_index = data.get("active_index", -1)
            active_result_index = -1
            for source_index, m in enumerate(model_list):
                if not isinstance(m, dict):
                    continue
                config = _model_from_dict(m)
                result.append(config)
                if source_index == active_source_index:
                    active_result_index = len(result) - 1
            if result and active_result_index == -1:
                active_result_index = 0
            stats["active_index"] = active_result_index
            return result
        except (json.JSONDecodeError, KeyError, TypeError, OSError):
            # 备份损坏的配置文件而不是静默丢弃——否则后续写操作会覆盖坏文件，
            # 用户将永久丢失原始配置（哪怕它只是部分损坏、可手工修复）。
            _backup_corrupt_config()
            return []


def _backup_corrupt_config() -> None:
    """将损坏的配置文件重命名为 .corrupt.<时间戳>.bak 备份"""
    if not os.path.exists(CONFIG_FILE):
        return
    backup_path = CONFIG_FILE + f".corrupt.{datetime.now().strftime('%Y%m%d%H%M%S')}.bak"
    try:
        os.rename(CONFIG_FILE, backup_path)
        add_log(
            datetime.now().strftime("%H:%M:%S"), "系统",
            f"配置文件损坏，已备份至 {backup_path}", error=True,
        )
    except OSError:
        pass


def save_models(models: list[ModelConfig]) -> None:
    with _CONFIG_LOCK:
        data = {
            "models": [asdict(m) for m in models],
            "active_index": stats.get("active_index", -1),
        }
        _atomic_write_json(CONFIG_FILE, data)


def save_active_index(idx: int):
    with _CONFIG_LOCK:
        if not os.path.exists(CONFIG_FILE):
            stats["active_index"] = idx
            return
        try:
            with open(CONFIG_FILE, encoding="utf-8") as f:
                data = json.load(f)
            data["active_index"] = idx
            _atomic_write_json(CONFIG_FILE, data)
            stats["active_index"] = idx
        except (json.JSONDecodeError, OSError, TypeError):
            stats["active_index"] = idx


def _atomic_write_json(path: str, data: dict) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp_path = os.path.join(os.path.dirname(path), f".{os.path.basename(path)}.{uuid.uuid4().hex}.tmp")
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")
        f.flush()
        os.fsync(f.fileno())
    os.chmod(tmp_path, 0o600)
    os.replace(tmp_path, path)
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass


def _model_from_dict(data: dict) -> ModelConfig:
    provider = _normalize_provider(data.get("provider") or infer_provider(data.get("model", ""), data.get("api_url", "")))
    return ModelConfig(
        remark=data.get("remark", data.get("name", "未知")),
        model=data.get("model", ""),
        api_url=data.get("api_url", ""),
        api_key=data.get("api_key", ""),
        provider=provider,
        system_prompt=data.get("system_prompt", ""),
        show_reasoning=data.get("show_reasoning", False),
    )


def infer_provider(model: str = "", api_url: str = "", provider: str | None = None) -> str:
    provider = (provider or "").strip().lower()
    if provider in SUPPORTED_PROVIDERS:
        return provider
    text = f"{model} {api_url}".lower()
    for name, hints in PROVIDER_HINTS.items():
        if any(hint in text for hint in hints):
            return name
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
    if api_url.endswith("/chat/completions"):
        return api_url
    if re.search(r"/v\d+$", api_url):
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
    with _CONFIG_LOCK:
        models = load_models()
        provider = _normalize_provider(provider)
        model = _validate_model_name(model, provider)
        api_url = _normalize_api_url(api_url, provider)
        new_model = ModelConfig(remark=remark, model=model, api_url=api_url, api_key=api_key, provider=provider, system_prompt=system_prompt, show_reasoning=show_reasoning)
        models.append(new_model)
        if len(models) == 1:
            stats["active_index"] = 0
        save_models(models)
        return new_model


def update_model(index: int, remark: str, model: str, api_url: str, api_key: str | None = None, provider: str = "deepseek", system_prompt: str = "", show_reasoning: bool = False) -> ModelConfig | None:
    with _CONFIG_LOCK:
        models = load_models()
        if 0 <= index < len(models):
            current = models[index]
            provider = _normalize_provider(provider)
            model = _validate_model_name(model, provider)
            api_url = _normalize_api_url(api_url, provider) if api_url else current.api_url
            next_key = current.api_key if api_key is None or api_key == "" or is_masked_api_key(api_key) else api_key
            models[index] = ModelConfig(remark=remark, model=model, api_url=api_url, api_key=next_key, provider=provider, system_prompt=system_prompt, show_reasoning=show_reasoning)
            save_models(models)
            return models[index]
        return None


def delete_model(index: int) -> bool:
    with _CONFIG_LOCK:
        models = load_models()
        if 0 <= index < len(models):
            models.pop(index)
            if stats.get("active_index", -1) >= len(models):
                stats["active_index"] = len(models) - 1
            save_models(models)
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
        api_key = api_keys.get(i, api_keys.get(str(i), ""))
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
