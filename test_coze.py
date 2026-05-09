import os
import urllib.request
from unittest.mock import patch

from server import (
    build_coze_chat_endpoint,
    call_coze_chat,
    parse_coze_sse_answer,
)


class FakeResponse:
    def __init__(self, body):
        self.body = body.encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        return False

    def read(self):
        return self.body


def assert_true(condition, message):
    if not condition:
        raise AssertionError(message)


def main():
    endpoint = build_coze_chat_endpoint("https://api.coze.cn", "")
    assert_true(endpoint == "https://api.coze.cn/v3/chat", "coze endpoint build failed")

    sse_body = "\n".join(
        [
            "event:conversation.chat.created",
            'data: {"id":"chat_001"}',
            "",
            "event:conversation.message.completed",
            'data: {"type":"answer","content_type":"text","content":"这是一段 Coze 回答。"}',
            "",
            "event:conversation.chat.completed",
            'data: {"status":"completed"}',
        ]
    )
    answer = parse_coze_sse_answer(sse_body)
    assert_true(answer == "这是一段 Coze 回答。", "coze sse answer parse failed")

    captured = {}

    def fake_urlopen(request, timeout=0):
        captured["request"] = request
        captured["timeout"] = timeout
        return FakeResponse(sse_body)

    with patch.object(urllib.request, "urlopen", fake_urlopen), patch.dict(
        os.environ,
        {
            "LLM_PROVIDER": "coze",
            "COZE_API_BASE": "https://api.coze.cn",
            "COZE_PAT": "test_pat",
            "COZE_BOT_ID": "bot_001",
        },
        clear=False,
    ):
        answer = call_coze_chat("请介绍业务")

    assert_true(answer == "这是一段 Coze 回答。", "coze chat call failed")
    request = captured["request"]
    assert_true(request.full_url == "https://api.coze.cn/v3/chat", "wrong coze request url")
    assert_true(request.get_header("Authorization") == "Bearer test_pat", "missing coze bearer token")
    assert_true(captured["timeout"] == 60, "wrong coze timeout")

    print("coze test passed")


if __name__ == "__main__":
    main()
