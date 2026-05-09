#!/usr/bin/env zsh
set -euo pipefail

BASE_URL="${1:-http://127.0.0.1:8788}"
SECRET="${COZE_WEBHOOK_SECRET:-}"

HEADERS=(-H "Content-Type: application/json")
if [ -n "$SECRET" ]; then
  HEADERS+=(-H "X-Coze-Secret: $SECRET")
fi

curl -s -X POST "$BASE_URL/api/coze/lead" \
  "${HEADERS[@]}" \
  -d '{
    "cardId": "default",
    "visitor": "Coze脚本测试客户",
    "source": "coze",
    "message": "我想了解价格、案例和上线周期",
    "action": "客户提问",
    "contact": {
      "name": "Coze脚本测试客户",
      "phone": "wx-coze-test",
      "need": "想了解 AI 名片方案",
      "preferredTime": "明天下午"
    }
  }'

echo
