#!/usr/bin/env zsh
set -euo pipefail

TARGET_URL="${1:-http://127.0.0.1:8788}"

if ! command -v cloudflared >/dev/null 2>&1; then
  echo "未找到 cloudflared。"
  echo
  echo "请先安装 cloudflared，然后再运行："
  echo "zsh tunnel/start-cloudflare-tunnel.sh $TARGET_URL"
  echo
  echo "安装方式见 Cloudflare 官方文档："
  echo "https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/downloads/"
  exit 1
fi

echo "正在把本地服务暴露为临时 HTTPS 地址：$TARGET_URL"
echo "看到 https://xxx.trycloudflare.com 后，把它填到 Coze 插件里。"
echo

cloudflared tunnel --url "$TARGET_URL"
