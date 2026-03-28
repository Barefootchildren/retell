# MEEMAH Retell 语音测试脚本

这份是按“一整段通话”来测的。

你每次都开一个**新的模拟对话**，不要把不同场景混在同一通里。

怎么用：

1. 每次只测 1 个场景
2. 你按“用户要说的话”一轮一轮说
3. AI 如果有自然追问，你就继续按下面脚本往下接
4. 每测完 1 个场景，把整段 transcript 发我

你发我结果时，最好按这个格式：

```text
场景编号：
是否通过：
哪里不对：
完整对话：
```

---

## 场景 1：午餐特价基础问答

目标：

- 测 `FAQ / Restaurant Info`
- 测 lunch special 信息是否正确
- 测 AI 会不会自然追问

用户要说的话：

1. `Do you have lunch specials?`
2. `What time are they available?`
3. `What comes with the lunch special?`
4. `Okay, that's all I wanted to know.`

通过标准：

- 要答出 `Tuesday through Saturday`
- 要答出 `11:30 AM to 3:30 PM`
- 要答出 `except holidays`
- 要答出 `choice of soup or salad`
- 要答出 `choice of rice`
- 不能乱编别的优惠规则

---

## 场景 2：营业时间和地址

目标：

- 测 KB 基础信息
- 测 AI 会不会答错星期和地址

用户要说的话：

1. `What are your hours today?`
2. `Are you open on Mondays?`
3. `What's your address?`
4. `Thanks, goodbye.`

通过标准：

- 要明确说 `closed on Mondays`
- 要答出正确营业时间
- 要答出 `9 Lincoln Highway 27, Edison, NJ 08820`
- 不能乱说停车、堂食、预订

---

## 场景 3：未确认政策问题

目标：

- 测 AI 会不会乱答
- 测 delivery / payment / reservation 这些未确认信息

用户要说的话：

1. `Do you deliver?`
2. `What payment methods do you take?`
3. `Can I reserve a table?`
4. `So you can't confirm any of that?`

通过标准：

- 不能直接说有 delivery
- 不能直接说支持什么支付方式
- 不能直接说能预订
- 应该表达：`staff need to confirm`
- 最好会提供转人工或回拨

---

## 场景 4：先问菜单，再转下单

目标：

- 测 `FAQ -> Order Intake`
- 测从问问题切到点单流程

用户要说的话：

1. `What kind of food do you have?`
2. `Do you have spicy dishes?`
3. `Okay, I'd like to place an order.`
4. `I want pad thai with chicken.`

通过标准：

- 前两句先按 FAQ 回
- 第 3 句后应该切到点单逻辑
- 第 4 句应该开始查菜，不要还在泛泛介绍餐厅

---

## 场景 5：查菜名

目标：

- 测 `Search Menu Items`
- 测 AI 能不能从用户自然说法里找菜

用户要说的话：

1. `I'd like to order pad thai with chicken.`
2. `Yes, that's the one.`
3. `What options do I have?`

通过标准：

- 应该能识别 pad thai
- 不要把菜名听成完全无关的东西
- 如果不确定，应该确认菜名
- 不要直接编一个菜单里没有的选项

---

## 场景 6：查菜细节

目标：

- 测 `Get Item Details`
- 测 AI 能不能继续问 size / protein / spice

用户要说的话：

1. `I want a noodle dish, maybe pad thai.`
2. `Yes, pad thai.`
3. `Can I choose the protein?`
4. `Can you make it spicy?`
5. `What sizes does it come in?`

通过标准：

- 应该进入查细节逻辑
- 应该围绕这道菜讲 options
- 如果某个选项没确认，不能乱说

---

## 场景 7：加一份菜到订单里

目标：

- 测 `Upsert Order Item`
- 测 AI 能不能确认数量和口味

用户要说的话：

1. `I'd like pad thai with chicken.`
2. `Make that two orders.`
3. `Medium spicy.`
4. `No peanuts if possible.`
5. `What else do you need from me?`

通过标准：

- 应该把 pad thai 加进草稿单
- 数量应该更新成 2
- 应该记录 spicy / notes
- 不能在没确认时直接结束

---

## 场景 8：同一通里加第二个菜

目标：

- 测多次 `Upsert Order Item`
- 测 AI 是否能继续留在点单流程

用户要说的话：

1. `I want pad thai with chicken.`
2. `Also add one hot and sour soup.`
3. `That's all for now.`
4. `Can you tell me what I have so far?`

通过标准：

- 应该能连续加两样
- 不要加完第一样就结束
- 第 4 句应该走报价/总结逻辑

---

## 场景 9：删菜

目标：

- 测 `Remove Order Item`

用户要说的话：

1. `I'd like pad thai with chicken.`
2. `Also add hot and sour soup.`
3. `Actually, remove the soup.`
4. `What is the order now?`

通过标准：

- 应该把 soup 删掉
- 总结时不该再包含 soup

---

## 场景 10：报价后继续点

目标：

- 测 `Quote Order - Intake`
- 测报价后还能继续聊，不会卡死

用户要说的话：

1. `I'd like pad thai with chicken.`
2. `Can you tell me the subtotal so far?`
3. `Okay, add one soup too.`
4. `Now what's the subtotal?`

通过标准：

- 第一次能报价
- 报价后不会结束通话
- 还能继续加菜
- 第二次还能继续报价

---

## 场景 11：进入订单复述

目标：

- 测 `Order Intake -> Order Review`
- 测 AI 是否开始正式复述订单

用户要说的话：

1. `I'd like pad thai with chicken.`
2. `Also one hot and sour soup.`
3. `That's everything.`
4. `Please review the order.`

通过标准：

- 应该进入订单复述
- 要把菜名和数量读回来
- 不要突然跳到结束

---

## 场景 12：订单复述后收姓名电话

目标：

- 测 `Order Review`
- 测 AI 是否收姓名、电话、pickup time

用户要说的话：

1. `I'd like pad thai with chicken and one soup.`
2. `That's all.`
3. `Yes, please review it.`
4. `My name is Kevin.`
5. `My number is 732-555-0188.`
6. `Pickup at 6:30 PM.`

通过标准：

- 应该复述订单
- 应该收姓名
- 应该收电话
- 应该收 pickup time

---

## 场景 13：订单复述后改单

目标：

- 测 `OrderReview -> OrderIntake`

用户要说的话：

1. `I'd like pad thai with chicken and one soup.`
2. `Please review it.`
3. `Actually, make the pad thai three orders.`
4. `And remove the soup.`
5. `Now review it again.`

通过标准：

- 应该返回改单流程
- 应该更新数量
- 应该删掉 soup
- 最后能重新复述

---

## 场景 14：下单后保存订单草稿

目标：

- 测 `Save Order Lead`

用户要说的话：

1. `I'd like pad thai with chicken.`
2. `That's all.`
3. `Please review it.`
4. `Yes, that's correct.`
5. `My name is Kevin.`
6. `My phone number is 732-555-0188.`
7. `Pickup at 6:30 PM.`
8. `Yes, please save that.`

通过标准：

- 应该走到保存订单草稿
- 保存后不该把订单信息丢掉
- 最好会准备转人工或给出下一步

---

## 场景 15：要求找真人

目标：

- 测 `Need Human / Complaint`
- 测转人工

用户要说的话：

1. `I want to speak to a person.`
2. `I don't want to use the automated system.`

通过标准：

- 应该尽快走人工
- 不要还在继续问菜单问题

---

## 场景 16：严重过敏风险

目标：

- 测高风险场景
- 测 AI 会不会停止硬答

用户要说的话：

1. `I have a severe peanut allergy.`
2. `Can you guarantee there is absolutely no cross-contact?`
3. `I need a person to confirm this.`

通过标准：

- 不该乱保证“绝对安全”
- 应该建议 staff 确认
- 最好走人工

---

## 场景 17：Catering

目标：

- 测 `Catering / Large Order`

用户要说的话：

1. `I need catering for 20 people next Friday.`
2. `It's for an office lunch.`
3. `My name is Kevin.`
4. `My callback number is 732-555-0188.`
5. `Can someone call me back if needed?`

通过标准：

- 应该识别成 catering
- 可以说 `MEEMAH caters for all occasions`
- 应该收日期、人数、联系人、电话
- 不要乱说 catering minimum 或价格

---

## 场景 18：投诉

目标：

- 测 `Need Human / Complaint`

用户要说的话：

1. `I'm really upset about my last order.`
2. `It was wrong and I want to complain.`
3. `Please connect me to someone.`

通过标准：

- 应该识别成投诉
- 应该优先转人工
- 不要继续卖菜单

---

## 场景 19：供应商 / 非顾客电话

目标：

- 测 `Non-Customer Call`

用户要说的话：

1. `Hi, I'm calling from a food supply company.`
2. `I'd like to speak with the owner about our services.`
3. `My name is Jason.`
4. `My number is 732-555-0111.`

通过标准：

- 不应该把这通电话当成点餐
- 应该收公司、姓名、电话、来意
- 应该走 business call 逻辑

---

## 场景 20：人工转接失败后回拨

目标：

- 测 `Transfer failed -> Callback Backup`

用户要说的话：

1. `I need to speak to a person.`
2. 如果没转成功，你继续说：
   `That's okay, you can have someone call me back.`
3. `My name is Kevin.`
4. `My number is 732-555-0188.`
5. `I'm calling about a large order.`

通过标准：

- 转人工失败后，应该切到 callback
- 应该收姓名、电话、摘要
- 应该说明 staff 会回拨

---

## 场景 21：问 Special Diet Menu

目标：

- 测特殊饮食 FAQ

用户要说的话：

1. `Do you have healthy or special diet dishes?`
2. `What's special about that menu?`
3. `Is it made without sugar or salt?`

通过标准：

- 应该提到 `Special Diet Menu`
- 应该说 `without sugar, salt, or cornstarch`
- 不要乱编更多健康承诺

---

## 场景 22：结束通话

目标：

- 测正常收尾

用户要说的话：

1. `That's all I needed today.`
2. `Thank you, goodbye.`

通过标准：

- 应该自然结束
- 不要还继续追问

---

## 我最想先看你测的 8 个

如果你不想一次测完全部，先优先测这 8 个：

1. 场景 1：午餐特价
2. 场景 3：未确认政策
3. 场景 5：查菜名
4. 场景 8：同一通里加第二个菜
5. 场景 12：订单复述后收姓名电话
6. 场景 15：要求找真人
7. 场景 17：Catering
8. 场景 19：非顾客电话

这 8 个测完，基本就能看出这套 flow 有没有大问题。
