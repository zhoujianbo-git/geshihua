# 采购Agent模块开发文档

## 1. 模块定位

采购Agent是跨境电商全域业务智能平台的子模块，对应设计文档中 **第5.4节（采购专员）** 和 **第6.5节（采购与库存中心）** 的业务能力要求。

核心定位：**解决断货、临期、补货慢和供应协同问题**，为采购专员提供从补货预测、供应商管理、采购下单到批次效期的全链路管理能力。

---

## 2. 业务角色与权限

| 角色 | 可执行操作 |
|------|-----------|
| 采购专员 | 查看库存、查看补货建议、创建采购单、管理供应商、查看批次效期 |
| 审批人/管理层 | 审批采购单、查看成本分析、查看供应商评估报告 |
| 系统管理员 | 配置补货参数（安全库存天数、保质期阈值）、管理基础数据 |

---

## 3. 系统架构

### 3.1 技术栈

| 层级 | 技术选型 | 说明 |
|------|---------|------|
| 后端框架 | FastAPI + Uvicorn | 端口 9002，与知识Agent（9000）独立运行 |
| 数据存储 | JSON 文件 | 采购数据量小（SKU/供应商/订单级别），JSON够用且零依赖 |
| 前端框架 | Vue 3 + Vite | 与全局前端项目共用，通过Vite代理转发到9002 |
| 数据模型 | Pydantic BaseModel | 请求/响应校验 |
| 定时任务 | asyncio / APScheduler | 自动补货检查、临期扫描 |

### 3.2 目录结构

```
agents/采购Agent/
├── main.py                          # 启动入口（uvicorn）
└── procurement_agent/
    ├── app.py                       # FastAPI 应用创建、路由注册、CORS
    ├── core/
    │   ├── config.py                # 路径配置（DATA_DIR、各JSON文件路径）
    │   └── models.py               # Pydantic 数据模型
    ├── routers/
    │   ├── __init__.py              # 路由导出
    │   ├── inventory.py             # 库存 API（CRUD + 补货建议生成）
    │   ├── procurement.py           # 采购订单 API（CRUD + 状态流转）
    │   ├── supplier.py              # 供应商 API（CRUD + 评估 + 比价 + 交期）
    │   ├── batch.py                 # 批次效期 API（CRUD + 预警 + 清仓建议）
    │   └── cost.py                  # 成本分析 API（趋势 + 波动 + 优化建议）
    ├── services/
    │   ├── inventory_service.py     # 库存服务（JSON读写 + 补货逻辑）
    │   ├── procurement_service.py   # 采购订单服务（JSON读写 + 状态机）
    │   ├── supplier_service.py      # 供应商服务（评分模型 + 比价算法）
    │   ├── batch_service.py         # 批次效期服务（临期扫描 + 清仓规则）
    │   └── cost_analysis.py         # 成本分析服务（趋势计算 + 波动率）
    ├── tasks/
    │   └── auto_procurement.py      # 定时任务（每日库存检查、自动生成建议）
    └── data/
        ├── inventory.json           # 库存数据
        ├── suggestions.json         # 补货建议数据
        ├── orders.json              # 采购订单数据
        ├── suppliers.json           # 供应商数据
        ├── batches.json             # 批次效期数据
        └── cost_history.json        # 历史采购价格记录
```

### 3.3 API 前缀

所有接口统一前缀：`/api/v1/procurement`

前端通过 Vite 代理转发：
```js
// vite.config.js
'/api/v1/procurement': { target: 'http://localhost:9002', changeOrigin: true }
```

---

## 4. 数据模型设计

### 4.1 库存（InventoryItem）— 已有

```python
class InventoryItem(BaseModel):
    sku: str                        # 商品SKU（唯一标识）
    name: str                       # 商品名称
    category: str = ""              # 分类（护肤品/彩妆/包材等）
    current_stock: int = 0          # 当前库存数量
    safety_stock: int = 0           # 安全库存阈值
    warehouse: str = ""             # 所在仓库
    unit_cost: float = 0.0          # 单位成本（元）
    last_updated: str = ""          # 最后更新时间
```

### 4.2 补货建议（ProcurementSuggestion）— 已有

```python
class ProcurementSuggestion(BaseModel):
    suggestion_id: str              # 建议ID（SUG_时间戳_SKU前6位）
    sku: str                        # 关联SKU
    sku_name: str = ""              # 商品名称
    current_stock: int = 0          # 当时库存
    safety_stock: int = 0           # 安全库存
    suggested_quantity: int = 0     # 建议采购数量（= safety_stock - current_stock）
    reason: str = ""                # 建议原因描述
    priority: str = "normal"        # 优先级：urgent / high / normal
    status: str = "pending"         # 状态：pending / approved / rejected / ordered / completed
    created_by: str = ""            # 创建人
    created_at: str = ""            # 创建时间
```

**优先级判定规则：**
- `current / safety < 0.3` → urgent（紧急）
- `current / safety < 0.6` → high（高）
- 其余 → normal（普通）

### 4.3 采购订单（ProcurementOrder）— 已有

```python
class ProcurementOrder(BaseModel):
    order_id: str                   # 订单ID（PO_日期_序号）
    supplier: str                   # 供应商名称
    items: List[ProcurementOrderItem]  # 订单明细
    total_amount: float = 0.0       # 总金额（自动计算）
    status: str = "draft"           # 状态：draft / pending / approved / in_progress / completed / cancelled
    remark: str = ""                # 备注
    created_by: str = ""            # 创建人
    created_at: str = ""            # 创建时间
    updated_at: str = ""            # 最后更新时间
```

**状态流转：**
```
draft → pending → approved → in_progress → completed
                  ↓                           ↑
              rejected                    cancelled
```

### 4.4 供应商（Supplier）— 待新增

```python
class Supplier(BaseModel):
    supplier_id: str                # 供应商ID（SUP001格式）
    name: str                       # 供应商名称
    contact: str = ""               # 联系人
    phone: str = ""                 # 电话
    email: str = ""                 # 邮箱
    address: str = ""               # 地址
    product_categories: List[str] = []  # 经营品类
    quality_score: float = 0.0      # 质量评分（0-100）
    delivery_score: float = 0.0     # 交期评分（0-100）
    price_score: float = 0.0        # 价格评分（0-100）
    overall_score: float = 0.0      # 综合评分（加权平均）
    lead_time_days: int = 0         # 平均交期（天）
    on_time_rate: float = 0.0       # 准时交货率（0-1）
    cooperation_history: List[Dict] = []  # 合作记录
    status: str = "active"          # 状态：active / inactive
    created_at: str = ""            # 创建时间
```

**综合评分计算：**
```
overall_score = quality_score × 0.4 + delivery_score × 0.35 + price_score × 0.25
```

### 4.5 批次记录（BatchRecord）— 待新增

```python
class BatchRecord(BaseModel):
    batch_id: str                   # 批次ID（BAT_日期_序号）
    sku: str                        # 关联SKU
    sku_name: str = ""              # 商品名称
    supplier_id: str = ""           # 供应商ID
    quantity: int = 0               # 批次数量
    production_date: str = ""       # 生产日期（YYYY-MM-DD）
    expiry_date: str = ""           # 有效期（YYYY-MM-DD）
    days_to_expiry: int = 0         # 距过期天数（自动计算）
    warehouse: str = ""             # 所在仓库
    status: str = "normal"          # normal / expiring_soon / expired
    created_at: str = ""            # 创建时间
```

**状态判定规则：**
- `days_to_expiry <= 0` → expired（已过期）
- `days_to_expiry <= 90` → expiring_soon（临期）
- 其余 → normal（正常）

---

## 5. 接口清单

### 5.1 库存管理 `/inventory`

| 方法 | 路径 | 功能 | 状态 |
|------|------|------|------|
| GET | `/inventory` | 库存列表（支持sku搜索） | 已实现 |
| POST | `/inventory` | 新增库存SKU | 已实现 |
| PUT | `/inventory/{sku}` | 更新库存信息 | 已实现 |
| DELETE | `/inventory/{sku}` | 删除库存SKU | 已实现 |
| POST | `/inventory/import` | 批量导入库存 | 已实现 |
| POST | `/inventory/generate-suggestions` | 一键生成补货建议 | 已实现 |

### 5.2 补货建议 `/suggestions`

| 方法 | 路径 | 功能 | 状态 |
|------|------|------|------|
| GET | `/suggestions` | 建议列表（支持状态过滤） | 已实现 |
| PUT | `/suggestions/{id}` | 更新建议状态（approve/reject） | 已实现 |

### 5.3 采购订单 `/orders`

| 方法 | 路径 | 功能 | 状态 |
|------|------|------|------|
| POST | `/orders` | 创建采购订单 | 已实现 |
| GET | `/orders` | 订单列表（支持状态过滤） | 已实现 |
| GET | `/orders/{id}` | 订单详情 | 已实现 |
| PUT | `/orders/{id}/status` | 更新订单状态 | 已实现 |
| DELETE | `/orders/{id}` | 删除订单 | 已实现 |

### 5.4 供应商管理 `/suppliers`

| 方法 | 路径 | 功能 | 状态 |
|------|------|------|------|
| GET | `/suppliers` | 供应商列表 | **待实现** |
| POST | `/suppliers` | 新增供应商 | **待实现** |
| PUT | `/suppliers/{id}` | 更新供应商 | **待实现** |
| DELETE | `/suppliers/{id}` | 删除供应商 | **待实现** |
| GET | `/suppliers/{id}/evaluate` | 供应商评估报告 | **待实现** |
| POST | `/suppliers/compare` | 供应商比价 | **待实现** |
| GET | `/suppliers/{id}/lead-time` | 交期分析 | **待实现** |

### 5.5 批次效期 `/batches`

| 方法 | 路径 | 功能 | 状态 |
|------|------|------|------|
| GET | `/batches` | 批次列表（支持SKU/状态过滤） | **待实现** |
| POST | `/batches` | 新增批次（入库记录） | **待实现** |
| PUT | `/batches/{id}` | 更新批次信息 | **待实现** |
| DELETE | `/batches/{id}` | 删除批次 | **待实现** |
| GET | `/batches/expiry-warnings` | 效期预警（临期+过期列表） | **待实现** |
| GET | `/batches/clearance-suggestions` | 临期清仓建议 | **待实现** |

### 5.6 成本分析 `/cost`

| 方法 | 路径 | 功能 | 状态 |
|------|------|------|------|
| GET | `/cost/trend/{sku}` | 成本趋势（指定SKU近N天价格走势） | **待实现** |
| GET | `/cost/volatility/{sku}` | 价格波动分析（波动率、最高/最低价） | **待实现** |
| GET | `/cost/optimization` | 成本优化建议（批量采购、切换供应商等） | **待实现** |

---

## 6. 核心业务逻辑设计

### 6.1 补货建议生成逻辑

**位置：** `services/inventory_service.py` → `generate_suggestions()`

```
遍历所有库存SKU：
  若 safety_stock <= 0：跳过
  计算 ratio = current_stock / safety_stock
  若 ratio < 1.0：
    shortage = safety_stock - current_stock
    判定优先级（urgent/high/normal）
    生成建议记录
```

**扩展方向（后续优化）：**
- 引入日均销量因子：`suggested_quantity = shortage + daily_sales × lead_time_days`
- 引入在途库存：`effective_stock = current_stock + in_transit`
- 引入季节性系数：大促前自动上调安全库存

### 6.2 供应商评估逻辑

**位置：** `services/supplier_service.py` → `evaluate_supplier()`

评估维度与权重：

| 维度 | 权重 | 评分依据 |
|------|------|---------|
| 质量 | 40% | 退货率、质检合格率、客诉关联次数 |
| 交期 | 35% | 平均交期天数、准时交货率、延迟次数 |
| 价格 | 25% | 同类供应商价格排名、历史价格波动 |

```python
overall_score = quality_score * 0.4 + delivery_score * 0.35 + price_score * 0.25
```

### 6.3 供应商比价逻辑

**位置：** `services/supplier_service.py` → `compare_suppliers()`

输入：SKU + 采购数量
输出：按综合得分排序的供应商列表，每个包含：

```json
{
  "supplier_id": "SUP001",
  "supplier_name": "广州白云美妆代工厂",
  "unit_price": 18.50,
  "total_price": 18500,
  "lead_time_days": 15,
  "overall_score": 85.0,
  "recommendation": "综合最优"
}
```

比价规则：
1. 筛选能提供该SKU品类的供应商
2. 按综合评分排序
3. 标注"价格最优"、"交期最短"、"综合最优"标签

### 6.4 批次效期预警逻辑

**位置：** `services/batch_service.py` → `check_expiry_warnings()`

```
扫描所有批次记录：
  自动计算 days_to_expiry = (expiry_date - today).days
  自动更新 status：
    days <= 0  → expired
    days <= 90 → expiring_soon
    其余       → normal
  返回 expiring_soon + expired 的批次列表
```

### 6.5 临期清仓建议逻辑

**位置：** `services/batch_service.py` → `suggest_clearance()`

根据临期紧急程度生成差异化建议：

| 距过期天数 | 紧急程度 | 建议动作 |
|-----------|---------|---------|
| 已过期 | 紧急 | 立即下架，联系物流安排退回或销毁 |
| 0-30天 | 高 | 大幅降价促销（建议5-6折），捆绑销售 |
| 31-60天 | 中 | 适度降价（建议7-8折），加入满减活动 |
| 61-90天 | 低 | 加入促销专区，搭配热销品组合销售 |

### 6.6 成本趋势分析逻辑

**位置：** `services/cost_analysis.py` → `analyze_cost_trend()`

从 `cost_history.json` 中提取指定SKU的历史采购价格序列：

```python
# 输出结构
{
  "sku": "TONER-CICA-150ML",
  "period": "2026-01-01 ~ 2026-07-01",
  "data_points": [{"date": "2026-01", "price": 17.5}, ...],
  "trend": "rising",          # rising / falling / stable
  "moving_average": [17.8, 18.0, 18.2, ...],
  "change_rate": "+5.7%",     # 期间涨跌幅
  "latest_price": 18.50,
  "average_price": 18.10
}
```

趋势判定：对价格序列做线性回归，斜率 > 0.5 为上涨，< -0.5 为下降，其余为平稳。

### 6.7 价格波动分析逻辑

**位置：** `services/cost_analysis.py` → `analyze_price_volatility()`

```python
# 输出结构
{
  "sku": "TONER-CICA-150ML",
  "min_price": 17.00,
  "max_price": 19.50,
  "avg_price": 18.10,
  "volatility": 0.068,        # 标准差 / 均值（变异系数）
  "volatility_level": "low",  # low(<0.05) / medium(0.05-0.1) / high(>0.1)
  "price_range": [
    {"range": "17.00-17.50", "count": 2},
    {"range": "17.50-18.00", "count": 3},
    ...
  ]
}
```

### 6.8 成本优化建议逻辑

**位置：** `services/cost_analysis.py` → `suggest_cost_optimization()`

综合分析维度：

| 分析维度 | 触发条件 | 建议内容 |
|---------|---------|---------|
| 价格趋势 | 某SKU价格连续3个月上涨 | "建议提前锁价，批量采购XX SKU" |
| 价格波动 | 波动率 > 0.1 | "价格波动大，建议签订长期合同稳定价格" |
| 供应商对比 | 存在更低价供应商 | "建议切换至XX供应商，预计节省XX%" |
| 批量折扣 | 单次采购量提升可降单价 | "建议合并采购，量达XX件可获X%折扣" |

### 6.9 自动采购任务逻辑

**位置：** `tasks/auto_procurement.py`

**每日库存检查（`daily_inventory_check`）：**
```
1. 扫描所有库存SKU
2. 对比 current_stock 与 safety_stock
3. 低于阈值的自动生成补货建议
4. 记录检查结果日志
```

**自动创建订单（`auto_create_orders`）：**
```
1. 筛选 status = "approved" 的补货建议
2. 按供应商维度聚合（同一供应商的建议合并为一个订单）
3. 创建 draft 状态的采购订单
4. 更新建议状态为 "ordered"
```

**定时调度注册（在 app.py 的 lifespan 中）：**
```python
# 每日凌晨 2:00 执行库存检查
scheduler.add_job(daily_inventory_check, 'cron', hour=2, minute=0)
# 每周一凌晨 3:00 执行成本优化分析
scheduler.add_job(suggest_cost_optimization, 'cron', day_of_week='mon', hour=3)
```

---

## 7. 种子数据设计

### 7.1 供应商数据（6家）

| ID | 名称 | 品类 | 综合评分 | 交期 | 特点 |
|----|------|------|---------|------|------|
| SUP001 | 广州白云美妆代工厂 | 护肤品/面膜/精华液 | 85.0 | 15天 | 质量优、交期稳 |
| SUP002 | 上海彩尚彩妆原料 | 彩妆/口红/眼影 | 83.3 | 12天 | 交期准、品类专 |
| SUP003 | 深圳美包材科技 | 包材/瓶罐/外盒 | 88.3 | 10天 | 交期快、价格好 |
| SUP004 | 韩国K-Beauty原料 | 原料/精华成分 | 76.7 | 25天 | 质量顶级、价格高、交期长 |
| SUP005 | 义乌鑫美日化 | 护肤品/身体乳 | 86.7 | 8天 | 价格最优、交期快 |
| SUP006 | 法国Provence精油 | 精油/香氛 | 74.0 | 35天 | 品质极佳、交期不稳 |

### 7.2 库存数据（13个SKU）

覆盖不同状态：
- **低库存（需补货）**：TONER-CICA-150ML(120/500)、MASK-VITAMIN-C(200/800)、LIPSTICK-MATTE-01(65/300)、BODY-LOTION-SHEA-250ML(90/400)、ESSENCE-NIACINAMIDE-30ML(50/500)、BOX-GIFT-SET-A(180/500)
- **正常库存**：SERUM-HA-30ML、CREAM-RETINOL-50ML、EYESHADOW-PALETTE-12 等
- **充足库存**：SUNSCREEN-SPF50-60ML(1200/1000)、BOTTLE-PUMP-30ML(5000/3000)

### 7.3 批次数据（10条）

覆盖不同效期状态：
- **已过期**：ESSENCE-NIACINAMIDE-30ML（BAT_20260501_008，过期40天）
- **临期（≤30天）**：BODY-LOTION-SHEA-250ML（20天）、MASK-VITAMIN-C（35天）
- **正常**：其余批次（82天~1039天不等）

### 7.4 成本历史数据

为6个主要SKU预置近6个月的月度采购价格记录，每月1-2条，用于成本趋势分析。

---

## 8. 前端页面设计

### 8.1 页面结构

`ProcurementPage.vue` 改造为 Tabs 布局，6个功能标签页：

```
Tab 1: 库存管理
Tab 2: 补货建议
Tab 3: 采购订单
Tab 4: 供应商管理
Tab 5: 批次效期
Tab 6: 成本分析
```

### 8.2 各Tab功能说明

#### Tab 1: 库存管理

- 库存列表表格（SKU、名称、分类、当前库存、安全库存、仓库、单位成本）
- 搜索框（按SKU/名称模糊搜索）
- 操作列：编辑、删除
- 顶部按钮：新增SKU、批量导入、一键生成补货建议
- 库存低于安全库存时行高亮显示（红色/橙色）

#### Tab 2: 补货建议

- 建议列表表格（建议ID、SKU、当前库存、安全库存、建议数量、优先级、状态、创建时间）
- 优先级标签颜色：urgent=红色、high=橙色、normal=蓝色
- 状态标签颜色：pending=灰色、approved=绿色、rejected=红色、ordered=蓝色、completed=绿色
- 操作列：批准、拒绝（仅pending状态可操作）
- 状态过滤下拉框

#### Tab 3: 采购订单

- 订单列表表格（订单ID、供应商、总金额、状态、创建人、创建时间）
- 创建订单弹窗（选择供应商 + 添加商品明细 + 备注）
- 订单详情展开（查看商品明细）
- 状态流转按钮（根据当前状态显示可用操作）
- 状态过滤下拉框

#### Tab 4: 供应商管理

- 供应商列表表格（ID、名称、联系人、品类、综合评分、交期、准时率、状态）
- 新增/编辑供应商弹窗
- 查看评估报告（三维评分详情）
- 比价功能（选择SKU → 展示各供应商报价对比）

#### Tab 5: 批次效期

- 批次列表表格（批次ID、SKU、数量、生产日期、有效期、剩余天数、状态）
- 临期行高亮：expired=红色、expiring_soon=橙色
- 效期预警面板（统计：已过期X批、临期X批）
- 清仓建议按钮 → 展示系统生成的清仓建议列表

#### Tab 6: 成本分析

- SKU选择下拉框
- 成本趋势展示（价格数据表格 + 趋势标签：上涨/下降/平稳）
- 价格波动展示（最高/最低/平均/波动率）
- 成本优化建议列表（建议类型 + 具体内容）

### 8.3 前端API层补充

在 `frontend/src/api/procurement.js` 中新增：

```js
// 供应商 API
export function listSuppliers() { ... }
export function addSupplier(data) { ... }
export function updateSupplier(id, data) { ... }
export function deleteSupplier(id) { ... }
export function evaluateSupplier(id) { ... }
export function compareSuppliers(sku, quantity) { ... }
export function getSupplierLeadTime(id) { ... }

// 批次 API
export function listBatches(sku, status) { ... }
export function addBatch(data) { ... }
export function updateBatch(id, data) { ... }
export function deleteBatch(id) { ... }
export function getExpiryWarnings() { ... }
export function getClearanceSuggestions() { ... }

// 成本分析 API
export function getCostTrend(sku, days) { ... }
export function getCostVolatility(sku) { ... }
export function getCostOptimization() { ... }
```

---

## 9. 开发顺序

| 阶段 | 任务 | 依赖关系 |
|------|------|---------|
| 第1步 | 补充种子数据（suppliers/inventory/batches/cost_history JSON） | 无 |
| 第2步 | 供应商管理模块（模型 + 服务 + 路由 + 注册到app.py） | 种子数据 |
| 第3步 | 批次效期管理模块（模型 + 服务 + 路由） | 种子数据 |
| 第4步 | 成本分析模块（服务 + 路由） | 成本历史数据 |
| 第5步 | 自动采购任务 + 定时调度注册 | 库存/建议服务 |
| 第6步 | 前端 ProcurementPage 重写 + API补充 + Vite代理 | 所有后端接口就绪 |

---

## 10. 与全局系统的关系

### 10.1 与知识Agent的关系

- 采购Agent独立运行（端口9002），不依赖知识Agent的向量库
- 认证体系：当前 `_get_user()` 返回硬编码用户，后续应复用知识Agent的 `verify_token` 统一认证
- 知识库查询：采购专员可通过知识库查询平台规则（如保质期法规、进口合规要求）

### 10.2 与业务闭环的关系

对应设计文档 **第7节 主业务闭环**：

```
断货预警场景：
  库存数据 → 补货建议生成 → 采购专员确认 → 审批通过 → 采购订单 → 到货入库 → 库存回写

临期清仓场景：
  批次效期扫描 → 临期预警 → 清仓建议 → 运营执行促销 → 库存消化
```

### 10.3 典型业务场景

**场景一：SKU断货预警**
1. 系统每日凌晨自动扫描库存
2. 发现 TONER-CICA-150ML 库存120件，安全库存500件
3. 自动生成 urgent 级别补货建议
4. 采购专员查看建议，点击"批准"
5. 系统自动创建采购订单（草稿），关联供应商SUP001
6. 审批通过后，订单状态变为 in_progress
7. 到货后更新库存为 500+，订单完成

**场景二：临期批次处理**
1. 系统扫描发现 BODY-LOTION-SHEA-250ML 某批次仅剩20天过期
2. 效期预警面板显示红色警告
3. 系统生成清仓建议："大幅降价促销（5-6折），捆绑销售"
4. 采购专员通知运营执行促销方案
5. 促销期间库存逐步消化

**场景三：供应商比价决策**
1. 采购专员需要采购新一批面膜
2. 选择 MASK-VITAMIN-C，输入数量1000件
3. 系统展示SUP001（综合最优）、SUP005（价格最优）的对比
4. 综合考虑质量和价格后选择SUP001
5. 创建采购订单并关联该供应商
