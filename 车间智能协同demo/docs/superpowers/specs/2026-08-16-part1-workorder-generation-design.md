# Part 1：直接生成完整实时工单 + 完整导出 设计文档（含⑤质检草稿补充）

- 日期：2026-08-16
- 状态：待审阅
- 作者：Codex（头脑风暴产出）

## 1. 背景与目标

当前演示项目已经具备“订单翻译后生成工单”和“导出工单”能力，但存在三个问题：

1. 新生成工单字段不完整，页面上看不到工艺、BOM、模具、齐套的出处。
2. 导出工单只输出当前内存里的最新工单，字段也不完整。
3. 演示时观众无法判断工单数据是否有依据。

本设计只完成 Part 1：直接生成一张完整、实时可导出的工单，并把 SKU 模板依据展示在①订单页。

## 2. 范围与非目标

范围：

- 后端补齐 `PRODUCT_TEMPLATES`，生成完整工单对象。
- ①订单页展示已生成工单和“SKU 模板依据”。
- `/doc/workorder` 导出完整实时工单。
- ⑤质检 AI 提取结果和草稿核对表单补充“详细描述”字段。

非目标：

- 不做人工审核步骤，工单生成后直接为“待排”。
- 不接真实 ERP/MES/设备/IoT。
- 不新增数据库，仍使用内存 `Workshop` 状态。
- 不改排产、开工、报工、异常、简报模块。
- 不改变质检规则与入库逻辑，只补齐 AI 提取、人工核对、保存“详细描述”的链路。
- 不做批量导出、权限、移动端适配。

## 3. 数据来源

生成工单的数据来自三层：

1. 订单原文：`web_chat.py` 中 `seed()` 预置的外销订单 mock。
2. AI 翻译：调用 DeepSeek 抽取中文产品和订单字段；调用失败时回退到 `TRANSLATIONS` 预录结果。
3. SKU 模板：`PRODUCT_TEMPLATES` 按 SKU 提供工艺路线、BOM、模具、齐套说明。

“实时”指导出时读取当前内存里的 `Workshop.workOrders`，包含当前状态、生成时间、更新时间、最新进度数据。不是真实工厂数据，也不是数据库持久化数据。

## 4. 工单数据模型

生成的工单对象应包含以下字段：

- 来源与编号：`id`、`no`、`orderNo`
- 客户与订单：`customerCN`、`customerEN`、`tradeTerms`、`deliveryDate`
- 产品信息：`product`、`spec`、`sku`、`qty`、`unit`、`unitPrice`、`specialReq`
- 计划信息：`priority`、`suggestedLine`、`planStartDate`、`planEndDate`
- 工艺路线：`processes`，每项含 `seq`、`name`、`line`、`mold`、`stdTime`
- 物料 BOM：`bom`，每项含 `material`、`code`、`qty`、`unit`、`lossRate`、`note`
- 齐套与实时：`materialReady`、`status`、`progress`、`output`、`goodQty`、`badQty`
- 审计与时间：`source`、`createdAt`、`updatedAt`、`timeline`

规则：

- 状态直接为 `待排`，不经过 `待审核`。
- `priority` 按交期远近计算：7 天内为“高”，14 天内为“中”，其余为“低”。
- `planEndDate` 使用订单交期。
- `planStartDate` 按 SKU 模板的 `leadDays` 从交期倒推；只作为建议计划，不占用产线。
- `suggestedLine` 使用模板第一条工序的 `line`，不改变当前 `line` 为空的事实。
- `timeline` 初始记录 `生成` 步骤，执行人写“翻译Agent”。

## 5. 后端设计

### 5.1 `PRODUCT_TEMPLATES` 补齐

现有四个 SKU 模板都补齐：

- 每个工序增加 `line` 与 `mold`
- 每个 BOM 项增加 `note`
- 每个 SKU 增加 `suggestedLine`、`leadDays`、`materialReady`

模板仍是 mock 规则数据，但生成工单、页面展示、Excel 导出共用同一份。

### 5.2 `Workshop.translate()`

在现有 AI 翻译和 `TRANSLATIONS` 兜底之后，执行以下逻辑：

1. 从 AI 结果或兜底结果读取订单字段。
2. 按 `sku` 读取 `PRODUCT_TEMPLATES`。
3. 组装完整工单对象，写入 `self.workOrders`。
4. 写入 `timeline` 与 `log`。
5. 返回 `{ok, translation, workOrder}`。

若 SKU 无模板，仍允许生成，但工艺/BOM 为空并在 `timeline` 记录“SKU 模板缺失”；正式演示的 4 个 SKU 都有模板，不触发该分支。

### 5.3 `/state` 与导出路由

- `/state` 已直接返回 `workOrders`，工单字段补齐后前端自然获得完整数据，无需改变快照结构。
- `/doc/workorder` 默认导出最新一张工单，支持 `?woId=` 指定。
- 导出时直接读取 `ws.workOrders`，保证是当前实时状态。

### 5.4 `/qc/extract` 补充详细描述

- 质检提取提示词增加 `detailDesc`（详细描述）字段，要求 AI 从口述文本中抽取缺陷现象、原因线索或处理说明。
- 提取结果默认值增加 `detailDesc: ""`。
- `/qc/submit` 保持现状，前端提交时携带 `detailDesc`，后端 `Workshop.inspect()` 已支持保存该字段。

## 6. 前端①订单页设计

保持单文件 `index.html` 现有 Vue/Tailwind 风格，改造①订单 Tab：

- 左侧：待翻译订单。
- 右侧：已生成工单卡片列表，卡片可点击选中。
- 下方：新增“SKU 模板依据”面板，数据来自当前选中工单，默认选中最新工单。

### 6.1 SKU 模板依据面板

展示内容：

- 顶部：SKU、产品、规格、齐套说明。
- 工艺路线表：工序、产线、模具、标准工时。
- BOM 表：物料、编码、数量、单位、损耗率、备注。
- 来源说明：显示“SKU 模板依据”和当前工单生成时间。

### 6.2 导出入口

- ①订单页标题按钮：导出当前选中的工单；未选中时导出最新工单。
- 每张工单卡片也提供选中/导出入口，方便演示指定工单。

### 6.3 ⑤质检草稿表单补充字段

- `extractQc()` 映射 AI 结果时增加 `detailDesc: item.detailDesc || ''`。
- `addDraft()` 新建草稿时初始化 `detailDesc: ''`。
- 每条 AI 提取草稿卡片增加“详细描述”输入区，使用多行文本框供人工核对修改。
- 确认入库时保留该字段，台账表格继续展示“详细描述”。

## 7. 导出工单设计

`gen_workorder_xlsx()` 生成三个 Sheet：

### 7.1 `工单`

主信息：

- 工单号、订单号、客户、贸易条款
- 产品、规格、SKU、数量、单位、单价、交期、优先级
- 状态、建议产线、当前产线、计划开工、计划完工
- 物料齐套、特殊要求、生成方式、生成时间、更新时间
- 当前进度、良品数量、不良数量

### 7.2 `工序路线`

每道工序：

- 序号、工序、产线、模具、标准工时

### 7.3 `物料BOM`

每个物料：

- 物料、编码、数量、单位、损耗率、备注

## 8. 错误处理

- DeepSeek 调用失败：回退 `TRANSLATIONS`，继续生成工单。
- DeepSeek 返回 JSON 不完整：使用已返回字段加模板补齐，缺失字段填空值。
- SKU 无模板：继续生成，工艺/BOM 为空并写日志，不阻塞演示。
- 导出目标工单不存在：返回 `{error: "工单不存在"}`，HTTP 404。
- 内存中无工单：返回 `{error: "无工单"}`，HTTP 404。

## 9. 验证方式

1. 重启 `web_chat.py`。
2. 调用 `/flow/translate` 生成至少一张工单。
3. 调用 `/state` 检查新工单字段完整，状态为 `待排`。
4. 打开前端①订单页，确认 SKU 模板依据展示工艺、BOM、模具、齐套。
5. 下载 `/doc/workorder?woId=<id>`，用 openpyxl 或 Excel 检查三个 Sheet。
6. 修改内存状态后再次导出，确认 `updatedAt`、状态等实时字段变化。
7. 在⑤质检输入包含缺陷详情的口述文本，确认 AI 提取结果带出 `detailDesc`，草稿可修改，确认入库后台账仍显示“详细描述”。
