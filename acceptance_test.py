from server import (
    DEFAULT_STATE,
    activate_card_from_body,
    build_leads_csv,
    build_rule_insight,
    create_card_from_state,
    expose_active_card,
    hydrate_lead,
    migrate_db,
    retrieve_sources,
    update_lead_ai_insight,
    update_lead_intent,
)
import copy


def assert_true(condition, message):
    if not condition:
        raise AssertionError(message)


def main():
    db = expose_active_card(migrate_db(copy.deepcopy(DEFAULT_STATE)))

    # Admin creates a second card, then switches between cards.
    db["cards"]["consulting"] = create_card_from_state("consulting", "咨询顾问名片")
    db["activeCardId"] = "consulting"
    db = expose_active_card(db)
    assert_true(db["activeCardId"] == "consulting", "active card switch failed")
    assert_true(len(db["cardList"]) >= 2, "card list missing second card")

    # Upload-like knowledge should be retrievable.
    db["files"].append(
        {
            "name": "业务资料.txt",
            "chunks": ["我们服务招商加盟客户，重点回答费用、城市保护、加盟案例和落地周期。"],
            "status": "ready",
        }
    )
    sources = retrieve_sources(db, "有没有招商加盟案例和费用说明？")
    assert_true(any("业务资料" in item["title"] for item in sources), "uploaded asset not retrieved")

    # Client visit, question, intent scoring.
    lead = hydrate_lead(db, "验收客户｜微信")
    lead["source"] = "wechat"
    lead["visits"] += 1
    question = "你们怎么收费？有没有招商加盟案例？我想预约聊聊。"
    lead["messages"].append({"role": "user", "text": question, "time": "10:00"})
    intent = update_lead_intent(lead, question)
    assert_true("关注价格" in intent, "price intent not detected")
    assert_true("关注案例" in intent, "case intent not detected")
    assert_true(lead["score"] > 12, "lead score not increased")

    # Contact submission should be stored and keep a meaningful score.
    lead["contact"] = {
        "name": "验收客户",
        "phone": "13800000000",
        "need": "想了解报价和招商案例",
        "preferredTime": "本周五下午",
        "submittedAt": "2026-05-06T10:00:00",
    }
    lead["actions"].append({"action": "提交预约留资", "time": "10:05"})
    lead["tags"] = ["新访客", "微信", "已留资", "明确需求"]
    lead["score"] = max(lead["score"], 70)
    insight = update_lead_ai_insight(db, lead)
    assert_true(lead["contact"]["phone"] == "13800000000", "contact phone not stored")
    assert_true(lead["score"] >= 70, "contact lead score should not be downgraded")
    assert_true("probability" in insight, "insight missing probability")

    # CSV should include lead and contact-related tags.
    csv = build_leads_csv(db)
    assert_true("验收客户" in csv, "lead missing from csv")
    assert_true("已留资" in csv, "contact tag missing from csv")

    # Card isolation: default card should not contain consulting lead.
    db["activeCardId"] = "default"
    db = expose_active_card(db)
    assert_true("验收客户｜微信" not in db["leads"], "lead leaked into default card")

    # Body card switch helper should activate valid card.
    db = activate_card_from_body(db, {"cardId": "consulting"})
    assert_true(db["activeCardId"] == "consulting", "body card activation failed")

    print("acceptance test passed")


if __name__ == "__main__":
    main()
