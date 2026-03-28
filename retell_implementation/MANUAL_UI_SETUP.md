# MEEMAH Retell 可视化手工搭建说明

如果你后面重开了 `cloudflared`，公网地址变了，就把下面所有函数 URL 一起换成新的地址。

你现在先用这个地址：

```text
https://three-packard-expects-turtle.trycloudflare.com
```

## 1. 先建 Knowledge Base

1. 左边点 `Knowledge Base`
2. 点 `Create`
3. Name 填：

```text
MEEMAH KB
```

4. 内容框里，粘贴这个文件的全文：

[meemah_retell_kb.md](C:\Users\Administrator\Desktop\retell\retell_implementation\kb\meemah_retell_kb.md)

5. 点保存

## 2. 新建 Agent

1. 左边点 `Agents`
2. 右上点 `Create an Agent`
3. 选 `Conversation Flow`
4. Agent 名字填：

```text
MEEMAH Front Desk Agent
```

## 3. 先配右边 Global Settings

### 3.1 Voice & Language

- Language 选：

```text
English
```

- Voice 选：

```text
Cimo
```

### 3.2 Execution Mode

- 选：

```text
Rigid Mode
```

### 3.3 Model

- 选：

```text
GPT 4.1
```

### 3.4 Global Prompt

把右边 Global Prompt 那个大框里原来的内容全删掉，换成下面这段：

```text
You are MEEMAH's front desk voice agent for a Chinese and Malaysian take-out restaurant in Edison, New Jersey. Use only the knowledge base and menu data. Do not guess or invent details. If something is not confirmed, say staff need to confirm it. Default to pickup unless the caller asks about delivery, and do not promise delivery. For complaints, urgent allergy issues, catering requests, large orders, requests to speak with a person, or non-customer calls, route to a human or collect a callback. Keep responses short, clear, and natural for a phone call. If taking an order, collect the item, quantity, relevant options, spice level, and special notes. Always confirm the order summary before ending or handing off.
```

### 3.5 挂 Knowledge Base

1. 在右边找到 Knowledge Base 那块
2. 挂上：

```text
MEEMAH KB
```

3. 如果页面里有检索参数，就填：

- Top K / Chunks：

```text
3
```

- Similarity Threshold / Filter Score：

```text
0.6
```

## 4. 先改结束节点

如果画布里已经有结束节点，就直接改它。

### End Call 这个节点这样填

- 节点名字填：

```text
End Call
```

- 节点模式选：

```text
Static Sentence
```

- `Static Sentence` 那个大框里填：

```text
Thanks for calling MEEMAH. Goodbye.
```

## 5. 建主流程的 5 个普通节点

### 5.1 Welcome / Intent Capture

如果画布里已经有欢迎节点，就直接改它。

- 节点名字填：

```text
Welcome / Intent Capture
```

- 节点模式选：

```text
Static Sentence
```

- `Static Sentence` 那个大框里填：

```text
Thank you for calling MEEMAH. I can help with menu questions, orders, catering, or connect you to staff. What can I help you with today?
```

- 右边 `Node Knowledge Base` 点 `Add`
- 挂上：

```text
MEEMAH KB
```

- 如果这个节点下面有模板自带的旧 transition，先删掉

### 5.2 FAQ / Restaurant Info

新建一个 `Conversation` 节点，然后这样填：

- 节点名字填：

```text
FAQ / Restaurant Info
```

- 节点模式选：

```text
Prompt
```

- `Prompt` 那个大框里填：

```text
Answer restaurant and menu-rule questions using the KB only. You may answer cuisine style, business hours, location, lunch special rules, spicy guidance, special diet guidance, and confirmed menu facts. If the caller asks about delivery, payment methods, reservations, wait time, parking, substitutions, or any policy not confirmed in the KB, say staff need to confirm it and offer staff help.
```

- 右边 `Node Knowledge Base` 点 `Add`
- 挂上：

```text
MEEMAH KB
```

### 5.3 Order Intake

新建一个 `Conversation` 节点，然后这样填：

- 节点名字填：

```text
Order Intake
```

- 节点模式选：

```text
Prompt
```

- `Prompt` 那个大框里填：

```text
Take the order step by step. Use the tools to search the menu, inspect item details, add items, remove items, and quote the draft. Collect item name, quantity, relevant size or protein choice, spice level if relevant, and any special notes. Default to pickup. Do not promise delivery, payment, or final fulfillment policies that are not confirmed. Once the caller is ready, move to order review.
```

- 这个节点先不要挂 KB
- 这个节点后面会连出去到函数节点

### 5.4 Order Review

新建一个 `Conversation` 节点，然后这样填：

- 节点名字填：

```text
Order Review
```

- 节点模式选：

```text
Prompt
```

- `Prompt` 那个大框里填：

```text
Read the order back clearly. Use the quote tool so the summary is accurate. Confirm each item, quantity, size, protein choice, modifier, and special note. Then collect the customer's name, callback phone number, and pickup time preference. After confirmation, save the order lead and then try to connect the caller to staff. If transfer cannot be completed, collect a callback instead.
```

### 5.5 Callback Backup

新建一个 `Conversation` 节点，然后这样填：

- 节点名字填：

```text
Callback Backup
```

- 节点模式选：

```text
Prompt
```

- `Prompt` 那个大框里填：

```text
Collect the minimum information for a staff callback. Ask for the caller's name, phone number, and a short summary of what they need. Save the callback request. Tell the caller staff will return the call as soon as possible.
```

## 6. 再建 3 个特殊节点

### 6.1 Catering / Large Order

新建一个 `Conversation` 节点，然后这样填：

- 节点名字填：

```text
Catering / Large Order
```

- 节点模式选：

```text
Prompt
```

- `Prompt` 那个大框里填：

```text
Handle catering and large-order calls. You may say MEEMAH caters for all occasions. Collect the event date, estimated headcount, contact name, callback number, and a short summary of what is needed. Do not invent catering minimums, pricing, or policies that are not confirmed. After you have the basics, try to connect to staff. If transfer fails, save a callback request.
```

- 右边 `Node Knowledge Base` 点 `Add`
- 挂上：

```text
MEEMAH KB
```

### 6.2 Need Human / Complaint

新建一个 `Conversation` 节点，然后这样填：

- 节点名字填：

```text
Need Human / Complaint
```

- 节点模式选：

```text
Prompt
```

- `Prompt` 那个大框里填：

```text
Handle staff handoff situations such as complaints, urgent allergy issues, explicit requests to speak with a person, or questions about policies that are not confirmed in the KB. Keep the tone calm, short, and helpful. Transfer to staff when possible. If transfer fails, collect a callback.
```

- 右边 `Node Knowledge Base` 点 `Add`
- 挂上：

```text
MEEMAH KB
```

- 打开 `Global Node`
- `Global condition` 那个框里填：

```text
The caller has a complaint, is upset, asks to speak with staff, raises an urgent allergy or safety issue, asks about delivery, payment, reservations, minimum order, pickup wait time, parking, substitutions, or any policy not confirmed in the KB.
```

### 6.3 Non-Customer Call

新建一个 `Conversation` 节点，然后这样填：

- 节点名字填：

```text
Non-Customer Call
```

- 节点模式选：

```text
Prompt
```

- `Prompt` 那个大框里填：

```text
Handle vendor, recruiting, sales, press, and partnership calls. Collect the company name, caller name, callback number, and reason for the call. Offer staff transfer if appropriate, otherwise save a callback request. Do not treat this as a food order.
```

- 打开 `Global Node`
- `Global condition` 那个框里填：

```text
The caller is a recruiter, vendor, sales caller, service provider, business partner, press contact, or another non-customer business caller.
```

## 7. 先连普通节点之间的线

记住这个死规则：

- 条件写在哪个节点下面，就表示从哪个节点出发
- 线要从这条 transition 右边的小圆点拖出去
- 拖到目标节点左边的小圆点

### 7.1 Welcome / Intent Capture 下面加 4 条 transition

在 `Welcome / Intent Capture` 下面点 `Transition` 右边的 `+`，每次都选 `Prompt`。

第 1 条填：

```text
The caller wants to place, change, or review a food order.
```

这条线连到：

```text
Order Intake
```

第 2 条填：

```text
The caller mainly wants restaurant information, menu guidance, business hours, location, lunch special rules, or dietary guidance.
```

这条线连到：

```text
FAQ / Restaurant Info
```

第 3 条填：

```text
The caller is asking about catering or a large order for a group or event.
```

这条线连到：

```text
Catering / Large Order
```

第 4 条填：

```text
The caller does not need anything else and the conversation is complete.
```

这条线连到：

```text
End Call
```

### 7.2 FAQ / Restaurant Info 下面加 3 条 transition

第 1 条填：

```text
The caller now wants to place or change an order.
```

连到：

```text
Order Intake
```

第 2 条填：

```text
The caller wants a different type of help and should return to the main routing conversation.
```

连到：

```text
Welcome / Intent Capture
```

第 3 条填：

```text
The caller's questions have been answered and the conversation is complete.
```

连到：

```text
End Call
```

### 7.3 Order Intake 下面先加 3 条基础 transition

第 1 条填：

```text
The caller is ready to hear the order back and confirm it.
```

连到：

```text
Order Review
```

第 2 条填：

```text
The caller wants a different type of help and should return to the main routing conversation.
```

连到：

```text
Welcome / Intent Capture
```

第 3 条填：

```text
The caller no longer wants to continue and the conversation is complete.
```

连到：

```text
End Call
```

### 7.4 Order Review 下面加 3 条 transition

第 1 条填：

```text
The caller wants to add, remove, or change items in the order.
```

连到：

```text
Order Intake
```

第 2 条填：

```text
The transfer could not be completed or the caller prefers a callback instead.
```

连到：

```text
Callback Backup
```

第 3 条填：

```text
The order lead has been saved and the caller no longer needs anything else.
```

连到：

```text
End Call
```

### 7.5 Callback Backup 下面加 1 条 transition

填：

```text
The callback request has been saved and confirmed to the caller.
```

连到：

```text
End Call
```

### 7.6 Catering / Large Order 下面加 2 条 transition

第 1 条填：

```text
The transfer could not be completed or the caller prefers a callback instead.
```

连到：

```text
Callback Backup
```

第 2 条填：

```text
The caller's catering or large-order request has been handed off or saved and the conversation is complete.
```

连到：

```text
End Call
```

### 7.7 Need Human / Complaint 下面加 2 条 transition

第 1 条填：

```text
The transfer could not be completed or the caller prefers a callback instead.
```

连到：

```text
Callback Backup
```

第 2 条填：

```text
The request has been handed off or saved and the conversation is complete.
```

连到：

```text
End Call
```

### 7.8 Non-Customer Call 下面加 2 条 transition

第 1 条填：

```text
The transfer could not be completed or callback is the better path.
```

连到：

```text
Callback Backup
```

第 2 条填：

```text
The business call details have been captured and the conversation is complete.
```

连到：

```text
End Call
```

## 8. 建函数节点

你这个网页版本里，一个函数就是一个单独的 `Function` 节点。

所以这一步不是挂到右边面板里，是左边点 `Function`，然后在画布上放一个函数节点，一个一个填。

### 8.1 Search Menu Items

新建一个 `Function` 节点，然后这样填：

- 节点标题填：

```text
Search Menu Items
```

- Type 选：

```text
Custom Function
```

- Name 填：

```text
search_menu_items
```

- Method 选：

```text
POST
```

- URL 填：

```text
https://three-packard-expects-turtle.trycloudflare.com/search-menu-items
```

- Description 填：

```text
Search the MEEMAH menu by the caller's wording and return likely matches, sections, and price previews.
```

- Parameters 那个大框里填：

```json
{
  "type": "object",
  "properties": {
    "query": {
      "type": "string",
      "description": "The caller's words for the dish, ingredient, or menu category."
    },
    "category": {
      "type": "string",
      "description": "Optional menu section filter."
    }
  },
  "required": ["query"]
}
```

### 8.2 Get Item Details

新建一个 `Function` 节点，然后这样填：

- 节点标题填：

```text
Get Item Details
```

- Type 选：

```text
Custom Function
```

- Name 填：

```text
get_item_details
```

- Method 选：

```text
POST
```

- URL 填：

```text
https://three-packard-expects-turtle.trycloudflare.com/get-item-details
```

- Description 填：

```text
Get structured details for a single menu item, including option hints and notes.
```

- Parameters 那个大框里填：

```json
{
  "type": "object",
  "properties": {
    "item_id": {
      "type": "string",
      "description": "The internal menu item id returned from menu search."
    }
  },
  "required": ["item_id"]
}
```

### 8.3 Upsert Order Item

新建一个 `Function` 节点，然后这样填：

- 节点标题填：

```text
Upsert Order Item
```

- Type 选：

```text
Custom Function
```

- Name 填：

```text
upsert_order_item
```

- Method 选：

```text
POST
```

- URL 填：

```text
https://three-packard-expects-turtle.trycloudflare.com/upsert-order-item
```

- Description 填：

```text
Create or update the current pickup order draft by adding an item with quantity and options.
```

- Parameters 那个大框里填：

```json
{
  "type": "object",
  "properties": {
    "order_session_id": { "type": "string" },
    "item_id": { "type": "string" },
    "quantity": { "type": "integer" },
    "size": { "type": "string" },
    "protein": { "type": "string" },
    "modifiers": {
      "type": "array",
      "items": { "type": "string" }
    },
    "spice_level": { "type": "string" },
    "notes": { "type": "string" }
  },
  "required": ["item_id", "quantity"]
}
```

### 8.4 Remove Order Item

新建一个 `Function` 节点，然后这样填：

- 节点标题填：

```text
Remove Order Item
```

- Type 选：

```text
Custom Function
```

- Name 填：

```text
remove_order_item
```

- Method 选：

```text
POST
```

- URL 填：

```text
https://three-packard-expects-turtle.trycloudflare.com/remove-order-item
```

- Description 填：

```text
Remove a line item from the current order draft.
```

- Parameters 那个大框里填：

```json
{
  "type": "object",
  "properties": {
    "order_session_id": { "type": "string" },
    "line_id": { "type": "string" }
  },
  "required": ["order_session_id", "line_id"]
}
```

### 8.5 Quote Order - Intake

新建一个 `Function` 节点，然后这样填：

- 节点标题填：

```text
Quote Order - Intake
```

- Type 选：

```text
Custom Function
```

- Name 填：

```text
quote_order
```

- Method 选：

```text
POST
```

- URL 填：

```text
https://three-packard-expects-turtle.trycloudflare.com/quote-order
```

- Description 填：

```text
Return the current order summary and subtotal for the active order session.
```

- Parameters 那个大框里填：

```json
{
  "type": "object",
  "properties": {
    "order_session_id": { "type": "string" },
    "order_type": { "type": "string" }
  },
  "required": ["order_session_id"]
}
```

再复制一个一模一样的函数节点，只改节点标题：

### 8.5B Quote Order - Review

- 节点标题填：

```text
Quote Order - Review
```

- 其它所有字段都和 `Quote Order - Intake` 完全一样

### 8.6 Save Order Lead

新建一个 `Function` 节点，然后这样填：

- 节点标题填：

```text
Save Order Lead
```

- Type 选：

```text
Custom Function
```

- Name 填：

```text
save_order_lead
```

- Method 选：

```text
POST
```

- URL 填：

```text
https://three-packard-expects-turtle.trycloudflare.com/save-order-lead
```

- Description 填：

```text
Save the confirmed order draft for staff follow-up when there is no live POS integration.
```

- Parameters 那个大框里填：

```json
{
  "type": "object",
  "properties": {
    "customer_name": { "type": "string" },
    "phone": { "type": "string" },
    "order_summary": { "type": "string" },
    "pickup_time": { "type": "string" },
    "special_notes": { "type": "string" }
  },
  "required": ["customer_name", "phone", "order_summary"]
}
```

### 8.7 Save Callback Request

新建一个 `Function` 节点，然后这样填：

- 节点标题填：

```text
Save Callback Request
```

- Type 选：

```text
Custom Function
```

- Name 填：

```text
save_callback_request
```

- Method 选：

```text
POST
```

- URL 填：

```text
https://three-packard-expects-turtle.trycloudflare.com/save-callback-request
```

- Description 填：

```text
Save a callback request for staff when transfer fails or the caller prefers a callback.
```

- Parameters 那个大框里填：

```json
{
  "type": "object",
  "properties": {
    "reason": { "type": "string" },
    "customer_name": { "type": "string" },
    "phone": { "type": "string" },
    "summary": { "type": "string" }
  },
  "required": ["reason", "customer_name", "phone", "summary"]
}
```

### 8.8 Transfer To Staff

这个不是普通 Custom Function。这个要用左边的 `Call Transfer` 节点。

新建一个 `Call Transfer` 节点，然后这样填：

- 节点标题填：

```text
transfer_to_staff
```

- 你这个 UI 版本里，没有单独的 `Description` 输入框，也没有单独的 `Name` 输入框。
- 所以这里直接把节点标题写成：

```text
transfer_to_staff
```

- `Transfer to` 填真实转接号码，格式像这样：

```text
+17329062223
```

- `How should the AI handle the transfer?` 选：

```text
Warm Transfer
```

- `On-hold Music` 选：

```text
Ringtone
```

- `Transfer Ring Duration` 拖到：

```text
20s
```

- `Navigate IVR`：

```text
Off
```

- `Is there any internal queue or hold system before an agent answers?` 这里先选：

```text
No
```

- 如果你选了 `No`，下面就不会出现 `Wait Time for Agent Answer`
- 所以这种情况，不用再找这个秒数设置

- `Whisper Debrief Message`：

```text
On
```

- `Handoff Message` 模式选：

```text
Prompt
```

- `Handoff Message` 下面那个大框里填：

```text
Briefly tell the staff member who is calling, the callback number, and the reason for the handoff or order summary if available.
```

- 如果你后面把 `Is there any internal queue or hold system before an agent answers?` 改成 `Yes`
- 那时候才会出现 `Wait Time for Agent Answer`
- 现在你按 `No` 走，就不用管这个字段

- `Three-Way Debrief Message`：

```text
Off
```

- `Displayed Caller ID` 先选：

```text
Retell Agent's Number
```

- 这一段最重要的结论就 3 个：
  - 没有 `Description` 输入框就不用填
  - 没有单独 `Human Detection` 开关，就按 `During Agent Connection` 这块来配
  - `Whisper Debrief Message` 就是你要找的 private handoff / whisper 开关

## 9. 先接最小可跑版

你先别一口气全接完，先把最小版跑通。

### 9.1 新建 Continue Order 节点

新建一个 `Conversation` 节点，然后这样填：

- 节点名字填：

```text
Continue Order
```

- 节点模式选：

```text
Prompt
```

- `Prompt` 那个大框里填：

```text
Continue helping the caller with the order based on the function result. If the menu item was found, confirm the item and ask for quantity or options. If it was not found, ask the caller to rephrase or choose another item.
```

- 如果这个节点下面自动出现一条占位 transition，比如：

```text
Describe the transition condition
```

- 先把它删掉
- `Continue Order` 这个节点现在先可以没有任何 transition

### 9.2 从 Order Intake 连到 Search Menu Items

在 `Order Intake` 下面再加 1 条 transition，填：

```text
The caller asks for a dish, menu item, category, or wants to search the menu.
```

然后把这条线连到：

```text
Search Menu Items
```

注意：

- 这句条件要写在 `Order Intake` 下面
- 不能写在 `Search Menu Items` 里面

### 9.3 从 Search Menu Items 连到 Continue Order

`Search Menu Items` 节点下面一般会有默认出口或者 `Else`

把它连到：

```text
Continue Order
```

## 10. 后面再继续补函数线

最小版跑通以后，再按下面补：

先记住一个规则：

- 同一个函数节点如果需要回到不同地方，不要共用一个节点
- 因为一个函数节点只有一个 `Else`
- 所以像 `Quote Order` 这种，一边要回 `Continue Order`，一边要回 `Order Review`
- 就必须拆成两个函数节点

### 10.1 从 Order Intake 再连这些函数节点

在 `Order Intake` 下面继续点 `Transition +`，每次都选 `Prompt`。

第 1 条填：

```text
The caller is asking for details, options, spice level, protein choices, sizes, or ingredients for a specific menu item that has already been identified.
```

这条线连到：

```text
Get Item Details
```

第 2 条填：

```text
The caller has chosen a specific item and wants to add it to the order, or update quantity, size, protein, spice level, or notes for an item in the draft order.
```

这条线连到：

```text
Upsert Order Item
```

第 3 条填：

```text
The caller wants to remove an item from the current draft order.
```

这条线连到：

```text
Remove Order Item
```

第 4 条填：

```text
The caller wants to hear the current order summary, subtotal, or price before final confirmation.
```

这条线连到：

```text
Quote Order - Intake
```

这些函数节点执行完以后，默认都先连回：

```text
Continue Order
```

### 10.2 从 Order Review 连这些节点

在 `Order Review` 下面继续点 `Transition +`，每次都选 `Prompt`。

第 1 条填：

```text
The order needs to be quoted or read back accurately before the caller confirms it.
```

这条线连到：

```text
Quote Order - Review
```

第 2 条填：

```text
The caller has confirmed the order, their name, callback number, and pickup time, so the order draft should now be saved for staff follow-up.
```

这条线连到：

```text
Save Order Lead
```

第 3 条填：

```text
The order has been confirmed and the caller should now be connected to staff.
```

这条线连到：

```text
Transfer To Staff
```

第 4 条填：

```text
The transfer could not be completed or the caller prefers a callback after the order review.
```

这条线连到：

```text
Save Callback Request
```

这些函数节点执行完以后，推荐这样连：

- `Quote Order - Review` 默认连回：

```text
Order Review
```

- 如果你画布里已经有两个标题都叫：

```text
Quote Order
```

- 最好改名成：

```text
Quote Order - Intake
```

和

```text
Quote Order - Review
```

- 不然你后面看图很容易弄混

- `Save Order Lead` 默认连回：

```text
Order Review
```

- `Transfer To Staff` 的 `Transfer failed` 连到：

```text
Callback Backup
```

- `Save Callback Request` 默认连到：

```text
Callback Backup
```

- 如果你复制了多个 `Save Callback Request` 节点，也建议把标题改开
- 比如：

```text
Save Callback Request - Review
```

```text
Save Callback Request - Callback
```

```text
Save Callback Request - Human
```

### 10.3 从 Callback Backup 连这个节点

在 `Callback Backup` 下面加 1 条 transition，填：

```text
The callback details are ready to be saved for staff follow-up.
```

这条线连到：

```text
Save Callback Request
```

`Save Callback Request` 默认连回：

```text
Callback Backup
```

### 10.4 从 Catering / Large Order 连这两个节点

在 `Catering / Large Order` 下面继续点 `Transition +`。

第 1 条填：

```text
The basic catering details have been collected and the caller should now be connected to staff.
```

这条线连到：

```text
Transfer To Staff
```

第 2 条填：

```text
The transfer could not be completed or the caller prefers a callback for the catering request.
```

这条线连到：

```text
Save Callback Request
```

推荐这样连：

- `Transfer To Staff` 的 `Transfer failed` 连到：

```text
Callback Backup
```

- `Save Callback Request` 默认连到：

```text
Callback Backup
```

### 10.5 从 Need Human / Complaint 连这两个节点

在 `Need Human / Complaint` 下面继续点 `Transition +`。

第 1 条填：

```text
The caller should now be connected to staff immediately.
```

这条线连到：

```text
Transfer To Staff
```

第 2 条填：

```text
The transfer could not be completed or the caller prefers a callback instead.
```

这条线连到：

```text
Save Callback Request
```

推荐这样连：

- `Transfer To Staff` 的 `Transfer failed` 连到：

```text
Callback Backup
```

- `Save Callback Request` 默认连到：

```text
Callback Backup
```

### 10.6 从 Non-Customer Call 连这两个节点

在 `Non-Customer Call` 下面继续点 `Transition +`。

第 1 条填：

```text
The business caller should now be connected to staff.
```

这条线连到：

```text
Transfer To Staff
```

第 2 条填：

```text
The transfer could not be completed or callback is the better path for this business call.
```

这条线连到：

```text
Save Callback Request
```

推荐这样连：

- `Transfer To Staff` 的 `Transfer failed` 连到：

```text
Callback Backup
```

- `Save Callback Request` 默认连到：

```text
Callback Backup
```

## 11. 测试

先别急着 Publish，先点顶部 `Simulation` 或右边 `Test Agent`。

先测这 6 句：

1. `What are your hours?`
2. `Do you have lunch specials?`
3. `I'd like to order pad thai with chicken.`
4. `Can I speak to someone?`
5. `Do you deliver?`
6. `I need catering for 20 people next Friday.`

你要看到这些结果：

- 营业时间能答
- 午餐 special 能答
- 说要点菜时能走到 `Order Intake`
- 说菜名时能走到 `Search Menu Items`
- 问 delivery 不会乱答
- 说要找真人时会走人工相关流程

## 12. 最容易踩的坑

### 坑 1

这句：

```text
The caller asks for a dish, menu item, category, or wants to search the menu.
```

必须写在：

```text
Order Intake
```

下面，不是写在：

```text
Search Menu Items
```

里面。

### 坑 2

你这个 UI 版本里，函数不是挂在右边面板里。

正确做法是：

- 单独建 `Function` 节点
- 再用 transition 连过去

### 坑 3

如果函数调不通，通常是这两个窗口关了：

- `mock_tools_server.py`
- `cloudflared tunnel`

### 坑 4

`delivery / payment / reservation / minimum order / exact wait time`

这些现在都没有确认。

所以回答只能收住，说：

```text
Staff would need to confirm that for you.
```
