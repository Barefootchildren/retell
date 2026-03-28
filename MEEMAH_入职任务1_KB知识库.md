# 入职任务 #1：为 MEEMAH 美马餐厅创建 Retell AI Voice Agent

**时间**：1 小时  
**完成后提交给组长检查**

---

## 餐厅信息

- **餐厅名称**：MEEMAH 美馬
- **菜系**：Chinese / Malaysian（中餐 + 马来西亚菜，这是这家店最大的特色）
- **地址**：Colonial Village Shopping Center, 9 Lincoln Highway 27, Edison, NJ 08820
- **电话**：(732) 906-2223 / (732) 548-0323
- **网站**：www.meemahnj.com
- **营业时间**：
  - 周一休息
  - 周二至周四：11:00 AM - 9:00 PM
  - 周五、周六：11:00 AM - 10:00 PM
  - 周日：12:00 Noon - 9:00 PM
- **Lunch Special**：周二至周六 11:30 AM - 3:30 PM（节假日除外），含汤（Wonton / Hot & Sour / Chicken Noodle / Egg Drop）或 Salad + 饭（Pork Fried Rice / Steamed White / Steamed Brown），共 30 道可选，价格 $9.25-$11.55
- **Catering**：菜单上写了 "We cater for all occasions"
- **辣度**：菜单上🌶标记的是辣菜，可以根据客人要求调整辣度
- **外卖为主**：菜单标题是 "Take-Out Menu"
- **Moo Shu 类菜品**：额外 pancakes 每张 30¢

菜单图片已附，请仔细阅读每一个分类和菜品。

---

## 你需要做什么

### 第一步：学习 Retell AI 的 Knowledge Base 功能

去 Retell AI 官方文档 https://docs.retellai.com 学习：
- 什么是 Knowledge Base
- 怎么在 Retell 后台创建和管理 KB
- KB 的内容是怎么被 AI Agent 在通话中调用的

同时阅读我们发给你的《MiaoJieAI 开发人员技术文档》第三章「知识库架构」，理解我们的 KB 设计原则。

### 第二步：为 MEEMAH 写 Knowledge Base

根据菜单图片和上面的餐厅信息，为 MEEMAH 写一份完整的 Knowledge Base。我们的 KB 分 6 个类目：

**1. menu_overview** — 这家店是什么风格的餐厅、有什么特色菜类型、有哪些菜系亮点。注意 MEEMAH 的特色是中餐和马来西亚菜的融合，菜单上有很多 Malaysian 特色菜（Satay、Kway Teow、Belacan 系列、Singapore Chow Mei Fun），还有铁板类（Sizzling Platter）和健康餐（Special Diet Menu）。不要写具体菜名和价格，只描述餐厅整体风格。

**2. operations** — 取餐方式、配送规则、支付方式、Lunch Special 的限制条件（时间、不含节假日）、某些菜品有 Small/Large 两种分量。不要写具体营业时间。

**3. safety_dietary** — 过敏原提醒（厨房用了虾酱 belacan/shrimp paste、花生 peanut sauce、贝类等）、素食选项（有大量 Vegetable/Tofu 菜品）、Special Diet Menu（无糖无盐无淀粉）、辣度可调。这个类目必须诚实，不能编造。

**4. location_facilities** — 餐厅在购物中心里（Colonial Village Shopping Center），通常有停车位。如果菜单上没提到的信息就不要编。

**5. ordering_reservations** — 电话点餐规则、Catering 可以做各种场合的大单、很多菜品有蛋白质选择（chicken/pork/beef/shrimp/vegetable）、Lunch Special 有 30 道可选。

**6. customer_service** — 什么时候 AI 应该转接给真人（比如客户投诉、Catering 大单咨询、客户要求找人），非顾客来电（招聘、供应商）怎么处理。

**重要原则**：
- 每条写 1 句简短的英文
- 只写政策和规则，不写具体菜名和价格（这些由数据库处理）
- 菜单上没有的信息不要编，列出来作为"需要跟商户确认的问题"

### 第三步：列出你的疑问

在 KB 文档最后，列出你在写 KB 过程中发现的、菜单上没有明确说明的信息。比如：
- 是否提供配送？配送范围多大？
- 是否接受信用卡 / 现金 / 移动支付？
- 是否有最低起送金额？
- 取餐大概要等多久？
- 是否接受预约堂食？

这些问题后续需要跟商户确认，你先列出来。

### 第四步：提交给组长

把写好的 KB 文档提交给组长检查。组长会核对内容是否准确、是否覆盖了 6 个类目、是否有编造信息。通过后，下一步任务是基于这个 KB 在 Retell 上创建 Agent 和设计 Conversation Flow。

---

*这个任务是你的第一个交付物。组长会根据你的 KB 质量来评估你对产品的理解程度。认真看菜单，写出来的东西要准确。*
