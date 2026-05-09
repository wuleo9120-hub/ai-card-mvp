#!/usr/bin/env zsh
set -euo pipefail

cd "$(dirname "$0")"

if [ ! -f .env ]; then
  cp .env.example .env
fi

echo "请输入 Coze Personal Access Token，输入时不会显示："
stty -echo
read COZE_PAT_VALUE
stty echo
echo

echo "请输入 Coze Bot ID："
read COZE_BOT_ID_VALUE

python3 - "$COZE_PAT_VALUE" "$COZE_BOT_ID_VALUE" <<'PY'
from pathlib import Path
import sys

env_path = Path(".env")
pat = sys.argv[1].strip()
bot_id = sys.argv[2].strip()

if not pat:
    raise SystemExit("COZE_PAT 不能为空")
if not bot_id:
    raise SystemExit("COZE_BOT_ID 不能为空")

updates = {
    "LLM_PROVIDER": "coze",
    "COZE_API_BASE": "https://api.coze.cn",
    "COZE_PAT": pat,
    "COZE_BOT_ID": bot_id,
    "LLM_MAX_TOKENS": "700",
}

lines = env_path.read_text(encoding="utf-8").splitlines() if env_path.exists() else []
seen = set()
next_lines = []
for line in lines:
    if "=" not in line or line.lstrip().startswith("#"):
        next_lines.append(line)
        continue
    key = line.split("=", 1)[0].strip()
    if key in updates:
        next_lines.append(f"{key}={updates[key]}")
        seen.add(key)
    else:
        next_lines.append(line)

if next_lines and next_lines[-1].strip():
    next_lines.append("")
for key, value in updates.items():
    if key not in seen:
        next_lines.append(f"{key}={value}")

env_path.write_text("\n".join(next_lines) + "\n", encoding="utf-8")
print(".env 已切换为 Coze 配置")
PY

python3 test_coze.py

echo
echo "配置完成。请重启服务："
echo "zsh start-python.sh"
