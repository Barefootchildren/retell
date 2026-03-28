# Retell 可视化界面补 KB 指南

更新时间：2026-03-28  
用途：这份文档是给当前这套 MEEMAH 中英双语 agent 在 Retell 可视化界面里补 KB 用的。重点不是讲原理，而是告诉你“哪里必须补，哪里别补”。

## 1. 先说结论

这三个 agent 里：

- `Router Agent`：**不要挂 KB**
- `English Agent`：**必须挂 KB**
- `Chinese Agent`：**必须挂 KB**

如果你在可视化界面里**只找到一个地方能挂 KB**，那最优先做法就是：

- 给英文 agent 挂全局 KB
- 给中文 agent 挂全局 KB
- router 不挂

这已经够用了。

## 2. 现在这份 KB 适合挂到哪里

当前现成 KB 文件是：

- [meemah_retell_kb.md](C:/Users/Administrator/Desktop/retell/retell_implementation/kb/meemah_retell_kb.md)

这份 KB 的内容本质上是：

- 餐厅基础信息
- 营业时间
- 地址电话
- lunch special 规则
- 过敏和 special diet 提醒
- catering 说明
- 哪些政策是“未确认，必须交给人工”

所以它适合回答的是：

- FAQ
- 店铺信息
- 政策边界
- 人工转接规则

它**不适合**当菜单真相源来用。

也就是说：

- 菜名
- 价格
- 配料
- protein choice
- size options
- spice options

这些还是应该优先走菜单工具，不要靠 KB。

## 3. Router Agent 怎么补

对应文件：

- [meemah_router_blueprint.json](C:/Users/Administrator/Desktop/retell/agent_json/meemah_router_blueprint.json)

结论：

- **不要补 KB**

原因：

- router 的职责只是分语言
- 它不该回答餐厅信息
- 它不该回答菜单问题
- 它应该越短越好

所以：

- `Router Agent` 全局不挂 KB
- router 里的任何 node 也不挂 KB

## 4. English Agent 怎么补

对应文件：

- [meemah_en_basic_blueprint.json](C:/Users/Administrator/Desktop/retell/agent_json/meemah_en_basic_blueprint.json)

### 4.1 必须补

先给 **English Agent 全局挂同一个 KB**。

这是最重要的。

原因：

- 它的 `global_prompt` 已经明确写了：
  - restaurant facts / policies / hours / location / lunch specials 这类要靠 KB
- 不挂全局 KB，FAQ 和政策边界这块就会发虚

所以最少要做的是：

- 给英文 agent 的全局设置挂上 `meemah_retell_kb.md` 对应的 KB

### 4.2 建议补

如果可视化界面支持**按节点单独挂 KB**，建议把**同一个 KB**再挂到这些 conversation 节点：

1. `Welcome / Intent Capture`
2. `FAQ / Restaurant Info`
3. `Catering / Large Order`
4. `Need Human / Complaint`

这样做的好处：

- `Welcome / Intent Capture`
  - 开场路由时更容易稳住“FAQ / order / catering / policy issue”的判断
- `FAQ / Restaurant Info`
  - 这是最典型的 KB 节点，必须吃餐厅事实
- `Catering / Large Order`
  - 这里经常会碰到“catering 规则、是否支持、要不要人工确认”
- `Need Human / Complaint`
  - 这里最需要知道哪些内容是 KB 已确认、哪些一定要交人工

### 4.3 不建议补

这些地方**不要补 KB**，或者说没必要补：

- `Order Intake`
- `Order Review`
- `Callback Backup`
- `Continue Order`
- 所有 function 节点：
  - `Normalize Menu Request`
  - `Search Menu Items`
  - `Get Item Details`
  - `Upsert Order Item`
  - `Remove Order Item`
  - `Quote Order`
  - `Normalize Order Confirmation`
  - `Save Order Lead`
  - `Normalize Callback Details`
  - `Save Callback Request`

原因很简单：

- 下单流程里的“菜名、价格、明细”应该靠菜单工具
- callback / save 这类节点不是靠 KB 干活
- normalize 也不是 KB 节点

## 5. Chinese Agent 怎么补

对应文件：

- [meemah_zh_basic_blueprint.json](C:/Users/Administrator/Desktop/retell/agent_json/meemah_zh_basic_blueprint.json)

### 5.1 必须补

先给 **Chinese Agent 全局挂同一个 KB**。

这是最重要的。

虽然当前 KB 文本本身是英文，但这对现在这套 agent 来说仍然可以先用：

- 中文 agent 的输出语言是中文
- KB 提供的是“确认过的事实”
- 模型可以基于英文事实用中文回答

所以当前阶段：

- **英文 agent 和中文 agent 可以先挂同一个 KB**

后面如果你觉得中文 FAQ 表达不够顺，再考虑单独做中文版 KB，不是现在的硬阻塞。

### 5.2 建议补

如果可视化界面支持按节点单独挂 KB，建议把**同一个 KB**再挂到这些中文 conversation 节点：

1. `Welcome / Intent Capture`
2. `FAQ / Restaurant Info`
3. `Catering / Large Order`
4. `Need Human / Complaint`
5. `Non-Customer Call`

为什么中文比英文多写了一个 `Non-Customer Call`：

- 中文来电里也可能会问门店电话、地址、营业时间，或者混着问业务身份
- 这个节点挂同一个 KB 不会有坏处

### 5.3 不建议补

这些地方也不建议挂 KB：

- `Order Intake`
- `Order Review`
- `Callback Backup`
- `Continue Order`
- `Switch To English`
- 所有 function 节点：
  - `Normalize Menu Request`
  - `Search Menu Items`
  - `Get Item Details`
  - `Upsert Order Item`
  - `Remove Order Item`
  - `Quote Order`
  - `Normalize Order Confirmation`
  - `Save Order Lead`
  - `Normalize Callback Details`
  - `Save Callback Request`

原因和英文一样：

- 菜单信息走工具
- callback 和 save 不是 KB 场景
- normalize 不是 KB 场景

## 6. 最省事的补法

如果你现在只想先把东西跑起来，不想在 UI 上一堆节点慢慢点，最省事的做法是：

1. `Router Agent`：不挂 KB
2. `English Agent`：只挂全局 KB
3. `Chinese Agent`：只挂全局 KB

这就是最小可用版。

## 7. 更稳一点的补法

如果你愿意多点几下，建议这样补：

### 7.1 English Agent

- 全局 KB：挂
- `Welcome / Intent Capture`：挂
- `FAQ / Restaurant Info`：挂
- `Catering / Large Order`：挂
- `Need Human / Complaint`：挂

### 7.2 Chinese Agent

- 全局 KB：挂
- `Welcome / Intent Capture`：挂
- `FAQ / Restaurant Info`：挂
- `Catering / Large Order`：挂
- `Need Human / Complaint`：挂
- `Non-Customer Call`：挂

### 7.3 Router Agent

- 不挂

## 8. 你在 UI 里如果只看到一个 “Knowledge Base” 入口怎么办

那就按这个优先级：

1. 先挂 agent 全局 KB
2. 先别折腾 node 级 KB

因为对你现在这套来说：

- 全局 KB 比 node 级 KB 更重要
- node 级 KB 是锦上添花，不是第一阻塞

## 9. 不要往 KB 里塞什么

后面你维护 KB 的时候，也别把所有菜单细节都塞进去。

不建议往这份 KB 里硬塞：

- 菜单价格明细
- 菜品完整配料表
- 所有 protein / size / spice 选项
- 容易变化的菜单 availability

这些应该继续以菜单工具为准。

KB 里更适合放：

- 店铺基础事实
- 营业时间
- 地址电话
- lunch special 规则
- 已确认的 policy
- 哪些 policy 没确认，必须人工处理
- catering 的高层说明
- 过敏和 special diet 的保守规则

## 10. 一句话执行版

现在你在可视化界面里这样做就行：

- router：不挂 KB
- english：先挂全局 KB
- chinese：先挂全局 KB

如果你还有精力，再把英文的 `FAQ / Restaurant Info`、中文的 `FAQ / Restaurant Info` 和 catering / human 节点也挂上同一个 KB。
