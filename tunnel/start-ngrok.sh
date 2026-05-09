#!/usr/bin/env zsh
set -euo pipefail

PORT="${1:-8788}"

if ! command -v ngrok >/dev/null 2>&1; then
  echo "未找到 ngrok。"
  echo
  echo "请先安装并登录 ngrok，然后再运行："
  echo "zsh tunnel/start-ngrok.sh $PORT"
  echo
  echo "ngrok 官方文档："
  echo "https://ngrok.com/docs/getting-started/"
  exit 1
fi

echo "正在把本地 $PORT 端口暴露为 HTTPS 地址。"
echo "把 ngrok 输出的 HTTPS Forwarding 地址填到 Coze 插件里。"
echo

ngrok http "$PORT"
