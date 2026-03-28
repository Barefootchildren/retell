# MCP 方向的 AI 二次校正落地备忘

用途：这份文档不是给业务阅读的，而是给后续 Codex 继续实施时直接接手用的。

更新时间：2026-03-27

## 1. 目标

在不推翻现有 Retell 通话架构的前提下，增加一层“AI 二次校正”，缓解下面这类问题：

- 用户自由表达很多，靠关键词表扛不住
- transcript 有轻微到中度错误
- 菜名、FAQ、改单、投诉、转人工等场景混在一起时，系统理解不稳

这套方案的定位不是“替换 Retell 底层 ASR”，而是：

`Retell transcript -> 外部 AI 校正/结构化 -> 再进入现有业务工具和 flow`

## 2. 当前仓库现状

### 2.1 现有关键文件

- [`C:\Users\Administrator\Desktop\retell\Conversation Flow Agent.json`](C:\Users\Administrator\Desktop\retell\Conversation%20Flow%20Agent.json)
  当前导出的 agent。可看到现在在线配置里用了 `boosted_keywords` 和 `stt_mode: "accurate"`。

- [`C:\Users\Administrator\Desktop\retell\retell_implementation\scripts\create_meemah_retell_agent.mjs`](C:\Users\Administrator\Desktop\retell\retell_implementation\scripts\create_meemah_retell_agent.mjs)
  当前创建 KB / flow / agent 的主脚本。后续任何正式落地都优先从这里接，而不是只改控制台。

- [`C:\Users\Administrator\Desktop\retell\retell_implementation\config\meemah_flow_blueprint.json`](C:\Users\Administrator\Desktop\retell\retell_implementation\config\meemah_flow_blueprint.json)
  flow 蓝图。后续如果要增加新的 tool / MCP 调用，核心改动入口在这里。

- [`C:\Users\Administrator\Desktop\retell\retell_implementation\scripts\mock_tools_server.py`](C:\Users\Administrator\Desktop\retell\retell_implementation\scripts\mock_tools_server.py)
  当前菜单搜索、订单草稿、callback 的 mock 工具服务。后续如果先不独立起一个新服务，也可以临时把 AI 二次校正接口加在这里。

- [`C:\Users\Administrator\Desktop\retell\retell_implementation\config\meemah_boosted_keywords.json`](C:\Users\Administrator\Desktop\retell\retell_implementation\config\meemah_boosted_keywords.json)
  当前关键词增强表。保留，但不要再把它当唯一方案。

### 2.2 已确认的边界

按 2026-03-27 时点核查的 Retell 文档和本地 SDK：

- MCP / Custom Function / Custom LLM WebSocket 都是“文字出来以后再处理”
- 它们不是直接替换底层 STT 的入口
- 底层 STT 入口仍然是 `stt_mode / custom_stt_config`
- 当前本地 SDK 里，custom STT provider 主要是 `deepgram | azure`

因此，MCP 方向能解决的是“二次理解与二次校正”，不是彻底更换 Retell 的耳朵。

## 3. 总体实施策略

后续 Codex 实施时，按下面优先级走，不要一上来大改全链路。

### 优先级 1

先做“最小可用 AI 校正层”，接在订单和 FAQ 入口前。

目标：

- 尽量少改现有 flow
- 尽快拿到真实电话测试数据
- 先验证是否明显改善理解效果

### 优先级 2

把 AI 校正结果接入更多节点。

范围：

- order intake
- faq / restaurant info
- callback backup
- need human / complaint

### 优先级 3

如果二次校正后仍然体感差，再继续叠加：

- `custom + deepgram`
- 可能的降噪参数
- 更重的实时链路方案

## 4. 推荐的接入方式

### 4.1 首选判断

如果到实施当天，Retell 的 Conversation Flow API 对 MCP node 的创建与更新支持清楚、稳定、文档明确：

- 优先走 MCP

如果 MCP node 的 API 形态仍不够清楚，或者当前脚本层接入成本高：

- 先用 Custom Function 做同等能力
- 保持输入输出协议不变
- 后面再平移到 MCP

原因：

- 这份方案的核心是“AI 校正层”
- MCP 只是承载方式
- 不要为了 MCP 形式本身拖慢验证

### 4.2 对未来 Codex 的要求

实施前必须重新在线核一下 Retell 最新文档，因为这类平台能力变化快。重点复核：

1. MCP node 在 conversation flow API 里的真实 payload 结构
2. MCP server 的认证、工具发现、参数传递方式
3. flow 中如何读取 MCP tool 的返回值并注入后续节点

如果文档和这份备忘冲突，以实施当天的官方文档为准。

## 5. 推荐做成的能力

目标不是只纠菜名，而是做一个通用的“用户话术理解器”。

建议工具名：

- `normalize_user_utterance`

建议职责：

- 清理轻微错误 transcript
- 判断当前意图
- 抽取结构化字段
- 给出置信度
- 标记哪些信息必须复述确认

不要让这个工具直接做：

- 最终下单
- 最终保存 callback
- 最终决定是否跳过确认

它只负责“理解”，不负责“拍板”。

## 6. 推荐输入输出协议

### 6.1 输入建议

```json
{
  "raw_user_text": "i want the pet thai no peanuts maybe a soup too",
  "recent_transcript": [
    {
      "speaker": "agent",
      "text": "What would you like to order?"
    },
    {
      "speaker": "user",
      "text": "i want the pet thai no peanuts maybe a soup too"
    }
  ],
  "current_node": "order_intake",
  "current_goal": "understand the caller's latest request before menu lookup or order update",
  "restaurant_context": {
    "name": "MEEMAH",
    "city": "Edison, NJ"
  },
  "current_order_summary": "",
  "relevant_menu_summary": [
    "Pad Thai",
    "Tom Yum Seafood Mei Fun Soup",
    "Hot and Sour Soup"
  ]
}
```

### 6.2 输出建议

```json
{
  "normalized_text": "I'd like one pad thai, no peanuts, and maybe one soup.",
  "intent": "order_food",
  "entities": {
    "items": [
      {
        "item_name": "Pad Thai",
        "quantity": 1,
        "notes": [
          "no peanuts"
        ]
      },
      {
        "item_name": "Soup",
        "quantity": 1
      }
    ]
  },
  "confidence": 0.78,
  "needs_confirmation": true,
  "confirmation_targets": [
    "second_item_ambiguity",
    "allergy_related_note"
  ],
  "assistant_guidance": "Confirm the soup type before adding it. Repeat the peanut restriction back to the caller."
}
```

### 6.3 强约束

输出里必须保留：

- `normalized_text`
- `intent`
- `confidence`
- `needs_confirmation`

如果 LLM 不确定，也必须返回结构化的“不确定”，而不是胡乱猜一个高置信结果。

## 7. 高风险字段规则

未来 Codex 实施时，这些字段一律不能让 AI 直接替代确认：

- customer name
- phone number
- pickup time
- address
- quantity
- allergy details
- complaint summary if it affects handoff

规则：

- AI 可以提取
- AI 可以建议
- 但 flow 必须复述确认后再进入保存 / 下单 / callback

## 8. 建议的 Prompt 目标

后续如果要给 MCP tool 背后接一个 LLM，prompt 不要写成“帮我纠错”，而要写成“电话客服场景下的保守型标准化器”。

建议要求模型：

- 优先保留用户原意，不要脑补
- 不确定时明确说不确定
- 只在轻微误转写时做纠偏
- 对过敏、数量、时间、电话等敏感字段保持保守
- 输出固定 JSON
- 不要直接下最终业务结论

## 9. Repo 里的推荐落地点

### 9.1 第一阶段最小改法

优先不新建复杂基础设施，先在现有服务上加一个新接口。

建议入口：

- 在 [`C:\Users\Administrator\Desktop\retell\retell_implementation\scripts\mock_tools_server.py`](C:\Users\Administrator\Desktop\retell\retell_implementation\scripts\mock_tools_server.py) 里新增一个 HTTP endpoint

候选路径：

- `/normalize-user-utterance`

优点：

- 快速验证
- 和现有 mock tool server 一起跑
- 容易先打通 end-to-end

缺点：

- 后期如果 MCP server 独立化，可能还要拆一次

### 9.2 第二阶段更稳的改法

如果第一阶段有效，再拆成独立服务。

建议新文件：

- `retell_implementation/scripts/normalization_server.py`
  或
- `retell_implementation/scripts/normalization_mcp_server.py`

职责只做一件事：

- 接 transcript
- 调 LLM
- 回结构化结果

不要把菜单搜索、订单存储、callback 保存都混到一个服务里。

## 10. Flow 层改造建议

### 10.1 最先接入的节点

优先级：

1. order intake
2. faq / restaurant info
3. callback backup

原因：

- 这里用户自由表达最多
- 这里最容易被“轻微误识别 + 理解不稳”放大

### 10.2 推荐接法

不要要求所有节点每轮都调校正工具。

建议只在这些触发条件下调用：

- 用户说了一段自由表达，且下一步要做菜单搜索
- 用户一句话里包含多个信息块
- 当前识别文本里明显有不自然短语
- 命中低置信或匹配失败
- 进入 FAQ / handoff 前需要先判断意图

### 10.3 输出变量建议

后续如果接到 flow 里，建议把这些结果挂成 response variables 或动态变量：

- `normalized_user_text`
- `normalized_intent`
- `normalized_confidence`
- `normalized_needs_confirmation`
- `normalized_assistant_guidance`

之后菜单搜索应优先用：

- `normalized_user_text`

而不是直接用原 transcript。

## 11. 和现有菜单工具的关系

当前菜单搜索逻辑在 [`C:\Users\Administrator\Desktop\retell\retell_implementation\scripts\mock_tools_server.py`](C:\Users\Administrator\Desktop\retell\retell_implementation\scripts\mock_tools_server.py)。

未来实施时，不建议第一步就重写菜单匹配算法。

更稳的顺序是：

1. 先加 AI 校正层
2. 让菜单搜索吃“校正后的文本”
3. 再看还剩多少误命中
4. 只有在误命中仍明显时，再增强搜索逻辑

## 12. 验收标准

后续 Codex 实施后，至少要用下面几类样本回归：

- 标准点单
- 菜名轻微听错
- 菜名完全没说标准
- FAQ 问法很口语
- 一句话同时包含两个 item
- 带过敏备注
- 改单
- 投诉 / 找人
- 电话号码确认
- pickup time 确认

验收时重点看：

- 是否比原来更少误判意图
- 是否比原来更少误匹配菜名
- 是否减少“听不懂就乱答”
- 高风险字段是否仍然会复述确认

## 13. 不要做的事

后续实施时，避免这些坑：

- 不要让 AI 在低置信时直接改掉电话号码
- 不要让 AI 自动决定订单已确认
- 不要把“normalized_text”直接当成绝对真相
- 不要先重构整个 flow，再去验证 AI 校正有没有用
- 不要把 MCP 接入本身当目标，核心目标是提升真实电话效果

## 14. 推荐实施顺序

后续 Codex 接手时，建议按这个顺序干：

1. 重新核实施当天的 Retell MCP / tool 文档
2. 决定先用 MCP 还是先用 custom function 承载
3. 实现 `normalize_user_utterance` 最小接口
4. 先接 order intake
5. 跑真实电话脚本
6. 评估是否继续接 FAQ / callback
7. 若仍不够，再叠加 `custom + deepgram`

## 15. 当前状态

当前只记录方案，不动业务代码。

未来如果继续实施，这份文档应被当作：

- repo 内的实施 handoff
- AI 校正层的设计基线
- 后续 Codex 的起步入口
