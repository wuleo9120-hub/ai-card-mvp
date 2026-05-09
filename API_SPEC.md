# 正式版接口草案

这个原型目前在浏览器内模拟 AI 和数据存储。正式搭建时建议拆成前端、业务后端、AI 服务、向量知识库和文件存储。

## 核心数据对象

### ai_cards

- `id`: 名片 ID
- `owner_id`: 销售或企业用户 ID
- `name`: 姓名
- `title`: 职位/定位
- `summary`: 简介
- `share_slug`: 分享短链标识
- `created_at`
- `updated_at`

### assets

- `id`
- `card_id`
- `type`: pdf / ppt / video / text / image
- `file_url`
- `parsed_text`
- `embedding_status`: pending / ready / failed
- `created_at`

### visitors

- `id`
- `card_id`
- `source`: wechat / qrcode / link / campaign
- `display_name`: 可选，不能强依赖微信真实身份
- `first_seen_at`
- `last_seen_at`

### conversations

- `id`
- `visitor_id`
- `card_id`
- `question`
- `answer`
- `retrieved_sources`
- `intent_tags`
- `created_at`

### lead_scores

- `visitor_id`
- `score`
- `level`: low / medium / high
- `interest_tags`
- `summary`
- `next_action`
- `updated_at`

## 推荐接口

### POST /api/cards

创建或更新 AI 名片。

### POST /api/cards/:id/assets

上传资料。后端异步解析 PDF、PPT、视频字幕或文档文本，并写入向量库。

### POST /api/cards/:id/chat

客户提问。

请求：

```json
{
  "visitor_id": "visitor_123",
  "message": "你们怎么收费？"
}
```

响应：

```json
{
  "answer": "费用会根据资料量、页面定制和模型调用量评估...",
  "sources": ["项目介绍.pdf 第 3 页", "报价说明.docx"],
  "intent_tags": ["关注价格", "进入采购"],
  "lead_score_delta": 18
}
```

### POST /api/events

记录访问、点击、停留、加微信、预约等行为。

请求：

```json
{
  "visitor": "李总｜微信转发",
  "source": "wechat",
  "action": "页面访问"
}
```

### GET /api/cards/:id/leads

销售后台获取访客列表、意向评分和跟进建议。

本地 MVP 也提供：

### GET /api/leads.csv

导出线索 CSV，包括客户、意向分、来源、访问次数、关注点、提问数和最后活跃时间。

## AI 服务边界

第一版不建议让前端直接调用大模型。正确链路是：

1. 前端把客户问题发给业务后端。
2. 后端识别名片、访客和权限。
3. 后端从向量库检索相关资料片段。
4. 后端把资料片段、回答规则和客户问题发给大模型。
5. 后端保存问答、意图标签和评分结果。
6. 前端只展示最终回答。

## 回答控制规则

- 不承诺固定价格，除非资料库有明确报价。
- 不编造案例、客户名称、资质和交付结果。
- 对合同、法律、医疗、金融等敏感问题，引导人工沟通。
- 回答尽量短，优先给客户下一步行动。
- 每次回答都可以附带 2-3 个推荐追问，降低客户提问成本。
