from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse
from xml.etree import ElementTree
import base64
import copy
import hashlib
import hmac
import io
import json
import mimetypes
import os
import re
import time
import urllib.error
import urllib.request
import zipfile


ROOT = Path(__file__).resolve().parent


def load_env_file():
    env_path = ROOT / ".env"
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


load_env_file()

DATA_DIR = Path(os.environ.get("DATA_DIR", ROOT / "data")).expanduser()
DB_PATH = DATA_DIR / "db.json"
HOST = os.environ.get("HOST", "127.0.0.1")
PORT = int(os.environ.get("PORT", "8787"))
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "admin123")


DEFAULT_STATE = {
    "profile": {
        "name": "林青",
        "title": "增长顾问 / 企业 AI 转型服务",
        "summary": "我帮助中小企业把销售资料、案例和知识沉淀成 AI 销售分身，让客户更快理解价值，让销售更快识别高意向机会。",
        "knowledge": "服务包括 AI 销售名片、企业知识库问答、客户意向评分、销售跟进建议。适合 ToB 服务、咨询顾问、招商加盟、教育培训、房产家装、医美大健康等高客单价销售场景。第一版通常 2-4 周上线，费用根据资料量、页面定制、后台功能和模型调用量评估。案例：帮助一家招商公司把 40 页项目介绍整理成 AI 问答页，销售能看到客户问了价格、加盟条件和城市保护政策，跟进优先级更清楚。",
        "values": [
            "把复杂业务资料整理成客户听得懂的介绍",
            "让客户通过提问理解服务、案例、流程和费用",
            "自动记录客户兴趣点，帮助销售优先跟进高意向客户",
        ],
    },
    "files": [],
    "leads": {},
    "selectedLead": "张总｜制造业老板",
}


def ensure_db():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if not DB_PATH.exists():
        write_db(copy.deepcopy(DEFAULT_STATE))


def read_db():
    ensure_db()
    db = json.loads(DB_PATH.read_text(encoding="utf-8"))
    return expose_active_card(migrate_db(db))


def write_db(db):
    db = sync_active_card(migrate_db(db))
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    DB_PATH.write_text(json.dumps(db, ensure_ascii=False, indent=2), encoding="utf-8")


def create_card_from_state(card_id, name, state=None):
    base = copy.deepcopy(state or DEFAULT_STATE)
    return {
        "id": card_id,
        "name": name,
        "profile": base.get("profile", copy.deepcopy(DEFAULT_STATE["profile"])),
        "files": base.get("files", []),
        "leads": base.get("leads", {}),
        "selectedLead": base.get("selectedLead", DEFAULT_STATE["selectedLead"]),
        "createdAt": time.strftime("%Y-%m-%dT%H:%M:%S"),
    }


def migrate_db(db):
    if "cards" not in db:
        db["activeCardId"] = db.get("activeCardId", "default")
        db["cards"] = {
            "default": create_card_from_state("default", db.get("profile", {}).get("name", "默认名片"), db)
        }
    db.setdefault("activeCardId", next(iter(db["cards"].keys())))
    if db["activeCardId"] not in db["cards"]:
        db["activeCardId"] = next(iter(db["cards"].keys()))
    return db


def expose_active_card(db):
    card = db["cards"][db["activeCardId"]]
    db["profile"] = card["profile"]
    db["files"] = card["files"]
    db["leads"] = card["leads"]
    db["selectedLead"] = card["selectedLead"]
    db["cardList"] = [
        {"id": card_id, "name": item.get("name") or item.get("profile", {}).get("name", card_id)}
        for card_id, item in db["cards"].items()
    ]
    return db


def sync_active_card(db):
    if "cards" not in db:
        return db
    card = db["cards"][db["activeCardId"]]
    card["profile"] = db.get("profile", card["profile"])
    card["files"] = db.get("files", card["files"])
    card["leads"] = db.get("leads", card["leads"])
    card["selectedLead"] = db.get("selectedLead", card["selectedLead"])
    card["name"] = card.get("name") or card["profile"].get("name", card["id"])
    return db


def clean_text(value):
    return re.sub(r"\s+", " ", str(value or "")).strip()


def slugify(value):
    text = re.sub(r"[^a-zA-Z0-9\u4e00-\u9fa5_-]+", "-", clean_text(value)).strip("-")
    return text[:40] or f"card-{int(time.time())}"


def activate_card_from_body(db, body):
    card_id = clean_text(body.get("cardId"))
    if card_id and card_id in db.get("cards", {}):
        db["activeCardId"] = card_id
        expose_active_card(db)
    return db


def now_time():
    return time.strftime("%H:%M")


def unique(items):
    output = []
    for item in items:
        if item not in output:
            output.append(item)
    return output


def extract_values(text):
    sentences = [item.strip() for item in re.split(r"[。；;\n]", text) if item.strip()]
    return sentences[:3] if sentences else DEFAULT_STATE["profile"]["values"]


def chunk_text(text):
    text = clean_text(text)
    if not text:
        return []
    chunks = []
    for start in range(0, len(text), 900):
        chunks.append(text[start : start + 1100])
    return chunks[:80]


def extract_text_from_upload(name, mime_type, raw_text="", content_base64=""):
    text = clean_text(raw_text)[:60000]
    if text:
        return text, "ready"

    if not content_base64:
        return "", "pending_parser"

    try:
        data = base64.b64decode(content_base64, validate=False)
    except (ValueError, TypeError):
        return "", "failed_parser"

    suffix = Path(name or "").suffix.lower()
    if suffix in {".docx", ".pptx", ".xlsx"}:
        parsed = extract_office_text(data, suffix)
        return clean_text(parsed)[:60000], "ready" if parsed else "failed_parser"
    if suffix == ".pdf" or mime_type == "application/pdf":
        parsed = extract_pdf_text_light(data)
        return clean_text(parsed)[:60000], "ready" if parsed else "pending_parser"
    if suffix in {".txt", ".md", ".csv", ".json", ".html", ".css", ".js", ".xml"}:
        parsed = decode_text_bytes(data)
        return clean_text(parsed)[:60000], "ready" if parsed else "failed_parser"
    return "", "pending_parser"


def extract_office_text(data, suffix):
    text_parts = []
    prefixes = {
        ".docx": ("word/document.xml", "word/header", "word/footer"),
        ".pptx": ("ppt/slides/", "ppt/notesSlides/"),
        ".xlsx": ("xl/sharedStrings.xml", "xl/worksheets/"),
    }
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            for member in archive.namelist():
                if not member.endswith(".xml"):
                    continue
                if not member.startswith(prefixes.get(suffix, ())):
                    continue
                xml = archive.read(member)
                text_parts.extend(extract_xml_text(xml))
    except (zipfile.BadZipFile, KeyError, RuntimeError):
        return ""
    return "\n".join(part for part in text_parts if part)


def extract_xml_text(xml_bytes):
    try:
        root = ElementTree.fromstring(xml_bytes)
    except ElementTree.ParseError:
        return []
    output = []
    for node in root.iter():
        if node.text and node.text.strip():
            output.append(node.text.strip())
    return output


def extract_pdf_text_light(data):
    raw = decode_text_bytes(data)
    if not raw:
        return ""
    candidates = []
    for match in re.findall(r"\((.{2,200}?)\)", raw, flags=re.S):
        cleaned = match.replace("\\)", ")").replace("\\(", "(").replace("\\n", " ")
        if re.search(r"[\u4e00-\u9fa5A-Za-z]{2,}", cleaned):
            candidates.append(cleaned)
    if candidates:
        return "\n".join(candidates[:300])
    readable = re.findall(r"[\u4e00-\u9fa5A-Za-z0-9，。；：、,.!?%/ -]{8,}", raw)
    return "\n".join(readable[:300])


def decode_text_bytes(data):
    for encoding in ("utf-8", "utf-16", "gb18030", "latin-1"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return ""


def tokenize(text):
    cleaned = clean_text(text)
    raw_tokens = re.findall(r"[\u4e00-\u9fa5]{2,}|[a-zA-Z0-9]{2,}", cleaned)
    tokens = []
    for token in raw_tokens:
        tokens.append(token)
        if re.fullmatch(r"[\u4e00-\u9fa5]{4,}", token):
            for size in (2, 3, 4):
                tokens.extend(token[index : index + size] for index in range(0, len(token) - size + 1))
    return unique(tokens)[:80]


def hydrate_lead(db, name):
    if name not in db["leads"]:
        db["leads"][name] = {
            "name": name,
            "score": 12,
            "tags": ["新访客"],
            "source": "direct",
            "visits": 0,
            "contact": None,
            "messages": [],
            "actions": [],
            "createdAt": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "lastActiveAt": time.strftime("%Y-%m-%dT%H:%M:%S"),
        }
    lead = db["leads"][name]
    lead.setdefault("source", "direct")
    lead.setdefault("visits", 0)
    lead.setdefault("actions", [])
    lead.setdefault("messages", [])
    lead.setdefault("contact", None)
    lead.setdefault("aiInsight", build_rule_insight(lead))
    return lead


def source_label(source):
    labels = {
        "wechat": "微信",
        "qrcode": "二维码",
        "coze": "Coze",
        "campaign": "活动",
        "direct": "直接访问",
    }
    return labels.get(source, source or "直接访问")


def csv_escape(value):
    text = str(value or "")
    if any(char in text for char in [",", '"', "\n"]):
        return '"' + text.replace('"', '""') + '"'
    return text


def build_leads_csv(db):
    rows = [["客户", "意向分", "意向等级", "来源", "访问次数", "关注点", "提问数", "行为数", "最后活跃"]]
    for lead in sorted(db.get("leads", {}).values(), key=lambda item: item.get("score", 0), reverse=True):
        score = lead.get("score", 0)
        level = "高意向" if score >= 75 else "中意向" if score >= 45 else "低意向"
        question_count = len([item for item in lead.get("messages", []) if item.get("role") == "user"])
        rows.append(
            [
                lead.get("name", ""),
                score,
                level,
                source_label(lead.get("source")),
                lead.get("visits", 0),
                " / ".join(lead.get("tags", [])),
                question_count,
                len(lead.get("actions", [])),
                lead.get("lastActiveAt", ""),
            ]
        )
    return "\n".join(",".join(csv_escape(cell) for cell in row) for row in rows)


def build_rule_insight(lead):
    score = int(lead.get("score", 0))
    level = "高意向" if score >= 75 else "中意向" if score >= 45 else "低意向"
    next_action = (
        "24 小时内主动跟进，重点提供案例、费用区间和落地路径。"
        if score >= 75
        else "发送一页式方案，引导客户明确预算、周期和决策人。"
        if score >= 45
        else "先用行业案例培养兴趣，避免过早报价。"
    )
    return {
        "probability": score,
        "level": level,
        "tags": lead.get("tags", [])[:5],
        "summary": "根据客户提问和访问行为生成的规则洞察。",
        "nextAction": next_action,
        "risks": [],
        "source": "rules",
    }


def update_lead_ai_insight(db, lead):
    previous_score = int(lead.get("score", 0))
    insight = generate_ai_insight(db, lead)
    if not insight:
        insight = build_rule_insight(lead)

    lead["aiInsight"] = insight
    ai_score = max(0, min(100, int(insight.get("probability", lead.get("score", 0)))))
    lead["score"] = max(previous_score, ai_score) if lead.get("contact") else ai_score
    insight["probability"] = lead["score"]
    insight["level"] = "高意向" if lead["score"] >= 75 else "中意向" if lead["score"] >= 45 else "低意向"
    insight_tags = [clean_text(tag) for tag in insight.get("tags", []) if clean_text(tag)]
    if insight_tags:
        lead["tags"] = unique([*lead.get("tags", []), *insight_tags])[:8]
    return insight


def generate_ai_insight(db, lead):
    if not configured_llm_key():
        return None

    questions = [
        item.get("text", "")
        for item in lead.get("messages", [])
        if item.get("role") == "user"
    ][-8:]
    actions = [item.get("action", "") for item in lead.get("actions", [])][-8:]
    prompt = f"""请分析这个 AI 名片访客的成交意向，只输出 JSON，不要输出 Markdown。

名片定位：{db['profile'].get('title', '')}
业务资料：{db['profile'].get('knowledge', '')[:1200]}

访客：{lead.get('name', '')}
来源：{source_label(lead.get('source'))}
访问次数：{lead.get('visits', 0)}
当前规则分：{lead.get('score', 0)}
客户问题：{json.dumps(questions, ensure_ascii=False)}
客户行为：{json.dumps(actions, ensure_ascii=False)}

JSON 字段：
{{
  "probability": 0-100 的整数,
  "level": "低意向" 或 "中意向" 或 "高意向",
  "tags": ["最多5个中文标签"],
  "summary": "一句话总结客户意向",
  "nextAction": "下一步销售跟进建议",
  "risks": ["最多3个风险或不确定点"]
}}"""

    system_prompt = "你是销售线索分析助手。只输出合法 JSON，不要解释，不要输出思考过程。"
    raw = call_configured_llm_raw(system_prompt, prompt, max_tokens=700, temperature=0.2)
    if not raw:
        return None
    return parse_insight_json(clean_model_answer(raw))


def call_configured_llm_raw(system_prompt, user_prompt, max_tokens=700, temperature=0.3):
    provider = os.environ.get("LLM_PROVIDER", "").strip().lower()
    api_style = os.environ.get("LLM_API_STYLE", "").strip().lower()
    api_key = os.environ.get("LLM_API_KEY", "").strip()
    if not configured_llm_key():
        return None

    if provider == "coze":
        return call_coze_prompt(system_prompt, user_prompt, max_tokens=max_tokens)

    if not api_key:
        return None

    if provider != "minimax" or api_style == "anthropic":
        return None

    base_url = os.environ.get("LLM_BASE_URL", "").strip()
    api_url = os.environ.get("LLM_API_URL", "").strip()
    endpoint = build_chat_completions_endpoint(base_url, api_url)
    model = os.environ.get("LLM_MODEL", "MiniMax-M2.7-highspeed").strip()
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(
        endpoint,
        data=data,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            result = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError):
        return None

    choices = result.get("choices") if isinstance(result, dict) else None
    if isinstance(choices, list) and choices:
        content = choices[0].get("message", {}).get("content", "")
        return content.strip() if isinstance(content, str) else None
    return None


def parse_insight_json(text):
    match = re.search(r"\{.*\}", text, flags=re.S)
    if not match:
        return None
    try:
        data = json.loads(match.group(0))
    except json.JSONDecodeError:
        return None

    probability = data.get("probability", 0)
    try:
        probability = int(probability)
    except (TypeError, ValueError):
        probability = 0
    probability = max(0, min(100, probability))
    level = data.get("level") or ("高意向" if probability >= 75 else "中意向" if probability >= 45 else "低意向")
    tags = data.get("tags") if isinstance(data.get("tags"), list) else []
    risks = data.get("risks") if isinstance(data.get("risks"), list) else []
    return {
        "probability": probability,
        "level": clean_text(level),
        "tags": [clean_text(item) for item in tags if clean_text(item)][:5],
        "summary": clean_text(data.get("summary"))[:160],
        "nextAction": clean_text(data.get("nextAction"))[:220],
        "risks": [clean_text(item) for item in risks if clean_text(item)][:3],
        "source": "ai",
    }


def retrieve_sources(db, question):
    docs = [
        {
            "title": "名片知识库",
            "text": f"{db['profile']['summary']}\n{db['profile']['knowledge']}",
        }
    ]
    for file in db.get("files", []):
        for index, chunk in enumerate(file.get("chunks", []), start=1):
            docs.append({"title": f"{file.get('name', '资料')} 片段 {index}", "text": chunk})

    tokens = tokenize(question)
    scored = []
    for doc in docs:
        score = sum(1 for token in tokens if token in doc["text"])
        scored.append({**doc, "score": score})
    scored.sort(key=lambda item: item["score"], reverse=True)

    selected = [
        doc
        for doc in scored
        if doc["score"] > 0 or doc["title"] == "名片知识库"
    ][:3]
    return [{"title": doc["title"], "snippet": doc["text"][:180]} for doc in selected]


def update_lead_intent(lead, text):
    rules = [
        (r"收费|价格|多少钱|预算|费用", "关注价格", 18),
        (r"案例|客户|效果|成功", "关注案例", 16),
        (r"周期|多久|上线|开发", "关注周期", 12),
        (r"适合|行业|谁用|场景", "确认适配", 10),
        (r"合同|付款|发票|交付", "进入采购", 22),
        (r"微信|电话|联系|预约", "想要沟通", 25),
    ]

    matched = []
    added_score = 6
    for pattern, tag, score in rules:
        if re.search(pattern, text):
            lead["tags"] = unique([*lead["tags"], tag])
            matched.append(tag)
            added_score += score
    lead["score"] = min(100, lead["score"] + added_score)
    return matched


def generate_ai_reply(db, question, sources):
    llm_answer = call_configured_llm(db, question, sources)
    if llm_answer:
        return clean_model_answer(llm_answer)

    source_text = "\n".join(source["snippet"] for source in sources)
    if re.search(r"收费|价格|多少钱|预算|费用", question):
        return "费用会根据资料量、页面定制、后台功能和模型调用量评估。建议第一版先做资料整理、AI 问答、客户记录和意向评分，等真实客户跑通后再扩展 CRM、企微和自动跟进。"
    if re.search(r"案例|客户|效果|成功", question):
        return "可以先用资料库中的案例说明价值：把长篇介绍变成可问答页面，客户问价格、条件、流程时，销售后台能看到关注点和优先级。正式版会从你上传的案例中提取更具体的回答。"
    if re.search(r"周期|多久|上线|开发", question):
        return "第一版通常 2-4 周上线，范围包括 AI 名片页、资料入库、问答、访客记录、意向评分和销售后台。复杂的视频理解、企微、CRM 同步可以放到第二阶段。"
    if re.search(r"适合|行业|谁用|场景", question):
        return "它适合需要解释信任、客单价较高、客户决策周期较长的业务，比如 ToB 服务、咨询顾问、招商加盟、教育培训、房产家装、医美大健康。"
    if re.search(r"看到|记录|后台|问题|洞察", question):
        return "后台会记录客户提问、访问行为、点击预约或加微信动作，并生成关注点标签、意向评分和跟进建议，帮助销售判断谁应该优先跟进。"
    return f"根据当前资料库，我建议这样理解：{source_text or db['profile']['knowledge'][:180]}。如果你想继续了解，可以问适用行业、费用、案例、上线周期或后台洞察。"


def clean_model_answer(answer):
    text = re.sub(r"<think>.*?</think>", "", answer, flags=re.S | re.I)
    text = re.sub(r"<thinking>.*?</thinking>", "", text, flags=re.S | re.I)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def call_configured_llm(db, question, sources):
    provider = os.environ.get("LLM_PROVIDER", "").strip().lower()
    api_style = os.environ.get("LLM_API_STYLE", "").strip().lower()
    api_url = os.environ.get("LLM_API_URL", "").strip()
    base_url = os.environ.get("LLM_BASE_URL", "").strip()

    if provider == "coze":
        return call_coze_llm(db, question, sources)

    if provider == "minimax" and api_style == "anthropic":
        return call_anthropic_compatible_llm(db, question, sources, base_url, api_url)

    if provider in {"minimax", "openai_compatible"}:
        return call_openai_compatible_llm(db, question, sources, base_url, api_url)

    if not api_url:
        return None

    payload = {
        "model": os.environ.get("LLM_MODEL", ""),
        "question": question,
        "profile": db["profile"],
        "sources": sources,
        "instructions": [
            "你是销售的 AI 分身，只能基于资料回答。",
            "不要编造案例、价格、客户名称或交付承诺。",
            "不要编造客户姓名或称呼，不要擅自称呼客户为某总。",
            "回答要简洁，优先帮助客户理解业务和推动下一步沟通。",
            "敏感问题、合同细节、最终报价应引导人工确认。",
        ],
    }
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    headers = {"Content-Type": "application/json"}
    api_key = os.environ.get("LLM_API_KEY", "").strip()
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    request = urllib.request.Request(api_url, data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            result = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError):
        return None

    if isinstance(result, dict):
        for key in ("answer", "content", "text", "message"):
            value = result.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip()
        choices = result.get("choices")
        if isinstance(choices, list) and choices:
            message = choices[0].get("message", {}) if isinstance(choices[0], dict) else {}
            content = message.get("content")
            if isinstance(content, str) and content.strip():
                return content.strip()
    return None


def build_llm_prompts(db, question, sources):
    source_text = "\n\n".join(
        f"[{index + 1}] {source['title']}\n{source['snippet']}"
        for index, source in enumerate(sources)
    )
    system_prompt = (
        "你是销售的 AI 分身，只能基于提供的个人资料、业务资料和检索片段回答。"
        "不要编造案例、价格、客户名称、资质或交付承诺。"
        "不要编造客户姓名或称呼，不要擅自称呼客户为某总。"
        "如果资料不足，要明确说明并引导客户预约人工沟通。"
        "回答要简洁、可信、偏销售顾问语气，不要像客服模板。"
    )
    user_prompt = f"""客户问题：{question}

名片资料：
姓名：{db['profile'].get('name', '')}
定位：{db['profile'].get('title', '')}
简介：{db['profile'].get('summary', '')}
业务知识：{db['profile'].get('knowledge', '')}

检索到的资料片段：
{source_text or "暂无额外片段"}

请直接给客户回答，控制在 150 字以内。不要使用客户姓名或“某总”称呼。"""
    return system_prompt, user_prompt


def configured_llm_key():
    provider = os.environ.get("LLM_PROVIDER", "").strip().lower()
    if provider == "coze":
        return os.environ.get("COZE_PAT", "").strip() or os.environ.get("LLM_API_KEY", "").strip()
    return os.environ.get("LLM_API_KEY", "").strip()


def build_coze_chat_endpoint(base_url="", api_url=""):
    if api_url:
        return api_url
    base = base_url or os.environ.get("COZE_API_BASE", "").strip() or "https://api.coze.cn"
    base = base.rstrip("/")
    if base.endswith("/v3/chat"):
        return base
    return f"{base}/v3/chat"


def parse_coze_sse_answer(text):
    current_event = ""
    answers = []
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith("event:"):
            current_event = line.split(":", 1)[1].strip()
            continue
        if not line.startswith("data:"):
            continue
        payload_text = line.split(":", 1)[1].strip()
        if not payload_text or payload_text == "[DONE]":
            continue
        try:
            payload = json.loads(payload_text)
        except json.JSONDecodeError:
            continue
        if not isinstance(payload, dict):
            continue
        message_type = payload.get("type")
        content = payload.get("content")
        content_type = payload.get("content_type")
        if (
            current_event == "conversation.message.completed"
            and message_type == "answer"
            and content_type in {None, "text"}
            and isinstance(content, str)
            and content.strip()
        ):
            answers.append(content.strip())
    return "\n".join(answers).strip()


def call_coze_prompt(system_prompt, user_prompt, max_tokens=700):
    api_key = configured_llm_key()
    bot_id = os.environ.get("COZE_BOT_ID", "").strip() or os.environ.get("LLM_MODEL", "").strip()
    if not api_key or not bot_id:
        return None

    combined_prompt = f"{system_prompt}\n\n{user_prompt}\n\n请控制在 {max_tokens} tokens 以内。"
    return call_coze_chat(combined_prompt, api_key=api_key, bot_id=bot_id)


def call_coze_llm(db, question, sources):
    system_prompt, user_prompt = build_llm_prompts(db, question, sources)
    return call_coze_prompt(system_prompt, user_prompt, max_tokens=int(os.environ.get("LLM_MAX_TOKENS", "700")))


def call_coze_chat(prompt, api_key="", bot_id="", user_id="ai_card_visitor"):
    api_key = api_key or configured_llm_key()
    bot_id = bot_id or os.environ.get("COZE_BOT_ID", "").strip() or os.environ.get("LLM_MODEL", "").strip()
    if not api_key or not bot_id:
        return None

    endpoint = build_coze_chat_endpoint(
        os.environ.get("COZE_API_BASE", "").strip(),
        os.environ.get("COZE_API_URL", "").strip(),
    )
    payload = {
        "bot_id": bot_id,
        "user_id": user_id,
        "stream": True,
        "auto_save_history": False,
        "additional_messages": [
            {
                "role": "user",
                "content": prompt,
                "content_type": "text",
            }
        ],
    }
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(
        endpoint,
        data=data,
        headers={
            "Content-Type": "application/json",
            "Accept": "text/event-stream",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            body = response.read().decode("utf-8", errors="replace")
    except (urllib.error.URLError, TimeoutError, OSError):
        return None

    answer = parse_coze_sse_answer(body)
    if answer:
        return answer
    try:
        result = json.loads(body)
    except json.JSONDecodeError:
        return None
    if isinstance(result, dict):
        data_obj = result.get("data", result)
        if isinstance(data_obj, dict):
            content = data_obj.get("content") or data_obj.get("answer")
            if isinstance(content, str) and content.strip():
                return content.strip()
    return None


def call_openai_compatible_llm(db, question, sources, base_url="", api_url=""):
    api_key = os.environ.get("LLM_API_KEY", "").strip()
    if not api_key:
        return None

    model = os.environ.get("LLM_MODEL", "MiniMax-M2.7-highspeed").strip()
    endpoint = build_chat_completions_endpoint(base_url, api_url)
    if not endpoint:
        return None

    system_prompt, user_prompt = build_llm_prompts(db, question, sources)

    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": float(os.environ.get("LLM_TEMPERATURE", "0.35")),
        "max_tokens": int(os.environ.get("LLM_MAX_TOKENS", "700")),
    }
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(
        endpoint,
        data=data,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            result = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError):
        return None

    choices = result.get("choices") if isinstance(result, dict) else None
    if isinstance(choices, list) and choices:
        message = choices[0].get("message", {}) if isinstance(choices[0], dict) else {}
        content = message.get("content")
        if isinstance(content, str) and content.strip():
            return content.strip()
    return None


def call_anthropic_compatible_llm(db, question, sources, base_url="", api_url=""):
    api_key = os.environ.get("LLM_API_KEY", "").strip()
    if not api_key:
        return None

    model = os.environ.get("LLM_MODEL", "MiniMax-M2.7").strip()
    endpoint = build_anthropic_messages_endpoint(base_url, api_url)
    if not endpoint:
        return None

    system_prompt, user_prompt = build_llm_prompts(db, question, sources)
    payload = {
        "model": model,
        "system": system_prompt,
        "messages": [{"role": "user", "content": user_prompt}],
        "temperature": float(os.environ.get("LLM_TEMPERATURE", "0.35")),
        "max_tokens": int(os.environ.get("LLM_MAX_TOKENS", "700")),
    }
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(
        endpoint,
        data=data,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
            "x-api-key": api_key,
            "anthropic-version": os.environ.get("ANTHROPIC_VERSION", "2023-06-01"),
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            result = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError):
        return None

    content = result.get("content") if isinstance(result, dict) else None
    if isinstance(content, list):
        texts = [
            item.get("text", "")
            for item in content
            if isinstance(item, dict) and item.get("type") == "text"
        ]
        answer = "\n".join(text for text in texts if text).strip()
        if answer:
            return answer
    return None


def build_chat_completions_endpoint(base_url, api_url):
    if api_url:
        return api_url
    base = base_url or "https://api.minimax.io/v1"
    base = base.rstrip("/")
    if base.endswith("/chat/completions"):
        return base
    return f"{base}/chat/completions"


def build_anthropic_messages_endpoint(base_url, api_url):
    if api_url:
        return api_url
    base = base_url or "https://api.minimaxi.com/anthropic"
    base = base.rstrip("/")
    if base.endswith("/v1/messages"):
        return base
    return f"{base}/v1/messages"


def build_health_payload():
    provider = os.environ.get("LLM_PROVIDER", "").strip().lower()
    base_url = os.environ.get("LLM_BASE_URL", "").strip()
    api_url = os.environ.get("LLM_API_URL", "").strip()
    api_key = configured_llm_key()
    coze_api_base = os.environ.get("COZE_API_BASE", "").strip()
    coze_api_url = os.environ.get("COZE_API_URL", "").strip()
    endpoint = build_coze_chat_endpoint(coze_api_base, coze_api_url) if provider == "coze" else (
        build_anthropic_messages_endpoint(base_url, api_url)
        if os.environ.get("LLM_API_STYLE", "").strip().lower() == "anthropic"
        else build_chat_completions_endpoint(base_url, api_url)
    )
    return {
        "app": "ai-card-mvp",
        "status": "ok",
        "llm": {
            "provider": provider or "local_rules",
            "api_style": os.environ.get("LLM_API_STYLE", "").strip() or "openai",
            "base_url": base_url,
            "coze_api_base": coze_api_base,
            "endpoint": endpoint,
            "model": os.environ.get("COZE_BOT_ID", "").strip() if provider == "coze" else os.environ.get("LLM_MODEL", "").strip(),
            "api_key_present": bool(api_key),
            "api_key_length": len(api_key),
        },
    }


def admin_token():
    return hmac.new(
        ADMIN_PASSWORD.encode("utf-8"),
        b"ai-card-admin",
        hashlib.sha256,
    ).hexdigest()


def is_admin_request(handler):
    token = handler.headers.get("X-Admin-Token", "").strip()
    return bool(token) and hmac.compare_digest(token, admin_token())


def is_admin_state_request(parsed):
    return "mode=admin" in parsed.query


class AppHandler(BaseHTTPRequestHandler):
    def do_OPTIONS(self):
        self.send_response(204)
        self.add_cors()
        self.end_headers()

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/api/state":
            if is_admin_state_request(parsed) and not is_admin_request(self):
                self.send_json(401, {"error": "admin auth required"})
                return
            self.send_json(200, read_db())
            return
        if parsed.path == "/api/health":
            self.send_json(200, build_health_payload())
            return
        if parsed.path == "/api/leads.csv":
            if not is_admin_request(self):
                self.send_json(401, {"error": "admin auth required"})
                return
            self.send_csv(build_leads_csv(read_db()))
            return
        self.serve_static(parsed.path)

    def do_POST(self):
        parsed = urlparse(self.path)
        if parsed.path == "/api/admin-login":
            self.handle_admin_login()
            return
        if parsed.path == "/api/cards":
            if not is_admin_request(self):
                self.send_json(401, {"error": "admin auth required"})
                return
            self.handle_create_card()
            return
        if parsed.path == "/api/active-card":
            if not is_admin_request(self):
                self.send_json(401, {"error": "admin auth required"})
                return
            self.handle_active_card()
            return
        if parsed.path == "/api/assets":
            if not is_admin_request(self):
                self.send_json(401, {"error": "admin auth required"})
                return
            self.handle_asset()
            return
        if parsed.path == "/api/chat":
            self.handle_chat()
            return
        if parsed.path == "/api/events":
            self.handle_event()
            return
        if parsed.path == "/api/contact":
            self.handle_contact()
            return
        if parsed.path == "/api/coze/lead":
            self.handle_coze_lead()
            return
        if parsed.path == "/api/reset":
            if not is_admin_request(self):
                self.send_json(401, {"error": "admin auth required"})
                return
            db = copy.deepcopy(DEFAULT_STATE)
            write_db(db)
            self.send_json(200, db)
            return
        self.send_json(404, {"error": "not found"})

    def handle_admin_login(self):
        body = self.read_json()
        password = clean_text(body.get("password"))
        if hmac.compare_digest(password, ADMIN_PASSWORD):
            self.send_json(200, {"ok": True, "token": admin_token()})
            return
        self.send_json(401, {"ok": False, "error": "invalid password"})

    def handle_create_card(self):
        body = self.read_json()
        db = read_db()
        name = clean_text(body.get("name")) or f"AI 名片 {len(db.get('cards', {})) + 1}"
        base_id = slugify(name)
        card_id = base_id
        index = 2
        while card_id in db["cards"]:
            card_id = f"{base_id}-{index}"
            index += 1
        db["cards"][card_id] = create_card_from_state(card_id, name)
        db["activeCardId"] = card_id
        write_db(expose_active_card(db))
        self.send_json(200, read_db())

    def handle_active_card(self):
        body = self.read_json()
        db = read_db()
        card_id = clean_text(body.get("cardId"))
        if card_id not in db.get("cards", {}):
            self.send_json(404, {"error": "card not found"})
            return
        db["activeCardId"] = card_id
        write_db(expose_active_card(db))
        self.send_json(200, read_db())

    def do_PUT(self):
        parsed = urlparse(self.path)
        if parsed.path != "/api/profile":
            self.send_json(404, {"error": "not found"})
            return
        if not is_admin_request(self):
            self.send_json(401, {"error": "admin auth required"})
            return
        body = self.read_json()
        db = read_db()
        db = activate_card_from_body(db, body)
        db["profile"] = {
            **db["profile"],
            "name": clean_text(body.get("name")) or DEFAULT_STATE["profile"]["name"],
            "title": clean_text(body.get("title")) or DEFAULT_STATE["profile"]["title"],
            "summary": clean_text(body.get("summary")) or DEFAULT_STATE["profile"]["summary"],
            "knowledge": clean_text(body.get("knowledge")) or DEFAULT_STATE["profile"]["knowledge"],
        }
        db["profile"]["values"] = extract_values(db["profile"]["knowledge"])
        write_db(db)
        self.send_json(200, db)

    def handle_asset(self):
        body = self.read_json(limit=16 * 1024 * 1024)
        if body.get("__error") == "request body too large":
            self.send_json(413, {"error": "file payload too large"})
            return
        db = activate_card_from_body(read_db(), body)
        name = clean_text(body.get("name")) or "未命名资料"
        mime_type = clean_text(body.get("type")) or "未知类型"
        text, status = extract_text_from_upload(
            name,
            mime_type,
            body.get("text", ""),
            body.get("contentBase64", ""),
        )
        asset = {
            "id": f"asset_{int(time.time() * 1000)}",
            "name": name,
            "size": int(body.get("size") or 0),
            "type": mime_type,
            "text": text,
            "chunks": chunk_text(text),
            "status": status,
            "addedAt": time.strftime("%Y/%m/%d %H:%M:%S"),
        }
        db["files"] = [asset, *db.get("files", [])][:20]
        write_db(db)
        self.send_json(200, db)

    def handle_chat(self):
        body = self.read_json()
        db = activate_card_from_body(read_db(), body)
        visitor = clean_text(body.get("visitor")) or db["selectedLead"]
        source = clean_text(body.get("source")) or "direct"
        message = clean_text(body.get("message"))
        if not message:
            self.send_json(400, {"error": "message is required"})
            return

        db["selectedLead"] = visitor
        lead = hydrate_lead(db, visitor)
        lead["source"] = source
        lead["messages"].append({"role": "user", "text": message, "time": now_time()})
        intent = update_lead_intent(lead, message)
        sources = retrieve_sources(db, message)
        answer = generate_ai_reply(db, message, sources)
        lead["messages"].append(
            {"role": "ai", "text": answer, "time": now_time(), "sources": sources}
        )
        insight = update_lead_ai_insight(db, lead)
        lead["lastActiveAt"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        write_db(db)
        self.send_json(200, {"answer": answer, "sources": sources, "intent": intent, "insight": insight, "state": db})

    def handle_event(self):
        body = self.read_json()
        db = activate_card_from_body(read_db(), body)
        visitor = clean_text(body.get("visitor")) or db["selectedLead"]
        source = clean_text(body.get("source")) or "direct"
        action = clean_text(body.get("action"))
        lead = hydrate_lead(db, visitor)
        lead["source"] = lead.get("source") or source
        lead["actions"].append({"action": action, "time": now_time()})
        if action == "页面访问":
            lead["visits"] = int(lead.get("visits") or 0) + 1
            lead["tags"] = unique([*lead["tags"], source_label(source)])
            lead["score"] = min(100, lead["score"] + 3)
        else:
            lead["tags"] = unique([*lead["tags"], "加微信" if "微信" in action else "预约沟通"])
            lead["score"] = min(100, lead["score"] + 18)
        lead["lastActiveAt"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        write_db(db)
        self.send_json(200, db)

    def handle_contact(self):
        body = self.read_json()
        db = activate_card_from_body(read_db(), body)
        visitor = clean_text(body.get("visitor")) or db["selectedLead"]
        source = clean_text(body.get("source")) or "direct"
        raw_contact = body.get("contact") or {}
        lead = hydrate_lead(db, visitor)
        lead["source"] = lead.get("source") or source
        lead["contact"] = {
            "name": clean_text(raw_contact.get("name"))[:80],
            "phone": clean_text(raw_contact.get("phone"))[:80],
            "need": clean_text(raw_contact.get("need"))[:500],
            "preferredTime": clean_text(raw_contact.get("preferredTime"))[:120],
            "submittedAt": time.strftime("%Y-%m-%dT%H:%M:%S"),
        }
        lead["actions"].append({"action": "提交预约留资", "time": now_time()})
        lead["tags"] = unique([*lead.get("tags", []), "已留资", "明确需求" if lead["contact"]["need"] else "预约沟通"])
        lead["score"] = min(100, int(lead.get("score", 0)) + 28)
        update_lead_ai_insight(db, lead)
        lead["lastActiveAt"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        write_db(db)
        self.send_json(200, db)

    def handle_coze_lead(self):
        body = self.read_json()
        secret = os.environ.get("COZE_WEBHOOK_SECRET", "").strip()
        if secret:
            provided = self.headers.get("X-Coze-Secret", "").strip() or clean_text(body.get("secret"))
            if not hmac.compare_digest(provided, secret):
                self.send_json(401, {"error": "invalid coze secret"})
                return

        db = activate_card_from_body(read_db(), body)
        visitor = (
            clean_text(body.get("visitor"))
            or clean_text(body.get("user_id"))
            or clean_text(body.get("userId"))
            or "Coze客户"
        )
        source = clean_text(body.get("source")) or "coze"
        message = clean_text(body.get("message") or body.get("question"))
        action = clean_text(body.get("action")) or ("客户提问" if message else "Coze会话")
        raw_contact = body.get("contact") if isinstance(body.get("contact"), dict) else {}

        db["selectedLead"] = visitor
        lead = hydrate_lead(db, visitor)
        lead["source"] = source
        lead["actions"].append({"action": action, "time": now_time()})
        if message:
            lead["messages"].append({"role": "user", "text": message, "time": now_time(), "channel": "coze"})
            update_lead_intent(lead, message)
        if raw_contact:
            lead["contact"] = {
                "name": clean_text(raw_contact.get("name"))[:80],
                "phone": clean_text(raw_contact.get("phone"))[:80],
                "need": clean_text(raw_contact.get("need"))[:500],
                "preferredTime": clean_text(raw_contact.get("preferredTime"))[:120],
                "submittedAt": time.strftime("%Y-%m-%dT%H:%M:%S"),
            }
            lead["tags"] = unique([*lead.get("tags", []), "已留资", "明确需求" if lead["contact"]["need"] else "预约沟通"])
            lead["score"] = min(100, int(lead.get("score", 0)) + 28)
        lead["lastActiveAt"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        insight = update_lead_ai_insight(db, lead)
        write_db(db)
        self.send_json(200, {"ok": True, "lead": lead, "insight": insight})

    def serve_static(self, request_path):
        target = ROOT / (request_path.lstrip("/") or "index.html")
        target = target.resolve()
        if ROOT not in target.parents and target != ROOT:
            self.send_json(403, {"error": "forbidden"})
            return
        if not target.exists() or target.is_dir():
            self.send_json(404, {"error": "not found"})
            return
        content_type = mimetypes.guess_type(str(target))[0] or "application/octet-stream"
        if target.suffix in {".html", ".css", ".js", ".json", ".md"}:
            content_type += "; charset=utf-8"
        data = target.read_bytes()
        self.send_response(200)
        self.add_cors()
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def read_json(self, limit=1024 * 1024):
        length = int(self.headers.get("Content-Length", "0"))
        if length > limit:
            self.rfile.read(0)
            return {"__error": "request body too large"}
        raw = self.rfile.read(length).decode("utf-8") if length else "{}"
        return json.loads(raw or "{}")

    def send_json(self, status, payload):
        data = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
        self.send_response(status)
        self.add_cors()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def send_csv(self, payload):
        data = payload.encode("utf-8-sig")
        self.send_response(200)
        self.add_cors()
        self.send_header("Content-Type", "text/csv; charset=utf-8")
        self.send_header("Content-Disposition", "attachment; filename=leads.csv")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def add_cors(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET,POST,PUT,OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")

    def log_message(self, format, *args):
        return


if __name__ == "__main__":
    ensure_db()
    print(f"AI card MVP running at http://{HOST}:{PORT}")
    ThreadingHTTPServer((HOST, PORT), AppHandler).serve_forever()
