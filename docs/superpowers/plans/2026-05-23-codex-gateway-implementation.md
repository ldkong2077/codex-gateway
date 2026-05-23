# codex-gateway Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a lightweight Codex model gateway that converts Responses API to Chat Completions, with Web UI for model management and Hybrid template configuration.

**Architecture:** FastAPI-based proxy that receives Codex's Responses API calls, converts to Chat Completions format via adapters, forwards to any LLM provider (DeepSeek/GLM/MiniMax/Ollama/etc), and returns the response in Responses API format.

**Tech Stack:** Python 3.10+, FastAPI, uvicorn, httpx, 原生 HTML/JS Web UI

---

## File Structure

```
codex-gateway/                    (当前目录 zhongzhuan，重命名后)
├── main.py                       # FastAPI 入口，端口 8899
├── config.py                     # 配置管理
├── converter.py                  # API 格式转换核心
├── adapters/                     # 厂商适配器
│   ├── __init__.py              # 适配器注册表
│   ├── base.py                  # BaseAdapter 抽象类
│   ├── deepseek.py              # DeepSeek 适配器
│   ├── glm.py                   # GLM 适配器
│   ├── minimax.py               # MiniMax 适配器
│   └── generic.py               # 通用 OpenAI 兼容适配器
├── web/
│   └── static/
│       └── index.html           # Web UI (Hybrid 模板配置)
├── tests/
│   ├── __init__.py
│   ├── test_converter.py
│   ├── test_adapters.py
│   └── test_api.py
├── docs/
│   ├── README.md                # 英文文档
│   ├── README_zh.md             # 中文文档
│   └── SPEC.md                  # 设计规范
├── pyproject.toml
└── requirements.txt
```

---

## Task 1: 创建项目基础结构

**Files:**
- Create: `tests/__init__.py`
- Create: `tests/test_converter.py`
- Create: `tests/test_adapters.py`
- Create: `tests/test_api.py`
- Modify: `requirements.txt` (添加 pyproject.toml 相关依赖)

- [ ] **Step 1: 创建 tests/__init__.py**

```python
"""codex-gateway tests"""
```

- [ ] **Step 2: 创建 tests/test_converter.py (占位，待实现)**

```python
"""Converter tests - 格式转换逻辑测试"""
import pytest

def test_placeholder():
    """占位测试，确保测试框架正常工作"""
    assert True
```

- [ ] **Step 3: 创建 tests/test_adapters.py (占位)**

```python
"""Adapter tests - 厂商适配器测试"""
import pytest

def test_placeholder():
    assert True
```

- [ ] **Step 4: 创建 tests/test_api.py (占位)**

```python
"""API tests - API 端点测试"""
import pytest

def test_placeholder():
    assert True
```

- [ ] **Step 5: 验证测试框架运行**

Run: `cd /Users/ldkong/工作目录/12codex模型中转/中转1/zhongzhuan && source .venv/bin/activate && python -m pytest tests/ -v`
Expected: 3 passed

- [ ] **Step 6: Commit**

```bash
git add tests/ && git commit -m "test: scaffold test structure"
```

---

## Task 2: 重构 config.py 为标准模块化配置管理

**Files:**
- Modify: `config.py` (重构以支持新架构)

- [ ] **Step 1: 读取现有 config.py**

确保理解现有 ModelConfig 和配置管理逻辑

- [ ] **Step 2: 更新 config.py 添加 PROVIDER_PRESETS_WITH_LOCAL**

在 config.py 中添加本地模型预设配置

- [ ] **Step 3: 运行测试确保现有功能正常**

Run: `source .venv/bin/activate && python _test_adapters.py`
Expected: All tests passed

- [ ] **Step 4: Commit**

```bash
git add config.py && git commit -m "refactor: prepare config.py for modular adapters"
```

---

## Task 3: 创建 adapters 模块

**Files:**
- Create: `adapters/__init__.py`
- Create: `adapters/base.py`
- Create: `adapters/deepseek.py`
- Create: `adapters/glm.py`
- Create: `adapters/minimax.py`
- Create: `adapters/generic.py`

- [ ] **Step 1: 创建 adapters/base.py**

```python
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
    adapter_class = _ADAPTERS.get(name.lower(), _ADAPTERS.get("generic", GenericAdapter))
    return adapter_class()


from adapters.generic import GenericAdapter
```

- [ ] **Step 2: 创建 adapters/deepseek.py**

```python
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
```

- [ ] **Step 3: 创建 adapters/glm.py**

```python
"""GLM (智谱) 厂商适配器"""
from .base import BaseAdapter, register_adapter


class GLMAdapter(BaseAdapter):
    """GLM 适配器 - 通用 passthrough，无需特殊处理"""
    name = "glm"
    supported_models = ()


register_adapter("glm", GLMAdapter)
```

- [ ] **Step 4: 创建 adapters/minimax.py**

```python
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
```

- [ ] **Step 5: 创建 adapters/generic.py**

```python
"""通用 OpenAI 兼容适配器 - 用于 Ollama, LM Studio, Jan 等本地模型"""
from .base import BaseAdapter, register_adapter


class GenericAdapter(BaseAdapter):
    """通用适配器，支持任何 OpenAI 兼容接口"""
    name = "generic"
    supported_models = ()


register_adapter("generic", GenericAdapter)
```

- [ ] **Step 6: 创建 adapters/__init__.py**

```python
"""厂商适配器模块"""
from .base import BaseAdapter, get_adapter, register_adapter
from .deepseek import DeepSeekAdapter
from .glm import GLMAdapter
from .minimax import MiniMaxAdapter
from .generic import GenericAdapter

__all__ = [
    "BaseAdapter",
    "get_adapter",
    "register_adapter",
    "DeepSeekAdapter",
    "GLMAdapter",
    "MiniMaxAdapter",
    "GenericAdapter",
]
```

- [ ] **Step 7: 测试适配器导入**

Run: `cd /Users/ldkong/工作目录/12codex模型中转/中转1/zhongzhuan && source .venv/bin/activate && python -c "from adapters import get_adapter; a = get_adapter('deepseek'); print(f'DeepSeek adapter: {a.name}')"`
Expected: DeepSeek adapter: deepseek

- [ ] **Step 8: Commit**

```bash
git add adapters/ && git commit -m "feat: add adapters module with DeepSeek, GLM, MiniMax, Generic adapters"
```

---

## Task 4: 重构 converter.py 使用适配器

**Files:**
- Modify: `converter.py` (使用新的适配器架构)

- [ ] **Step 1: 读取现有 converter.py**

确保理解现有转换逻辑

- [ ] **Step 2: 更新 converter.py 使用适配器**

替换硬编码的厂商判断逻辑，改为使用 adapters 模块

- [ ] **Step 3: 运行现有测试确保兼容性**

Run: `source .venv/bin/activate && python _test_adapters.py`
Expected: All tests passed

- [ ] **Step 4: Commit**

```bash
git add converter.py && git commit -m "refactor: converter.py uses adapters module"
```

---

## Task 5: 创建完整测试套件

**Files:**
- Modify: `tests/test_converter.py`
- Modify: `tests/test_adapters.py`

- [ ] **Step 1: 编写 converter 转换逻辑测试**

参考 _test_adapters.py 中的测试，转换为 pytest 格式

- [ ] **Step 2: 编写 adapter 测试**

测试每个适配器的 apply_options 方法

- [ ] **Step 3: 运行完整测试**

Run: `source .venv/bin/activate && python -m pytest tests/ -v --tb=short`

- [ ] **Step 4: Commit**

```bash
git add tests/ && git commit -m "test: add comprehensive converter and adapter tests"
```

---

## Task 6: 重构 main.py 为模块化架构

**Files:**
- Modify: `main.py` (使用新架构)

- [ ] **Step 1: 更新 main.py 使用新的模块**

确保使用重构后的 config.py 和 adapters

- [ ] **Step 2: 测试 Web UI 和 API 端点**

Run: `source .venv/bin/activate && python main.py` (后台运行测试)

- [ ] **Step 3: Commit**

```bash
git add main.py && git commit -m "refactor: main.py uses new adapter architecture"
```

---

## Task 7: 重构 Web UI 实现 Hybrid 模板配置

**Files:**
- Modify: `web/static/index.html`

- [ ] **Step 1: 阅读现有 index.html**

了解现有 Web UI 结构

- [ ] **Step 2: 实现 Hybrid 模板配置 UI**

```
Step 1: 选择厂商类型（云服务/本地模型/Custom）
Step 2: 根据类型显示对应表单
Step 3: 确认保存
```

- [ ] **Step 3: 添加本地模型预设模板**

Ollama, LM Studio, Jan 的预设配置

- [ ] **Step 4: 测试 Web UI**

手动测试添加/编辑/删除模型流程

- [ ] **Step 5: Commit**

```bash
git add web/static/index.html && git commit -m "feat: implement Hybrid template configuration UI"
```

---

## Task 8: 添加 API 测试

**Files:**
- Modify: `tests/test_api.py`

- [ ] **Step 1: 编写 API 端点测试**

测试 /api/models, /api/switch, /v1/responses 等端点

- [ ] **Step 2: 运行 API 测试**

- [ ] **Step 3: Commit**

```bash
git add tests/test_api.py && git commit -m "test: add API endpoint tests"
```

---

## Task 9: 创建 pyproject.toml

**Files:**
- Create: `pyproject.toml`

- [ ] **Step 1: 创建 pyproject.toml**

```toml
[project]
name = "codex-gateway"
version = "1.0.0"
description = "A lightweight Codex model gateway that converts Responses API to Chat Completions"
requires-python = ">=3.10"
dependencies = [
    "fastapi>=0.100.0",
    "uvicorn[standard]>=0.23.0",
    "httpx>=0.24.0",
]

[project.optional-dependencies]
dev = [
    "pytest>=7.0.0",
    "pytest-asyncio>=0.21.0",
]

[build-system]
requires = ["setuptools>=61.0"]
build-backend = "setuptools.build_meta"
```

- [ ] **Step 2: Commit**

```bash
git add pyproject.toml && git commit -m "chore: add pyproject.toml"
```

---

## Task 10: 创建中英双语文档

**Files:**
- Create: `docs/README.md` (英文)
- Create: `docs/README_zh.md` (中文)

- [ ] **Step 1: 编写英文 README.md**

包含安装、使用、配置说明

- [ ] **Step 2: 编写中文 README_zh.md**

- [ ] **Step 3: Commit**

```bash
git add docs/README.md docs/README_zh.md && git commit -m "docs: add bilingual README (EN/ZH)"
```

---

## Task 11: 项目整理

**Files:**
- Create: `LICENSE` (MIT)
- Modify: `.gitignore`
- 删除: `启动说明.md`, `启动中转站.bat`, `README.txt`, `_test_adapters.py`

- [ ] **Step 1: 创建 LICENSE**

```license
MIT License
Copyright (c) 2024 codex-gateway
```

- [ ] **Step 2: 更新 .gitignore**

添加 Python, macOS, IDE 相关忽略项

- [ ] **Step 3: 清理无用文件**

- [ ] **Step 4: Commit**

```bash
git add LICENSE && git rm 启动说明.md 启动中转站.bat README.txt _test_adapters.py && git commit -m "chore: project cleanup and add LICENSE"
```

---

## Spec Coverage Checklist

- [x] API 格式转换（converter.py + adapters）
- [x] 厂商适配器（adapters/）
- [x] Hybrid 模板配置（web UI 重构）
- [x] 模型管理（config.py + main.py）
- [x] Web UI（index.html 重构）
- [x] Codex 配置说明（README）
- [x] 完整测试（tests/）
- [x] 中英双语文档（docs/README.md, docs/README_zh.md）

**Plan complete and saved to `docs/superpowers/plans/2026-05-23-codex-gateway-implementation.md`**

---

## Execution Options

**1. Subagent-Driven (recommended)** - I dispatch a fresh subagent per task, review between tasks, fast iteration

**2. Inline Execution** - Execute tasks in this session using executing-plans, batch execution with checkpoints

Which approach?