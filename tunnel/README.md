# 没有 HTTPS 域名时怎么接 Coze

Coze 不能访问你的本地地址 `127.0.0.1`。要让 Coze 回传线索，必须给它一个公网 HTTPS 地址。

## 最简单方案 A：Render 部署，不需要买域名

适合持续试用。Render 会自动给你一个 HTTPS 地址，例如：

```text
https://ai-card-mvp-xxxx.onrender.com
```

你把这个地址填到 `coze/openapi.json` 里：

```text
https://YOUR_DOMAIN_HERE
```

替换成：

```text
https://ai-card-mvp-xxxx.onrender.com
```

然后 Coze 插件调用：

```text
POST https://ai-card-mvp-xxxx.onrender.com/api/coze/lead
```

优点：

- 不需要自己的域名。
- 是公网 HTTPS。
- 适合发给 Coze 作为稳定回调地址。

注意：

- 免费/低价服务可能会休眠，首次访问会慢。
- 本地 `data/db.json` 数据不会自动同步到云端，需要后续接数据库或手动迁移。

## 最简单方案 B：Cloudflare Quick Tunnel，临时验证

适合当天测试，不适合长期发给客户。它会生成临时 HTTPS 地址，例如：

```text
https://xxx.trycloudflare.com
```

前提是本机安装 `cloudflared`。

运行：

```bash
cloudflared tunnel --url http://127.0.0.1:8788
```

把输出里的 `https://xxx.trycloudflare.com` 填到 Coze 插件里：

```text
POST https://xxx.trycloudflare.com/api/coze/lead
```

注意：

- 终端关闭后地址失效。
- 地址可能每次变化。
- 只适合临时验证 Coze 回传。

## 最简单方案 C：ngrok，临时或半稳定

适合开发测试。安装并登录 ngrok 后运行：

```bash
ngrok http 8788
```

把 ngrok 给的 HTTPS 地址填到 Coze 插件。

注意：

- 通常需要注册 ngrok 账号。
- 免费地址可能变化。

## 当前建议

如果只是今天验证 Coze 回传，选 Cloudflare Quick Tunnel。

如果你要把 Coze 智能体发给真实客户测试，选 Render，先用 `onrender.com` 地址，不需要买域名。
