from server import (
    DEFAULT_STATE,
    build_leads_csv,
    build_rule_insight,
    create_card_from_state,
    extract_text_from_upload,
    expose_active_card,
    generate_ai_reply,
    hydrate_lead,
    migrate_db,
    parse_insight_json,
    retrieve_sources,
    update_lead_intent,
)
import base64
import copy


db = copy.deepcopy(DEFAULT_STATE)
db["files"].append(
    {
        "name": "招商项目介绍.txt",
        "chunks": ["加盟客户最关心费用、城市保护、开店周期和成功案例。"],
    }
)

lead = hydrate_lead(db, "测试客户")
intent = update_lead_intent(lead, "你们费用多少？有没有成功案例？")
lead["contact"] = {
    "name": "测试客户",
    "phone": "13800000000",
    "need": "想了解费用",
    "preferredTime": "本周五",
}
lead["tags"] = ["新访客", "已留资"]
sources = retrieve_sources(db, "费用 成功案例")
answer = generate_ai_reply(db, "你们费用多少？", sources)

assert "关注价格" in intent
assert "关注案例" in intent
assert lead["score"] > 12
assert len(sources) > 0
assert "费用" in answer
assert "测试客户" in build_leads_csv(db)

text, status = extract_text_from_upload(
    "业务资料.txt",
    "text/plain",
    "",
    base64.b64encode("这是一个 AI 名片业务资料，包含报价和案例。".encode("utf-8")).decode("ascii"),
)
assert status == "ready"
assert "AI 名片" in text
insight = build_rule_insight(lead)
assert "probability" in insight
parsed = parse_insight_json('{"probability": 82, "level": "高意向", "tags": ["关注价格"], "summary": "客户询价", "nextAction": "尽快跟进", "risks": []}')
assert parsed["probability"] == 82
assert parsed["source"] == "ai"

legacy = copy.deepcopy(DEFAULT_STATE)
multi = expose_active_card(migrate_db(legacy))
assert "cards" in multi
assert multi["activeCardId"] == "default"
multi["cards"]["second"] = create_card_from_state("second", "第二张名片")
multi["activeCardId"] = "second"
multi = expose_active_card(multi)
assert multi["profile"]["name"] == "林青"
assert len(multi["cardList"]) == 2

print("python smoke test passed")
