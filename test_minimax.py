from server import (
    DEFAULT_STATE,
    build_anthropic_messages_endpoint,
    build_chat_completions_endpoint,
    clean_model_answer,
    retrieve_sources,
)
import json
import os
import sys
import urllib.error
import urllib.request


def main():
    provider = os.environ.get("LLM_PROVIDER", "")
    base_url = os.environ.get("LLM_BASE_URL", "")
    api_style = os.environ.get("LLM_API_STYLE", "openai")
    model = os.environ.get("LLM_MODEL", "")
    key_present = bool(os.environ.get("LLM_API_KEY", "").strip())
    endpoint = (
        build_anthropic_messages_endpoint(base_url, os.environ.get("LLM_API_URL", ""))
        if api_style == "anthropic"
        else build_chat_completions_endpoint(base_url, os.environ.get("LLM_API_URL", ""))
    )

    print(f"provider={provider}")
    print(f"api_style={api_style}")
    print(f"base_url={base_url}")
    print(f"endpoint={endpoint}")
    print(f"model={model}")
    print(f"api_key_present={key_present}")

    db = DEFAULT_STATE.copy()
    db["profile"] = DEFAULT_STATE["profile"].copy()
    db["files"] = []
    db["leads"] = {}
    sources = retrieve_sources(db, "你们适合什么客户？")
    if not key_present:
        raise SystemExit("MiniMax call failed: LLM_API_KEY is empty")

    if "--try-all" in sys.argv:
        try_all_regions(model, os.environ["LLM_API_KEY"].strip(), db, sources)
        return

    if api_style == "anthropic":
        answer = call_anthropic_for_test(
            endpoint,
            model,
            os.environ["LLM_API_KEY"].strip(),
            db,
            "你们适合什么客户？请用一句话回答。",
            sources,
        )
    else:
        answer = call_minimax_for_test(
            endpoint,
            model,
            os.environ["LLM_API_KEY"].strip(),
            db,
            "你们适合什么客户？请用一句话回答。",
            sources,
        )

    if not answer:
      raise SystemExit("MiniMax call failed: no answer returned")

    answer = clean_model_answer(answer)
    print("minimax_call=ok")
    print(f"answer_preview={answer[:160]}")


def try_all_regions(model, api_key, db, sources):
    endpoints = [
        ("china", "https://api.minimaxi.com/v1/chat/completions"),
        ("global", "https://api.minimax.io/v1/chat/completions"),
    ]
    any_ok = False
    for name, endpoint in endpoints:
        print(f"region={name}")
        print(f"endpoint={endpoint}")
        try:
            answer = call_minimax_for_test(
                endpoint,
                model,
                api_key,
                db,
                "你们适合什么客户？请用一句话回答。",
                sources,
            )
        except SystemExit as error:
            print(str(error))
            continue
        any_ok = True
        print("minimax_call=ok")
        print(f"answer_preview={answer[:160]}")
    if not any_ok:
        raise SystemExit("MiniMax call failed in both China and global regions")


def call_anthropic_for_test(endpoint, model, api_key, db, question, sources):
    source_text = "\n\n".join(
        f"[{index + 1}] {source['title']}\n{source['snippet']}"
        for index, source in enumerate(sources)
    )
    payload = {
        "model": model,
        "system": "你是销售的 AI 分身，只能基于资料回答，回答要简短。",
        "messages": [
            {
                "role": "user",
                "content": (
                    f"客户问题：{question}\n\n"
                    f"业务资料：{db['profile']['knowledge']}\n\n"
                    f"检索片段：{source_text}"
                ),
            }
        ],
        "temperature": 0.35,
        "max_tokens": 300,
    }
    request = urllib.request.Request(
        endpoint,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            result = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        body = error.read().decode("utf-8", errors="replace")[:600]
        raise SystemExit(f"MiniMax Anthropic HTTP {error.code}: {body}")
    except urllib.error.URLError as error:
        raise SystemExit(f"MiniMax Anthropic network error: {error.reason}")
    except TimeoutError:
        raise SystemExit("MiniMax Anthropic network timeout")

    content = result.get("content") if isinstance(result, dict) else None
    if not isinstance(content, list):
        raise SystemExit(f"MiniMax Anthropic response has no content: {json.dumps(result, ensure_ascii=False)[:600]}")
    texts = [item.get("text", "") for item in content if isinstance(item, dict)]
    answer = "\n".join(texts).strip()
    if not answer:
        raise SystemExit(f"MiniMax Anthropic response has empty text: {json.dumps(result, ensure_ascii=False)[:600]}")
    return answer


def call_minimax_for_test(endpoint, model, api_key, db, question, sources):
    source_text = "\n\n".join(
        f"[{index + 1}] {source['title']}\n{source['snippet']}"
        for index, source in enumerate(sources)
    )
    payload = {
        "model": model,
        "messages": [
            {
                "role": "system",
                "content": "你是销售的 AI 分身，只能基于资料回答，回答要简短。",
            },
            {
                "role": "user",
                "content": (
                    f"客户问题：{question}\n\n"
                    f"业务资料：{db['profile']['knowledge']}\n\n"
                    f"检索片段：{source_text}"
                ),
            },
        ],
        "temperature": 0.35,
        "max_tokens": 300,
    }
    request = urllib.request.Request(
        endpoint,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            result = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        body = error.read().decode("utf-8", errors="replace")[:600]
        raise SystemExit(f"MiniMax HTTP {error.code}: {body}")
    except urllib.error.URLError as error:
        raise SystemExit(f"MiniMax network error: {error.reason}")
    except TimeoutError:
        raise SystemExit("MiniMax network timeout")

    choices = result.get("choices") if isinstance(result, dict) else None
    if not choices:
        raise SystemExit(f"MiniMax response has no choices: {json.dumps(result, ensure_ascii=False)[:600]}")
    content = choices[0].get("message", {}).get("content", "")
    if not content:
        raise SystemExit(f"MiniMax response has empty content: {json.dumps(result, ensure_ascii=False)[:600]}")
    return content.strip()


if __name__ == "__main__":
    main()
