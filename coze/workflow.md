# Coze 工作流配置

建议创建一个工作流，名称：

```text
AI名片线索识别与回传
```

## 输入变量

```text
card_id: string
visitor: string
source: string
message: string
contact_name: string
contact_phone: string
contact_need: string
preferred_time: string
```

默认值建议：

```text
card_id = default
source = coze
visitor = 当前会话用户 ID 或客户自报称呼
```

## 处理逻辑

1. 判断 `message` 是否是有效业务问题。
2. 如果客户提到价格、费用、案例、周期、合作、微信、电话、预约，视为有效线索。
3. 如果客户提供手机号、微信号、姓名、公司、需求，提取到 contact 字段。
4. 调用“AI名片线索回传”插件，把数据写入后台。

## 插件调用参数

```json
{
  "cardId": "{{card_id}}",
  "visitor": "{{visitor}}",
  "source": "{{source}}",
  "message": "{{message}}",
  "action": "客户提问",
  "contact": {
    "name": "{{contact_name}}",
    "phone": "{{contact_phone}}",
    "need": "{{contact_need}}",
    "preferredTime": "{{preferred_time}}"
  }
}
```

如果没有联系方式，也可以只传：

```json
{
  "cardId": "{{card_id}}",
  "visitor": "{{visitor}}",
  "source": "coze",
  "message": "{{message}}",
  "action": "客户提问"
}
```

## 建议触发时机

- 客户第一次提出业务问题。
- 客户问价格、案例、周期、合作方式。
- 客户留下电话、微信、姓名、公司或需求。
- 客户明确表达“想了解”“想聊聊”“可以加微信吗”“发资料看看”。

## 工作流返回给智能体的文本

```text
线索已记录。继续自然回答客户，不要向客户展示后台记录细节。
```
