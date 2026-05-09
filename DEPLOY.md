# 部署说明

这个 MVP 没有第三方 Python 依赖，可以直接用 `python server.py` 或 Docker 部署。

## 必要环境变量

```text
HOST=0.0.0.0
PORT=8787
DATA_DIR=/data
ADMIN_PASSWORD=请改成强密码
LLM_PROVIDER=minimax
LLM_API_STYLE=openai
LLM_BASE_URL=https://api.minimaxi.com/v1
LLM_API_KEY=你的 MiniMax API Key
LLM_MODEL=MiniMax-M2.7-highspeed
LLM_TEMPERATURE=0.35
LLM_MAX_TOKENS=700
```

## Docker 本地运行

```bash
docker build -t ai-card-mvp .
docker run --rm -p 8787:8787 \
  -e HOST=0.0.0.0 \
  -e ADMIN_PASSWORD=请改成强密码 \
  -e LLM_API_KEY=你的 MiniMax API Key \
  -v "$PWD/data:/data" \
  ai-card-mvp
```

打开：

```text
http://127.0.0.1:8787/?mode=admin
```

## Render 部署（不需要自有域名）

Render 会给 Web Service 自动分配 HTTPS 地址，例如：

```text
https://ai-card-mvp-xxxx.onrender.com
```

部署前先把项目推到 GitHub，然后在 Render 里选择：

```text
New + -> Blueprint -> 选择这个 GitHub 仓库
```

Render 会读取 `render.yaml`。创建时需要填写这些环境变量：

```text
ADMIN_PASSWORD=后台强密码
COZE_WEBHOOK_SECRET=给 Coze 插件回传用的密钥
LLM_API_KEY=你的 MiniMax API Key
```

部署完成后验证：

```text
https://你的服务名.onrender.com/api/health
https://你的服务名.onrender.com/?mode=admin
```

然后把 `coze/openapi.json` 里的：

```text
https://YOUR_DOMAIN_HERE
```

替换成 Render 给你的地址，再导入/配置到 Coze 插件。

注意：Render 免费服务的文件系统不是长期数据库，服务重启或重新部署后数据可能丢失。真实客户试用前建议升级持久化方案，例如 Render Disk、PostgreSQL 或外部数据库。

## 云服务器部署

以下以 Ubuntu 服务器为例。

```bash
cd /opt
git clone <你的仓库地址> ai-card-mvp
cd ai-card-mvp
cp .env.example .env
```

编辑 `.env`：

```text
HOST=0.0.0.0
PORT=8787
DATA_DIR=/opt/ai-card-mvp/data
ADMIN_PASSWORD=请改成强密码
LLM_BASE_URL=https://api.minimaxi.com/v1
LLM_API_KEY=你的 MiniMax API Key
```

启动：

```bash
python3 server.py
```

## systemd 后台运行

复制生产环境变量模板：

```bash
cp deploy/production.env.example .env
```

编辑 `.env` 后，安装服务：

```bash
sudo cp deploy/ai-card-mvp.service /etc/systemd/system/ai-card-mvp.service
sudo systemctl daemon-reload
sudo systemctl enable ai-card-mvp
sudo systemctl start ai-card-mvp
sudo systemctl status ai-card-mvp
```

查看日志：

```bash
sudo journalctl -u ai-card-mvp -f
```

## HTTPS 反向代理

推荐 Caddy，配置示例在 `deploy/Caddyfile`。把 `ai-card.example.com` 改成你的域名后：

```bash
sudo cp deploy/Caddyfile /etc/caddy/Caddyfile
sudo systemctl reload caddy
```

如果你用 Nginx，参考 `deploy/nginx.conf`。Nginx 本身不自动签 HTTPS 证书，建议配合 Certbot。

## 备份和回滚

当前 MVP 数据存储在 `DATA_DIR/db.json`，部署前、升级前都建议备份：

```bash
sh scripts/backup_data.sh
```

恢复时停止服务，替换 `data/db.json`，再重启：

```bash
sudo systemctl stop ai-card-mvp
cp backups/db-某个时间.json data/db.json
sudo systemctl start ai-card-mvp
```

## 重要提醒

- `.env` 不能提交到代码仓库。
- `ADMIN_PASSWORD=admin123` 只能本地测试，不能给真实客户试用。
- 当前数据存储在 `DATA_DIR/db.json`，适合 MVP；正式生产建议换 PostgreSQL。
- 客户分享链接使用 `mode=client`，后台使用 `mode=admin`。
- 正式对外试用必须启用 HTTPS。
