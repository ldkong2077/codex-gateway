"""Responses API ↔ Chat Completions API 格式转换"""
import json

from .adapters import get_adapter
from .config import infer_provider


def request_to_chat(body: dict) -> dict:
    """将 Responses API 请求体转为 Chat Completions 请求体"""
    messages = []
    system_content = ""

    instructions = body.get("instructions")
    if instructions:
        system_content = instructions

    input_items = body.get("input", [])
    if isinstance(input_items, str):
        input_items = [{"role": "user", "content": input_items}]

    for item in input_items:
        item_type = item.get("type")
        if item_type == "function_call":
            messages.append(_function_call_to_chat_message(item))
            continue
        if item_type == "function_call_output":
            messages.append({
                "role": "tool",
                "tool_call_id": item.get("call_id", ""),
                "content": _stringify_content(item.get("output", "")),
            })
            continue

        role = item.get("role", "user")
        content = item.get("content", "")
        content = _content_to_text(content)
        if role == "developer":
            system_content = content
            continue
        messages.append({"role": role, "content": content})

    chat_body = {
        "model": body.get("model", ""),
        "messages": messages,
    }

    for resp_key, chat_key in [
        ("stream", "stream"),
        ("temperature", "temperature"),
        ("top_p", "top_p"),
        ("frequency_penalty", "frequency_penalty"),
        ("presence_penalty", "presence_penalty"),
        ("stop", "stop"),
        ("response_format", "response_format"),
        ("tool_choice", "tool_choice"),
        ("parallel_tool_calls", "parallel_tool_calls"),
        ("stream_options", "stream_options"),
    ]:
        if resp_key in body:
            chat_body[chat_key] = body[resp_key]

    # 去掉 Codex 的 model_reasoning_effort 等额外参数
    extra = dict(body.get("extra_body", {}))
    requested_reasoning_effort = (
        body.get("reasoning_effort")
        or body.get("model_reasoning_effort")
        or extra.pop("reasoning_effort", None)
        or extra.pop("model_reasoning_effort", None)
    )

    model_name = body.get("model", "")
    api_url = body.get("_api_url", "") or ""
    provider = infer_provider(model_name, api_url, body.get("_provider"))

    if provider == "minimax" and system_content and messages:
        messages[0]["content"] = f"{system_content}\n\n{messages[0]['content']}"
    elif provider == "minimax" and system_content:
        messages.append({"role": "user", "content": system_content})
    elif system_content:
        messages.insert(0, {"role": "system", "content": system_content})

    # 使用适配器处理厂商特定选项
    adapter = get_adapter(provider)
    adapter.apply_options(chat_body, extra, requested_reasoning_effort)

    if extra:
        chat_body["extra_body"] = extra

    if "max_output_tokens" in body:
        chat_body["max_tokens"] = body["max_output_tokens"]
    elif "max_completion_tokens" in body:
        chat_body["max_tokens"] = body["max_completion_tokens"]

    tools = body.get("tools")
    if tools:
        chat_tools = _convert_tools_to_chat(tools)
        if chat_tools:
            chat_body["tools"] = chat_tools

    return chat_body


def _content_to_text(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        text_parts = []
        for part in content:
            if isinstance(part, dict):
                part_type = part.get("type")
                if part_type in ("input_text", "output_text", "text"):
                    text_parts.append(part.get("text", ""))
                elif "text" in part:
                    text_parts.append(part["text"])
            elif isinstance(part, str):
                text_parts.append(part)
        return "".join(text_parts)
    return _stringify_content(content)


def _stringify_content(value) -> str:
    if isinstance(value, str):
        return value
    if value is None:
        return ""
    return json.dumps(value, ensure_ascii=False)


def _function_call_to_chat_message(item: dict) -> dict:
    call_id = item.get("call_id") or item.get("id") or ""
    return {
        "role": "assistant",
        "content": None,
        "tool_calls": [{
            "id": call_id,
            "type": "function",
            "function": {
                "name": item.get("name", ""),
                "arguments": _stringify_content(item.get("arguments", "")),
            },
        }],
    }


def _convert_tools_to_chat(tools: list) -> list:
    """转换 tools，跳过 web_search 等 Chat Completions 不支持的类型"""
    result = []
    for tool in tools:
        tool_type = tool.get("type", "function")
        # web_search、code_interpreter 等内置工具 Chat API 不支持，跳过
        if tool_type not in ("function", None):
            continue
        if "function" in tool:
            chat_tool = {"type": "function", "function": tool["function"]}
        elif "name" in tool:
            chat_tool = {"type": "function"}
            chat_tool["function"] = {
                "name": tool["name"],
                "description": tool.get("description", ""),
                "parameters": tool.get("parameters", {}),
            }
        else:
            continue
        result.append(chat_tool)
    return result


def response_from_chat(chat_response: dict, show_reasoning: bool = False) -> dict:
    """将 Chat Completions 响应转为 Responses API 响应"""
    choice = chat_response.get("choices", [{}])[0]
    message = choice.get("message", {})
    content = message.get("content", "")
    reasoning = message.get("reasoning_content", "")
    reasoning_details = message.get("reasoning_details")

    if not reasoning and reasoning_details:
        if isinstance(reasoning_details, list):
            reasoning = "".join(d.get("text", "") for d in reasoning_details if isinstance(d, dict))
        elif isinstance(reasoning_details, dict):
            reasoning = reasoning_details.get("text", "")
        elif isinstance(reasoning_details, str):
            reasoning = reasoning_details

    output = []
    # 正式回复（思考内容可选）
    text = content
    if show_reasoning and reasoning:
        text = "> 💭 " + reasoning + "\n\n" + content
    if text:
        output.append({
            "type": "message",
            "id": "msg_" + chat_response.get("id", ""),
            "role": "assistant",
            "content": [{"type": "output_text", "text": text}],
        })
    for tool_call in message.get("tool_calls", []) or []:
        output.append(_tool_call_to_response_item(tool_call))

    status_map = {
        "stop": "completed",
        "length": "completed",
        "content_filter": "incomplete",
        "tool_calls": "incomplete",
    }
    finish_reason = choice.get("finish_reason", "stop")

    resp = {
        "id": chat_response.get("id", ""),
        "object": "response",
        "created_at": chat_response.get("created", 0),
        "model": chat_response.get("model", ""),
        "status": status_map.get(finish_reason, "completed"),
        "output": output,
    }

    usage = chat_response.get("usage")
    if usage:
        resp["usage"] = {
            "input_tokens": usage.get("prompt_tokens", 0),
            "output_tokens": usage.get("completion_tokens", 0),
            "total_tokens": usage.get("total_tokens", 0),
        }

    return resp


async def stream_convert(
    response_stream,
    resp_id: str,
    msg_id: str,
    model: str,
    show_reasoning: bool = False,
    provider: str | None = None,
    usage_out: dict | None = None,
):
    """将 Chat Completions SSE 流转为 Responses API SSE 流

    provider: 厂商名，chunk delta 会经过对应适配器的 process_chunk 归一化。
    usage_out: 可传入 dict 用于回收流尾的真实 token 用量
               （OpenAI 兼容格式的 usage chunk），无则保持为空。
    """
    adapter = get_adapter(provider) if provider else None
    collected_text = ""
    collected_reasoning = ""
    collected_tool_calls = []
    has_started = False
    final_usage: dict | None = None

    async for line in response_stream.aiter_lines():
        if not line or not line.startswith("data: "):
            continue

        data_str = line[6:]
        if data_str == "[DONE]":
            break

        try:
            chat_chunk = json.loads(data_str)
        except json.JSONDecodeError:
            continue

        model = chat_chunk.get("model", model)
        # 收集真实用量：usage 通常出现在最后一个 chunk（可能无 choices）
        chunk_usage = chat_chunk.get("usage")
        if isinstance(chunk_usage, dict) and chunk_usage:
            final_usage = chunk_usage
        choices = chat_chunk.get("choices")
        if not choices:
            continue
        delta = choices[0].get("delta", {})
        if adapter is not None:
            delta = adapter.process_chunk(delta, show_reasoning) or delta
        content = delta.get("content", "")
        reasoning = delta.get("reasoning_content", "")
        reasoning_details = delta.get("reasoning_details")
        tool_calls = delta.get("tool_calls") or []

        if tool_calls:
            _merge_stream_tool_calls(collected_tool_calls, tool_calls)
            if not has_started:
                has_started = True
                yield _sse("response.created", {"type": "response.created", "response": {
                    "id": resp_id, "object": "response", "model": model,
                    "status": "in_progress", "output": [],
                }})

        if not reasoning and reasoning_details:
            if isinstance(reasoning_details, list):
                for detail in reasoning_details:
                    if isinstance(detail, dict) and "text" in detail:
                        reasoning = detail["text"]
                        break
            elif isinstance(reasoning_details, dict):
                reasoning = reasoning_details.get("text", "")
            elif isinstance(reasoning_details, str):
                reasoning = reasoning_details

        if reasoning:
            collected_reasoning += reasoning
            if show_reasoning:
                if not has_started:
                    has_started = True
                    yield _sse("response.created", {"type": "response.created", "response": {
                        "id": resp_id, "object": "response", "model": model,
                        "status": "in_progress", "output": [],
                    }})
                    yield _sse("response.output_text.delta", {
                        "type": "response.output_text.delta",
                        "item_id": msg_id, "output_index": 0, "content_index": 0,
                        "delta": "> 💭 ",
                    })
                yield _sse("response.output_text.delta", {
                    "type": "response.output_text.delta",
                    "item_id": msg_id, "output_index": 0, "content_index": 0,
                    "delta": reasoning,
                })

        if content:
            if not has_started:
                has_started = True
                yield _sse("response.created", {"type": "response.created", "response": {
                    "id": resp_id, "object": "response", "model": model,
                    "status": "in_progress", "output": [],
                }})
            if show_reasoning and collected_reasoning and collected_text == "":
                yield _sse("response.output_text.delta", {
                    "type": "response.output_text.delta",
                    "item_id": msg_id, "output_index": 0, "content_index": 0,
                    "delta": "\n\n",
                })
            collected_text += content
            yield _sse("response.output_text.delta", {
                "type": "response.output_text.delta",
                "item_id": msg_id, "output_index": 0, "content_index": 0,
                "delta": content,
            })

    # 构建输出
    if show_reasoning and collected_reasoning:
        full_text = "> 💭 " + collected_reasoning + "\n\n" + collected_text
    else:
        full_text = collected_text

    output_items = []
    output_item = None
    if full_text:
        output_item = {
            "id": msg_id, "type": "message", "role": "assistant", "status": "completed",
            "content": [{"type": "output_text", "text": full_text}],
        }
        output_items.append(output_item)

    for tool_call in collected_tool_calls:
        output_items.append(_tool_call_to_response_item(tool_call))

    # 结束事件序列
    if output_item:
        yield _sse("response.output_text.done", {
            "type": "response.output_text.done",
            "item_id": msg_id, "output_index": 0, "content_index": 0,
        })
        yield _sse("response.content_part.done", {
            "type": "response.content_part.done",
            "item_id": msg_id, "output_index": 0, "content_index": 0,
            "part": {"type": "output_text", "text": full_text},
        })
    for item in output_items:
        yield _sse("response.output_item.done", {
            "type": "response.output_item.done",
            "item": item,
        })
    completed_response = {
        "id": resp_id, "object": "response", "model": model,
        "status": "completed", "output": output_items,
    }
    if final_usage:
        completed_response["usage"] = {
            "input_tokens": final_usage.get("prompt_tokens", 0),
            "output_tokens": final_usage.get("completion_tokens", 0),
            "total_tokens": final_usage.get("total_tokens", 0),
        }
        if usage_out is not None:
            usage_out["prompt_tokens"] = final_usage.get("prompt_tokens", 0)
            usage_out["completion_tokens"] = final_usage.get("completion_tokens", 0)
    yield _sse("response.completed", {
        "type": "response.completed",
        "response": completed_response,
    })
    yield "data: [DONE]\n\n"


def _merge_stream_tool_calls(collected: list, deltas: list) -> None:
    for delta in deltas:
        index = delta.get("index", len(collected))
        while len(collected) <= index:
            collected.append({"id": "", "type": "function", "function": {"name": "", "arguments": ""}})

        target = collected[index]
        if delta.get("id"):
            target["id"] = delta["id"]
        if delta.get("type"):
            target["type"] = delta["type"]

        function = delta.get("function") or {}
        target_function = target.setdefault("function", {"name": "", "arguments": ""})
        if function.get("name"):
            target_function["name"] += function["name"]
        if function.get("arguments"):
            target_function["arguments"] += function["arguments"]


def _tool_call_to_response_item(tool_call: dict) -> dict:
    function = tool_call.get("function", {})
    call_id = tool_call.get("id", "")
    return {
        "type": "function_call",
        "id": call_id,
        "call_id": call_id,
        "name": function.get("name", ""),
        "arguments": function.get("arguments", ""),
    }


def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"
