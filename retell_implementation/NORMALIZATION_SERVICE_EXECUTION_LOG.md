# normalize_user_utterance 执行记录

更新时间：2026-03-28  
用途：这份文档是给后续 Codex 接着做时看的，不是给业务或客户看的。

## 0. 最近一次关键调整

在 2026-03-28，这个服务的默认 LLM provider 已经从“偏 OpenAI”改成了“默认 Doubao”。

当前默认值：

- `NORMALIZATION_PROVIDER = doubao`
- `NORMALIZATION_MODEL = doubao-seed-1-8-251228`
- `NORMALIZATION_BASE_URL = https://operator.las.cn-beijing.volces.com/api/v1`

这样做的原因：

- 用户当前想先优先试 Doubao
- 这边有测试额度，能先验证效果
- 代码现在已经支持 provider 切换，不是写死一条 OpenAI 路径

当前 API key 读取优先级：

- Doubao:
  - `NORMALIZATION_API_KEY`
  - `ARK_API_KEY`
  - `DOUBAO_API_KEY`
  - `OPENAI_API_KEY`
- OpenAI:
  - `NORMALIZATION_API_KEY`
  - `OPENAI_API_KEY`

补充说明：

- 这次只完成了“代码默认值和调用兼容性”切换
- 还没有在当前环境里用真实 Doubao key 跑 live LLM 请求
- 所以现在可以说“默认已经切到 Doubao”，但还不能说“Doubao 线上效果已验证”

## 1. 这次实际完成了什么

这轮已经把 `normalize_user_utterance` 的第一版可运行实现落下来了，不再只是方案。

已经完成的内容：

- 新增独立服务：
  - `retell_implementation/scripts/normalization_server.py`
- 新增系统 prompt：
  - `retell_implementation/prompts/normalize_user_utterance_system.txt`
- 抽出菜单匹配共享模块：
  - `retell_implementation/scripts/menu_match_helpers.py`
- 把旧菜单工具服务改成复用共享模块：
  - `retell_implementation/scripts/mock_tools_server.py`
- 新增固定回归样例：
  - `retell_implementation/fixtures/normalization_cases.json`
- 新增 smoke test 脚本：
  - `retell_implementation/scripts/normalization_smoke_test.py`
- 新增运行日志目录：
  - `retell_implementation/runtime/normalization_logs/`

## 2. 服务现在能做什么

当前服务提供两个接口：

- `GET /health`
- `POST /normalize-user-utterance`

当前实现已经覆盖这几层：

- 兼容直接请求和 Retell `args + call` 这种 envelope
- 规则预处理
- 菜单候选召回
- 菜名 alias 和模糊匹配复用
- 电话提取
- 取餐时间提取
- 数量提取
- 过敏备注提取
- 姓名初步提取
- 保守型确认判断
- 模型调用失败时的保守降级
- 日志落盘

一句话说：

- 就算没有模型 key，这个服务也能先靠 heuristics 跑起来
- 配上模型 key 后，会在现有规则和候选之上再加一层结构化整理

## 3. 现在的行为边界

这版服务是“能跑、能接、能保守处理”的第一版，不是最终极版。

现在已经明确做到的：

- 菜单搜索前可以先产出 `menu_query`
- 订单确认前可以先整理电话/时间/过敏信息
- callback 保存前可以先整理姓名/电话/摘要
- 高风险字段默认偏保守，宁可确认，不会自信乱改

现在还没做的：

- 没接真实公网 URL 到 Retell JSON
- 没改创建脚本去自动带上 normalization 服务 URL
- 没跑真实线上通话
- 没在当前环境里验证真实 LLM 路径

## 4. 为什么这次没回填真实 URL

原因很简单：

- 现在本地服务已经能跑
- 但 Retell 云端调用需要一个公网可访问地址
- 当前没有给出正式部署域名或 tunnel 地址

所以这次故意没有把 agent JSON 里的：

- `__CORRECTION_SERVICE_BASE_URL__/normalize-user-utterance`

直接替换成假地址，也没有替换成 `localhost`。

原因是：

- `localhost` 对 Retell 云端没意义
- 填错一个“看起来像真的”地址只会误导后续实施

后续正确做法是：

1. 先把服务部署或隧道暴露出去
2. 拿到真实 URL
3. 再把中英文 agent JSON 和创建脚本一起回填

## 5. 当前服务默认配置

默认环境变量：

- `NORMALIZATION_PROVIDER`
- `NORMALIZATION_API_KEY`
- `ARK_API_KEY`
- `DOUBAO_API_KEY`
- `OPENAI_API_KEY`
- `OPENAI_BASE_URL`
- `NORMALIZATION_BASE_URL`
- `NORMALIZATION_MODEL`
- `NORMALIZATION_HOST`
- `NORMALIZATION_PORT`
- `NORMALIZATION_LOG_LEVEL`
- `NORMALIZATION_OPENAI_TIMEOUT_SECONDS`

默认值：

- `NORMALIZATION_PROVIDER = doubao`
- `NORMALIZATION_MODEL = doubao-seed-1-8-251228`
- `NORMALIZATION_BASE_URL = https://operator.las.cn-beijing.volces.com/api/v1`
- `NORMALIZATION_HOST = 127.0.0.1`
- `NORMALIZATION_PORT = 8788`

当前行为说明：

- 如果没有对应 provider 的 API key，服务仍然可用
- 这时会走 heuristic + menu candidates + 保守降级
- 如果有对应 provider 的 key，才会额外调用模型做结构化整理

## 6. 这次本地做过的验证

### 6.1 语法和导入检查

已通过 `py_compile`：

- `retell_implementation/scripts/normalization_server.py`
- `retell_implementation/scripts/menu_match_helpers.py`
- `retell_implementation/scripts/mock_tools_server.py`
- `retell_implementation/scripts/normalization_smoke_test.py`

### 6.2 fixture 校验

已跑 `normalization_smoke_test.py` 的 fixture-only 模式：

- `17` 个 case 全通过

### 6.3 本地 HTTP smoke

已本地启动 `normalization_server.py`，并实际用 smoke test 打过：

- direct JSON envelope
- Retell 风格 envelope

两种模式都通过，HTTP 都是 `200`。

### 6.35 provider 切换后的健康检查

在 2026-03-28，已额外验证：

- `/health` 已明确返回：
  - `provider = doubao`
  - `model = doubao-seed-1-8-251228`
  - `base_url = https://operator.las.cn-beijing.volces.com/api/v1`

这说明默认 provider 切换已经真正落到代码里了，不只是文档修改。

### 6.4 人工抽检过的代表样例

本地人工看过的返回方向是对的：

- 中文菜单误听：
  - `我要一个 pet thai，不要花生`
  - 返回 `menu_query = Pad Thai`
  - 返回 `allergy_notes = no peanuts / peanut allergy`
  - 返回 `needs_confirmation = true`
- 中文订单确认：
  - `我电话是 732 906 2223，六点半来拿`
  - 能提取 `phone = 7329062223`
  - 能提取 `pickup_time = 6:30`
  - 仍保持确认优先
- 英文 callback：
  - `This is John from delivery, call me back`
  - 人名已经收紧成 `John`
  - 没把整句都吞进 `customer_name`

## 7. 这次做过的关键实现取舍

### 7.1 为什么单独起一个服务

没有把 normalize 逻辑直接塞进 `mock_tools_server.py`。

原因：

- 职责更清楚
- 更好单独调试
- 后面换模型或扩展更方便

### 7.2 为什么先做 heuristic 再接模型

不是为了省事，而是为了稳。

这样做的好处：

- 没 key 也能跑
- 模型超时也能保守返回
- 菜单候选不会完全靠模型瞎猜

### 7.3 为什么高风险字段继续确认优先

这个服务不是“真相机器”。

所以：

- 电话
- 取餐时间
- 姓名
- 过敏备注

这些字段现在仍然默认偏保守，只要不够稳，就继续确认。

## 8. 后续最应该继续做的事

优先级按这个顺序来：

1. 给服务接上真实模型 key，验证 LLM 路径  
2. 部署或开 tunnel，拿到真实公网 URL  
3. 把真实 URL 回填进中英文 agent JSON  
4. 同步更新 `create_meemah_retell_agent.mjs`，不要只改导出 JSON  
5. 跑真实电话样本，记录错误 transcript 和 normalize 结果  
6. 按真实电话样本继续补：
   - callback 摘要
   - 英文/中文姓名提取
   - 时间表达解析
   - 过敏备注提取
   - 菜单 query 清洗

## 9. 后续 Codex 接手时先看哪里

建议按这个顺序看：

1. `retell_implementation/NORMALIZATION_SERVICE_PLAN.md`
2. `retell_implementation/NORMALIZATION_SERVICE_EXECUTION_LOG.md`
3. `retell_implementation/scripts/normalization_server.py`
4. `retell_implementation/scripts/menu_match_helpers.py`
5. `retell_implementation/fixtures/normalization_cases.json`
6. `retell_implementation/scripts/normalization_smoke_test.py`

## 10. 一句话总结

这次已经把“Retell 侧只有工具占位”推进到了“本地有一版真实可跑的 normalization 服务”。  
下一步不是从零开始，而是把这版服务接上真实模型和真实公网地址，再用真实通话样本继续打磨效果。
## 11. 2026-03-28 Doubao 401 fix

- Root cause observed in local runtime log:
  - the normalization service did call the external LLM path
  - but Doubao returned `401 Unauthorized`
- Code fix applied in `scripts/normalization_server.py`:
  - `doubao` default base URL is now `https://ark.cn-beijing.volces.com/api/v3`
  - added explicit `doubao_las` mode for the previous LAS endpoint
  - `doubao` no longer falls back to `OPENAI_API_KEY`
  - `/health` now reports `api_key_source` and a clearer provider mode
  - `doubao` runtime model can use `ARK_ENDPOINT_ID` or `NORMALIZATION_ARK_ENDPOINT_ID`
- Intended operational effect:
  - make the default path align better with Ark trial quotas
  - avoid accidental use of the wrong key against Doubao
  - make 401 diagnosis visible without reading code
