#!/bin/zsh
set -e

cd "$(dirname "$0")"

if command -v node >/dev/null 2>&1; then
  node server.js
elif [ -x /Applications/Codex.app/Contents/Resources/node ]; then
  /Applications/Codex.app/Contents/Resources/node server.js
else
  echo "没有找到 Node.js。请安装 Node.js，或用 Codex 自带 Node 路径启动。"
  exit 1
fi
