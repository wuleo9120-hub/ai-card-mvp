# AI 销售名片 MVP

这是一个无依赖的本地 MVP，用来验证“AI 名片 / AI 销售分身”的核心闭环。

## 当前能力

- 客户侧 AI 名片页面
- 快捷问题和自由问答
- 基于本地知识库的模拟 AI 回答
- 访客提问、点击预约、点击加微信的行为记录
- 分享链接访客识别，例如 `?visitor=李总&source=wechat`
- 线索意向评分、关注点标签、跟进建议
- AI 成交洞察：成交概率、意向标签、总结、跟进建议、风险提示
- 多 AI 名片：本地创建、切换，并通过分享链接 `card` 参数隔离线索
- 客户留资/预约表单：姓名、电话/微信、需求描述、期望沟通时间
- 线索 CSV 导出
- 资料配置和文件上传解析
- 支持 TXT、MD、CSV、JSON、DOCX、PPTX、XLSX；PDF 先做轻量文本兜底解析
- 本地 Python / Node.js 后端 API
- 数据持久化到 `data/db.json`
- 正式版 API 边界草案，见 `API_SPEC.md`

## 打开方式

推荐用 Python 启动，本机 macOS 通常自带：

```bash
zsh start-python.sh
```

然后打开：

```text
http://127.0.0.1:8787
```

后台视图：

```text
http://127.0.0.1:8787/?mode=admin
```

默认后台密码是 `.env` 里的 `ADMIN_PASSWORD`，本地默认值为：

```text
admin123
```

真实试用前请改掉这个密码。

客户视图：

```text
http://127.0.0.1:8787/?mode=client&card=default&visitor=李总｜微信转发&source=wechat
```

测试不同客户来源：

```text
http://127.0.0.1:8787/?mode=client&card=default&visitor=李总｜微信转发&source=wechat
```

也可以直接用浏览器打开 `index.html`，页面会退回本地演示模式。

如果你已经安装了 Node.js，也可以用 Node 版本启动：

```bash
zsh start.sh
```

基础验证：

```bash
PYTHONPYCACHEPREFIX=/tmp/python-cache python3 -m py_compile server.py smoke_test_py.py
python3 smoke_test_py.py
```

Node 版本验证：

```bash
/Applications/Codex.app/Contents/Resources/node --check app.js
/Applications/Codex.app/Contents/Resources/node --check server.js
/Applications/Codex.app/Contents/Resources/node smoke-test.js
```

## 后续接入真实 AI API

第一步替换 `server.py` 里的 `generate_ai_reply(db, question, sources)`，或替换 `server.js` 里的 `generateAiReply(db, question, sources)`：

1. 把用户问题和名片知识库发送到后端 API。
2. 后端做权限校验、敏感词控制和 RAG 检索。
3. 调用大模型生成回答。
4. 返回答案、引用资料、意图标签和推荐跟进动作。

正式版本建议把客户数据、聊天记录和资料向量库放在服务端，不放在浏览器本地。

Python 版本已支持 MiniMax-M2.7-highspeed。复制 `.env.example` 为 `.env`，填入：

```text
LLM_PROVIDER=minimax
LLM_BASE_URL=https://api.minimax.io/v1
LLM_API_KEY=
LLM_MODEL=MiniMax-M2.7-highspeed
```

中国区接口可把 `LLM_BASE_URL` 改成 `https://api.minimaxi.com/v1`。

不填时会继续使用本地规则回答，方便先演示和验证流程。

也可以用脚本安全输入 Key 并立即测试：

```bash
zsh setup-minimax.sh
```

单独测试 MiniMax 是否连通：

```bash
python3 test_minimax.py
```

如果你希望用 Coze / 扣子来管理智能体和知识库，也可以把 Coze 作为“名片分身大脑”，当前应用继续负责客户访问页、留资、访客追踪和销售洞察。在 `.env` 中改成：

```text
LLM_PROVIDER=coze
COZE_API_BASE=https://api.coze.cn
COZE_PAT=你的 Coze Personal Access Token
COZE_BOT_ID=你的 Bot ID
LLM_MAX_TOKENS=700
```

离线检查 Coze 接入代码：

```bash
python3 test_coze.py
```

也可以用脚本输入 Coze Token 和 Bot ID，并自动更新 `.env`：

```bash
zsh setup-coze.sh
```

真实连通后，打开客户链接提问即可走 Coze。后台健康检查会显示当前 provider、endpoint 和 Bot ID：

```text
http://127.0.0.1:8787/api/health
```

查看当前模型配置是否被后端读到：

```text
http://127.0.0.1:8787/api/health
```

如果 `test_minimax.py` 返回 `MiniMax HTTP 401` 和 `authorized_error`，通常表示当前 `LLM_API_KEY` 不是 MiniMax 开放平台的“接口密钥”、密钥属于其他账号/区域、密钥未启用，或复制了错误字段。MiniMax 官方文档要求在请求头中使用 `Authorization: Bearer <token>`，密钥可在账户管理的接口密钥/API Keys 中查看。

## 建议技术路线

- 前台入口：如果优先用 Coze 验证，客户收到的是 Coze 发布链接，不是本地地址。
- 后台入口：本应用负责销售后台、线索记录、成交洞察和资料管理。
- 产品化前端：H5 / 小程序，后续可内嵌 Coze ChatSDK 或直接调用 Coze API。
- 后端：任意熟悉的 Web 框架，负责用户、名片、访客、聊天和事件记录。
- AI：第一版可用 Coze 智能体 + 知识库 + 工作流，或直接用大模型 API + RAG 检索。
- 向量库：先用托管数据库的向量能力或轻量向量服务。
- 文件存储：对象存储保存 PDF、PPT、视频和头像。

Coze 作为前台分享入口的方案见 `COZE_FRONTEND_PLAN.md`，可复制到 Coze 的配置包在 `coze/` 目录。

如果还没有 HTTPS 域名，先看 `tunnel/README.md`。短期可用 Cloudflare Quick Tunnel 或 ngrok 临时测试，持续试用建议直接部署到 Render 获取 `onrender.com` HTTPS 地址。

## 部署

部署到云服务器或 Docker 的说明见 `DEPLOY.md`。

生产部署辅助文件在 `deploy/`，数据备份脚本在 `scripts/backup_data.sh`。

正式发给客户前，先按 `LAUNCH_CHECKLIST.md` 做一遍检查。
