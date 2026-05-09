# Render 部署步骤

## 1. 准备 GitHub 仓库

这个目录已经有 `render.yaml` 和 `Dockerfile`，Render 可以直接部署。

如果还没有 GitHub 仓库：

```bash
git init
git add .
git commit -m "Prepare AI card MVP for Render"
git branch -M main
git remote add origin https://github.com/你的账号/ai-card-mvp.git
git push -u origin main
```

## 2. 在 Render 创建服务

打开：

```text
https://dashboard.render.com
```

选择：

```text
New + -> Blueprint
```

连接你的 GitHub 仓库，Render 会自动读取 `render.yaml`。

## 3. 填写环境变量

Render 创建 Blueprint 时会要求填写 `sync: false` 的变量：

```text
ADMIN_PASSWORD=后台强密码
COZE_WEBHOOK_SECRET=给 Coze 插件回传用的密钥
LLM_API_KEY=MiniMax API Key
```

## 4. 验证部署

部署完成后，Render 会给一个 HTTPS 地址：

```text
https://ai-card-mvp-xxxx.onrender.com
```

打开：

```text
https://ai-card-mvp-xxxx.onrender.com/api/health
https://ai-card-mvp-xxxx.onrender.com/?mode=admin
```

## 5. 配置 Coze

把 `coze/openapi.json` 中的：

```text
https://YOUR_DOMAIN_HERE
```

替换成 Render 地址：

```text
https://ai-card-mvp-xxxx.onrender.com
```

Coze 插件请求头配置：

```text
X-Coze-Secret: 你的 COZE_WEBHOOK_SECRET
```

插件接口：

```text
POST https://ai-card-mvp-xxxx.onrender.com/api/coze/lead
```

## 6. 测试回传

```bash
COZE_WEBHOOK_SECRET=你的密钥 zsh coze/test_callback.sh https://ai-card-mvp-xxxx.onrender.com
```

后台查看：

```text
https://ai-card-mvp-xxxx.onrender.com/?mode=admin
```
