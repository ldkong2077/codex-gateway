"""Converter tests - 格式转换逻辑测试"""
import json

import pytest

from codex_gateway.converter import request_to_chat, response_from_chat, stream_convert


class FakeStream:
    """用于测试流式转换的假流"""
    def __init__(self, lines):
        self.lines = lines

    async def aiter_lines(self):
        for line in self.lines:
            yield line


# ============================================================================
# request_to_chat tests
# ============================================================================

def test_request_to_chat_basic():
    """基本格式转换"""
    body = {
        'model': 'deepseek-v4-flash',
        'input': [{'role': 'user', 'content': 'hi'}]
    }
    chat = request_to_chat(body)
    assert 'messages' in chat
    assert chat['messages'][0]['role'] == 'user'
    assert chat['messages'][0]['content'] == 'hi'
    assert chat['model'] == 'deepseek-v4-flash'


def test_request_to_chat_with_instructions():
    """system prompt 处理"""
    body = {
        'model': 'deepseek-v4-flash',
        'instructions': 'You are a helpful assistant.',
        'input': [{'role': 'user', 'content': 'hello'}]
    }
    chat = request_to_chat(body)
    assert chat['messages'][0]['role'] == 'system'
    assert chat['messages'][0]['content'] == 'You are a helpful assistant.'
    assert chat['messages'][1]['role'] == 'user'
    assert chat['messages'][1]['content'] == 'hello'


def test_request_to_chat_with_tools():
    """function calls 转换"""
    body = {
        'model': 'deepseek-v4-flash',
        'input': [
            {'role': 'user', 'content': 'weather?'},
            {'type': 'function_call', 'call_id': 'call_1', 'name': 'get_weather', 'arguments': '{"city":"Shanghai"}'},
            {'type': 'function_call_output', 'call_id': 'call_1', 'output': '{"temp":28}'},
        ],
        'tools': [
            {'type': 'function', 'function': {'name': 'get_weather', 'description': 'Get weather', 'parameters': {'type': 'object', 'properties': {'city': {'type': 'string'}}}}}
        ]
    }
    chat = request_to_chat(body)
    # Check function call message
    assert chat['messages'][1]['role'] == 'assistant'
    assert chat['messages'][1]['tool_calls'][0]['function']['name'] == 'get_weather'
    assert chat['messages'][1]['tool_calls'][0]['function']['arguments'] == '{"city":"Shanghai"}'
    # Check tool result message
    assert chat['messages'][2]['role'] == 'tool'
    assert chat['messages'][2]['tool_call_id'] == 'call_1'
    # Check tools conversion
    assert 'tools' in chat
    assert chat['tools'][0]['type'] == 'function'
    assert chat['tools'][0]['function']['name'] == 'get_weather'


def test_request_to_chat_developer_role():
    """developer role 处理"""
    body = {
        'model': 'deepseek-v4-flash',
        'input': [
            {'role': 'developer', 'content': 'developer prompt'},
            {'role': 'user', 'content': 'hello'}
        ]
    }
    chat = request_to_chat(body)
    assert chat['messages'][0]['role'] == 'system'
    assert chat['messages'][0]['content'] == 'developer prompt'
    assert chat['messages'][1]['role'] == 'user'


def test_request_to_chat_deepseek_no_reasoning_split():
    """DeepSeek should NOT get non-DeepSeek reasoning_split"""
    body = {'model': 'deepseek-v4-flash', 'input': [{'role': 'user', 'content': 'hi'}]}
    chat = request_to_chat(body)
    assert 'extra_body' not in chat or not chat['extra_body'].get('reasoning_split')


def test_request_to_chat_deepseek_thinking_mode():
    """DeepSeek thinking mode maps Codex reasoning effort"""
    body = {
        'model': 'deepseek-v4-pro',
        'model_reasoning_effort': 'xhigh',
        'input': [{'role': 'user', 'content': 'hi'}],
    }
    chat = request_to_chat(body)
    assert chat.get('thinking') == {'type': 'enabled'}
    assert chat.get('reasoning_effort') == 'max'


def test_request_to_chat_deepseek_extra_body_fields():
    """DeepSeek extra_body user_id is promoted"""
    body = {
        'model': 'deepseek-v4-flash',
        'extra_body': {'user_id': 'user-123', 'custom_param': 'kept'},
        'input': [{'role': 'user', 'content': 'hi'}],
    }
    chat = request_to_chat(body)
    assert chat.get('user_id') == 'user-123'
    assert chat.get('custom_param') == 'kept'
    assert 'extra_body' not in chat


def test_request_to_chat_minimax_prepends_system():
    """MiniMax adapter prepends system prompt to first message"""
    body = {
        '_provider': 'minimax',
        'model': 'MiniMax-M2.7',
        'instructions': 'system rules',
        'input': [{'role': 'user', 'content': 'hi'}],
    }
    chat = request_to_chat(body)
    assert chat['messages'][0]['role'] == 'user'
    assert chat['messages'][0]['content'].startswith('system rules')


# ============================================================================
# response_from_chat tests
# ============================================================================

def test_response_from_chat_basic():
    """基本响应转换"""
    chat_resp = {
        'choices': [{
            'message': {'content': 'Hello. How can I help you?'},
            'finish_reason': 'stop'
        }],
        'id': 'test-id',
        'model': 'deepseek-v4-pro',
    }
    resp = response_from_chat(chat_resp)
    assert resp['id'] == 'test-id'
    assert resp['object'] == 'response'
    assert resp['status'] == 'completed'
    assert resp['output'][0]['type'] == 'message'
    assert 'Hello' in resp['output'][0]['content'][0]['text']


def test_response_from_chat_with_reasoning():
    """思考过程处理"""
    chat_resp = {
        'choices': [{
            'message': {
                'content': 'Hello',
                'reasoning_content': 'deepseek thinking'
            },
            'finish_reason': 'stop'
        }],
        'id': 'test-id',
        'model': 'deepseek-v4-pro',
    }
    resp = response_from_chat(chat_resp, show_reasoning=True)
    assert 'deepseek thinking' in resp['output'][0]['content'][0]['text']
    assert '> 💭' in resp['output'][0]['content'][0]['text']


def test_response_from_chat_reasoning_details():
    """reasoning_details parsing fallback"""
    chat_resp = {
        'choices': [{
            'message': {
                'content': 'Hello. How can I help you?',
                'reasoning_details': [{'text': 'Thinking step 1'}, {'text': 'Thinking step 2'}]
            },
            'finish_reason': 'stop'
        }],
        'id': 'test-id',
        'model': 'deepseek-v4-pro',
    }
    resp = response_from_chat(chat_resp, show_reasoning=True)
    text = resp['output'][0]['content'][0]['text']
    assert 'Thinking' in text


def test_response_from_chat_with_tool_calls():
    """Chat tool calls convert back to Responses function_call items"""
    chat_resp = {
        'choices': [{
            'message': {
                'content': '',
                'tool_calls': [{
                    'id': 'call_2',
                    'type': 'function',
                    'function': {'name': 'read_file', 'arguments': '{"path":"README.md"}'},
                }],
            },
            'finish_reason': 'tool_calls',
        }],
        'id': 'test-id',
        'model': 'deepseek-v4-flash',
    }
    resp = response_from_chat(chat_resp, show_reasoning=False)
    assert resp['output'][0]['type'] == 'function_call'
    assert resp['output'][0]['name'] == 'read_file'
    assert resp['status'] == 'incomplete'


def test_response_from_chat_usage():
    """usage 信息转换"""
    chat_resp = {
        'choices': [{
            'message': {'content': 'Hi'},
            'finish_reason': 'stop'
        }],
        'id': 'test-id',
        'model': 'deepseek-v4-flash',
        'usage': {
            'prompt_tokens': 10,
            'completion_tokens': 20,
            'total_tokens': 30,
        }
    }
    resp = response_from_chat(chat_resp)
    assert resp['usage']['input_tokens'] == 10
    assert resp['usage']['output_tokens'] == 20
    assert resp['usage']['total_tokens'] == 30


# ============================================================================
# stream_convert tests
# ============================================================================

@pytest.mark.asyncio
async def test_stream_convert_basic():
    """基本流式转换"""
    chunks = [
        {'choices': [{'delta': {'content': 'Hello'}}]},
        {'choices': [{'delta': {'content': ' world'}}]},
    ]
    lines = [f"data: {json.dumps(chunk)}" for chunk in chunks] + ["data: [DONE]"]
    events = [event async for event in stream_convert(FakeStream(lines), 'resp_test', 'msg_test', 'deepseek-v4-flash')]

    # Should have response.created, output_text deltas, and response.completed
    assert any('response.created' in e for e in events)
    assert any('response.output_text.delta' in e for e in events)
    assert any('response.completed' in e for e in events)


@pytest.mark.asyncio
async def test_stream_convert_with_reasoning():
    """流式转换带思考过程"""
    chunks = [
        {'choices': [{'delta': {'reasoning_content': 'thinking...'}}]},
        {'choices': [{'delta': {'content': 'answer'}}]},
    ]
    lines = [f"data: {json.dumps(chunk)}" for chunk in chunks] + ["data: [DONE]"]
    events = [event async for event in stream_convert(FakeStream(lines), 'resp_test', 'msg_test', 'deepseek-v4-flash', show_reasoning=True)]

    completed = [e for e in events if 'response.completed' in e][-1]
    assert 'thinking...' in completed
    assert 'answer' in completed


@pytest.mark.asyncio
async def test_stream_convert_tool_calls():
    """流式 tool call 转换"""
    chunks = [
        {'choices': [{'delta': {'tool_calls': [{'index': 0, 'id': 'call_3', 'type': 'function', 'function': {'name': 'search', 'arguments': '{"q"'}}]}}]},
        {'choices': [{'delta': {'tool_calls': [{'index': 0, 'function': {'arguments': ':"deepseek"}'}}]}}]},
    ]
    lines = [f"data: {json.dumps(chunk)}" for chunk in chunks] + ["data: [DONE]"]
    events = [event async for event in stream_convert(FakeStream(lines), 'resp_test', 'msg_test', 'deepseek-v4-flash')]
    completed = [event for event in events if "response.completed" in event][-1]
    assert '"type": "function_call"' in completed
    assert '"name": "search"' in completed
    assert '"arguments": "{\\"q\\":\\"deepseek\\"}"' in completed

@pytest.mark.asyncio
async def test_stream_convert_real_usage():
    """流式转换：解析流尾真实 usage chunk 并回传"""
    chunks = [
        {'choices': [{'delta': {'content': 'hello'}}]},
        {'choices': [], 'usage': {'prompt_tokens': 120, 'completion_tokens': 45, 'total_tokens': 165}},
    ]
    lines = [f"data: {json.dumps(chunk)}" for chunk in chunks] + ["data: [DONE]"]
    usage_out = {}
    events = [e async for e in stream_convert(
        FakeStream(lines), 'resp_test', 'msg_test', 'deepseek-v4-flash',
        provider='deepseek', usage_out=usage_out)]

    assert usage_out == {'prompt_tokens': 120, 'completion_tokens': 45}
    completed = [e for e in events if 'response.completed' in e][-1]
    assert '"input_tokens": 120' in completed
    assert '"output_tokens": 45' in completed


@pytest.mark.asyncio
async def test_stream_convert_no_usage_keeps_empty():
    """流式转换：后端未提供 usage 时 usage_out 保持为空（触发估算回退）"""
    chunks = [{'choices': [{'delta': {'content': 'hi'}}]}]
    lines = [f"data: {json.dumps(chunk)}" for chunk in chunks] + ["data: [DONE]"]
    usage_out = {}
    [e async for e in stream_convert(
        FakeStream(lines), 'resp_test', 'msg_test', 'deepseek-v4-flash',
        provider='deepseek', usage_out=usage_out)]
    assert usage_out == {}
