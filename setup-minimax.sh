#!/bin/zsh
set -e

cd "$(dirname "$0")"

if [ ! -f .env ]; then
  cp .env.example .env
fi

printf "请输入 MiniMax API Key（输入时不会显示）："
stty -echo
read MINIMAX_KEY
stty echo
printf "\n"
export MINIMAX_KEY

python3 - <<'PY'
from pathlib import Path
import os

env_path = Path(".env")
key = os.environ.get("MINIMAX_KEY", "").strip()
if not key:
    raise SystemExit("API Key 为空，已取消。")

lines = env_path.read_text(encoding="utf-8").splitlines()
updates = {
    "LLM_PROVIDER": "minimax",
    "LLM_BASE_URL": "https://api.minimaxi.com/v1",
    "LLM_API_KEY": key,
    "LLM_MODEL": "MiniMax-M2.7-highspeed",
    "LLM_TEMPERATURE": "0.35",
    "LLM_MAX_TOKENS": "700",
}

seen = set()
next_lines = []
for line in lines:
    if "=" not in line or line.strip().startswith("#"):
        next_lines.append(line)
        continue
    name = line.split("=", 1)[0].strip()
    if name in updates:
        next_lines.append(f"{name}={updates[name]}")
        seen.add(name)
    else:
        next_lines.append(line)

for name, value in updates.items():
    if name not in seen:
        next_lines.append(f"{name}={value}")

env_path.write_text("\n".join(next_lines) + "\n", encoding="utf-8")
print("MiniMax 配置已写入 .env")
PY

python3 test_minimax.py
