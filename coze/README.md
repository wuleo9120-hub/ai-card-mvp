# Coze 配置包

这个目录里的文件用于把 AI 名片前台搭到 Coze 上。

## 文件说明

- `agent_prompt.md`：复制到 Coze 智能体的人设/提示词。
- `workflow.md`：复制到 Coze 工作流配置说明。
- `openapi.json`：用于创建 Coze 插件/工具的接口定义。
- `test_callback.sh`：测试 Coze 回传接口是否能写入销售后台。

## 使用步骤

1. 先把本应用部署到公网 HTTPS 域名，例如：

```text
https://card.yourdomain.com
```

2. 设置后台环境变量：

```text
COZE_WEBHOOK_SECRET=一串你自己设置的密钥
```

3. 打开 `openapi.json`，把：

```text
https://YOUR_DOMAIN_HERE
```

替换为你的真实后台域名。

4. 在 Coze 中创建插件/工具，接口地址使用：

```text
POST https://你的域名/api/coze/lead
```

5. 在 Coze 插件请求头中配置：

```text
X-Coze-Secret: 你的 COZE_WEBHOOK_SECRET
```

6. 在 Coze 智能体中复制 `agent_prompt.md` 的提示词。

7. 在 Coze 工作流中参考 `workflow.md`，让客户提问或留资时调用插件。

8. 发布 Coze 智能体，把 Coze 生成的分享链接发给客户。

## 本地测试

本地只能验证接口，不能作为正式 Coze 回调地址：

```bash
zsh coze/test_callback.sh http://127.0.0.1:8788
```

正式环境测试：

```bash
COZE_WEBHOOK_SECRET=你的密钥 zsh coze/test_callback.sh https://你的域名
```
