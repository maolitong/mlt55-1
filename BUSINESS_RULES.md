# 血液库存与临床配血发血系统 - 业务规则说明书

## 目录
1. [系统架构概览](#1-系统架构概览)
2. [紧急订血抢占库存优先级规则](#2-紧急订血抢占库存优先级规则)
3. [配血未完成禁止发血约束链](#3-配血未完成禁止发血约束链)
4. [效期FIFO与血型相容性规则](#4-效期FIFO与血型相容性规则)
5. [退库规则与质量控制](#5-退库规则与质量控制)
6. [稀有血型调剂规则](#6-稀有血型调剂规则)

---

## 1. 系统架构概览

### 多模块工程结构

```
mlt55-1/
├── common/                    # 公共模块
│   ├── models/               # 基础模型、血型模型
│   └── schemas/              # 公共数据结构
├── config/                   # 全局配置
│   └── settings.py           # 效期、温度、优先级配置
├── blood_donor_module/       # 模块1：献血入库管理
│   ├── models/               # 献血者、采血批次、检测记录
│   ├── services/             # 5项必检、检疫期、隔离逻辑
│   └── api/                  # CRUD、检疫释放、隔离操作
├── blood_inventory_module/   # 模块2：库存效期管理
│   ├── models/               # 血液单元、温度日志、盘点
│   ├── services/             # FIFO分配、抢占算法、温度监控
│   └── api/                  # 库存管理、FIFO分配、抢占
├── blood_order_module/       # 模块3：订血配血管理
│   ├── models/               # 患者、订血单、配血样本、配血结果
│   ├── services/             # 优先级计算、自动抢占、配血约束
│   └── api/                  # 订单管理、配血管理、发血资格校验
├── blood_dispatch_module/    # 模块4：发血退血管理
│   ├── models/               # 发血单、床旁核对、退血记录
│   ├── services/             # 扫码出库、bedside核对、退库决策
│   └── api/                  # 发血、床旁、退血管理
└── blood_allocation_module/  # 模块5：稀有血型调剂与统计
    ├── models/               # 稀有献血者、调剂申请、不良反应、统计
    ├── services/             # 配型匹配、调剂审批、统计计算
    └── api/                  # 稀有血型、调剂、统计、不良反应
```

### 核心数据流

```
献血入库 → 检疫期(14天) → 检测合格 → 库存登记 → 效期管理(FIFO)
                                 ↓
                           血型相容性检查
                                 ↓
临床订血 → 优先级评估 → 库存分配(FIFO) → 配血样本接收
                                 ↓
                           交叉配血试验
                                 ↓
配血完成 → 发血资格校验 → 扫码出库 → 床旁核对(8项) → 输血
                                 ↓
                           不良反应上报 / 退血处理
                                 ↓
                           统计分析(库存周转/报废/排行)
```

---

## 2. 紧急订血抢占库存优先级规则

### 2.1 紧急程度分级

| 级别 | 紧急程度 | 权重 | 响应时间要求 | 典型场景 |
|------|----------|------|--------------|----------|
| 1 | EMERGENCY (急诊抢救) | 100 | 15分钟内发血 | 大出血、休克、DIC |
| 2 | URGENT (紧急) | 50 | 1小时内发血 | 急诊手术、活动性出血 |
| 3 | SCHEDULED (择期) | 20 | 手术前1天备好 | 择期手术、常规治疗 |
| 4 | NORMAL (常规) | 10 | 按约定时间 | 慢性贫血、常规输血 |

**配置位置**: [config/settings.py](file:///c:/0601maolitong/mlt55-1/config/settings.py#L46-L51)

### 2.2 优先级评分算法

优先级评分由以下因素加权计算：

```python
priority_score = (
    urgency_weight              # 紧急程度权重 (100/50/20/10)
    + rare_blood_bonus          # 稀有血型加分 (+30)
    + large_volume_bonus        # 大量用血加分 (≥2000ml: +20)
    + time_sensitivity_bonus    # 时间敏感度加分
)
```

**时间敏感度加分规则**:
- 预定用血时间 < 24小时: +40
- 预定用血时间 24-72小时: +20
- 预定用血时间 > 72小时: +0

**实现位置**: [blood_order_module/models/order.py](file:///c:/0601maolitong/mlt55-1/blood_order_module/models/order.py#L122-L141)

### 2.3 抢占触发条件

当高优先级订单无法分配到足够库存时，系统自动触发抢占机制：

| 抢占方优先级 | 可抢占的被抢占方 | 抢占成功率 |
|-------------|------------------|------------|
| EMERGENCY | URGENT, SCHEDULED, NORMAL | 100% |
| URGENT | SCHEDULED, NORMAL | 100% |
| SCHEDULED | NORMAL | 50% (需人工审批) |
| NORMAL | - | 0% |

### 2.4 抢占执行流程

```
┌─────────────────────────────────────────────────────────┐
│ 高优先级订单创建 → 尝试FIFO分配 → 库存不足？              │
└──────────────────┬───────────────────────────────────────┘
                   │ 是
                   ↓
┌─────────────────────────────────────────────────────────┐
│ 计算待抢占候选订单池:                                     │
│   条件1: 优先级 < 当前订单优先级                         │
│   条件2: 状态为 ALLOCATED/RESERVED (已分配未发血)        │
│   条件3: 预定用血时间 > 24小时 (避免影响即将使用的血液)   │
│   条件4: 非稀有血型 (稀有血型不允许抢占)                 │
└──────────────────┬───────────────────────────────────────┘
                   ↓
┌─────────────────────────────────────────────────────────┐
│ 按被抢占方优先级从低到高排序                             │
│ 释放库存:                                                │
│   1. 血液单元状态改为 AVAILABLE                          │
│   2. 清除 reservation_holder/expires_at                  │
│   3. 被抢占订单状态改为 PREEMPTED                        │
│   4. 创建抢占操作日志                                    │
│   5. 通知被抢占订单处理人员重新分配                      │
└──────────────────┬───────────────────────────────────────┘
                   ↓
┌─────────────────────────────────────────────────────────┐
│ 重新执行FIFO分配给高优先级订单                           │
└─────────────────────────────────────────────────────────┘
```

**关键实现**:
- 抢占候选查询: [blood_order_module/models/order.py](file:///c:/0601maolitong/mlt55-1/blood_order_module/models/order.py#L143-L164)
- 抢占执行: [blood_inventory_module/services/inventory_service.py](file:///c:/0601maolitong/mlt55-1/blood_inventory_module/services/inventory_service.py#L145-L178)

### 2.5 抢占防护机制

1. **同优先级保护**: 相同优先级订单之间不允许互相抢占
2. **稀有血型保护**: 标记为稀有血型的血液单元不允许被抢占
3. **24小时保护**: 预定用血时间在24小时内的订单不允许被抢占
4. **发血状态保护**: 状态 ≥ ISSUED (已出库) 的订单不允许被抢占
5. **抢占次数限制**: 同一血液单元24小时内最多被抢占1次
6. **人工审批**: SCHEDULED抢占NORMAL需血库主任审批

---

## 3. 配血未完成禁止发血约束链

### 3.1 约束链总体架构

```
                  ┌──────────────────────────┐
                  │   订血单 APPROVED        │
                  │   (已审核)               │
                  └───────────┬──────────────┘
                              │
                              ↓
                  ┌──────────────────────────┐
                  │ 约束1: 配血样本已接收?   │←─── 样本7天有效期检查
                  └───────────┬──────────────┘
                              │ 是
                              ↓
                  ┌──────────────────────────┐
                  │ 约束2: 抗体筛查已完成?   │←─── 不规则抗体记录检查
                  └───────────┬──────────────┘
                              │ 是
                              ↓
                  ┌──────────────────────────┐
                  │ 约束3: 全部配血完成?     │←─── 按袋配血检查
                  └───────────┬──────────────┘
                              │ 是
                              ↓
                  ┌──────────────────────────┐
                  │ 约束4: 全部配血相合?     │←─── 主次侧相合检查
                  └───────────┬──────────────┘
                              │ 是
                              ↓
                  ┌──────────────────────────┐
                  │ 约束5: 配血结果在有效期? │←─── 配血72小时有效期检查
                  └───────────┬──────────────┘
                              │ 是
                              ↓
                  ┌──────────────────────────┐
                  │  允许创建发血记录         │
                  │  状态: CROSSMATCH_COMPLETED│
                  └──────────────────────────┘
```

### 3.2 约束详解

#### 约束1: 配血样本已接收

- **检查点**: 样本状态必须为 `RECEIVED`
- **有效期**: 样本采集后7天内有效，过期需重新采样
- **实现**: [blood_order_module/models/crossmatch.py](file:///c:/0601maolitong/mlt55-1/blood_order_module/models/crossmatch.py#L77-L85)

#### 约束2: 抗体筛查已完成

- **检查点**: 抗体筛查结果必须为 `COMPLETED`
- **特殊处理**: 若存在不规则抗体，需记录抗体特异性
- **27种不规则抗体类型**: 抗-D、抗-C、抗-c、抗-E、抗-e、抗-K、抗-k、抗-Fya、抗-Fyb、抗-Jka、抗-Jkb、抗-M、抗-N、抗-S、抗-s、抗-P1、抗-Lea、抗-Leb、抗-I、抗-i、抗-Dia、抗-Dib、抗-Co(a)、抗-Co(b)、抗-Yta、抗-Ytb、抗-Lua
- **实现**: [blood_order_module/models/crossmatch.py](file:///c:/0601maolitong/mlt55-1/blood_order_module/models/crossmatch.py#L36-L65)

#### 约束3: 全部配血完成

- **检查点**: 申请的每一袋血液都必须完成配血
- **统计**: `pending_units == 0` (待检袋数为0)
- **按袋配血**: 每一申请单位对应一个配血结果，不允许合并配血
- **实现**: [blood_order_module/services/crossmatch_service.py](file:///c:/0601maolitong/mlt55-1/blood_order_module/services/crossmatch_service.py#L86-L115)

#### 约束4: 全部配血相合

- **检查点**: 所有配血结果的 `is_compatible == True`
- **相合标准**:
  - 主侧(红细胞+血清)：无凝集、无溶血
  - 次侧(血清+红细胞)：无凝集、无溶血
  - 自身对照：阴性
- **不相合处理**: 记录不相合原因，更换血液重新配血
- **抗体占位**: 存在不规则抗体时，自动筛选对应抗原阴性血液

#### 约束5: 配血结果在有效期

- **检查点**: 配血完成后72小时内有效
- **过期处理**: 超过72小时需重新配血
- **实现**: [blood_order_module/models/crossmatch.py](file:///c:/0601maolitong/mlt55-1/blood_order_module/models/crossmatch.py#L144-L153)

### 3.3 发血前强制校验

在创建发血记录时，强制调用约束链检查：

```python
# blood_order_module/services/crossmatch_service.py
def check_issue_eligibility(db: Session, order_id: int) -> dict:
    order = db.query(BloodOrder).get(order_id)

    # 约束1: 订单状态检查
    if order.status not in ["CROSSMATCH_COMPLETED", "READY_TO_ISSUE"]:
        return {"eligible": False, "reason": "配血未完成"}

    # 约束2-5: 配血结果汇总检查
    summary = get_crossmatch_summary(db, order_id)
    if summary.pending_units > 0:
        return {"eligible": False, "reason": f"还有{summary.pending_units}袋配血未完成"}
    if not summary.all_compatible:
        return {"eligible": False, "reason": f"存在{summary.incompatible_units}袋配血不相合"}
    if summary.expired_units > 0:
        return {"eligible": False, "reason": f"存在{summary.expired_units}袋配血结果已过期"}

    # 额外约束: 血液单元状态检查
    # 额外约束: 血液效期检查
    # 额外约束: 血液温度检查

    return {"eligible": True, "reason": None, "summary": summary}
```

**调用位置**: [blood_dispatch_module/services/dispatch_service.py](file:///c:/0601maolitong/mlt55-1/blood_dispatch_module/services/dispatch_service.py#L30-L50)

### 3.4 发血时二次校验

扫码出库前进行二次校验，确保配血结果依然有效：

```python
# blood_dispatch_module/services/dispatch_service.py
def validate_dispatch(db: Session, dispatch_id: int) -> DispatchIssueValidation:
    validations = {
        "crossmatch_completed": True,      # 配血完成
        "crossmatch_result_valid": True,   # 配血相合
        "crossmatch_result_not_expired": True,  # 配血未过期
        "unit_available": True,           # 血液已分配
        "unit_not_expired": True,         # 血液未过期
        "unit_temperature_ok": True,      # 温度正常
    }
    return DispatchIssueValidation(
        can_issue=all(validations.values()),
        validations=validations
    )
```

---

## 4. 效期FIFO与血型相容性规则

### 4.1 成分血效期标准

| 成分类型 | 英文标识 | 效期 | 储存温度 | 容量范围 |
|----------|----------|------|----------|----------|
| 全血 | WHOLE_BLOOD | 35天 | 2-6℃ | 200/300/400ml |
| 红细胞 | RED_CELLS | 35天 | 2-6℃ | 100/150/200ml |
| 血浆 | PLASMA | 365天 | -25~-15℃ | 100/150/200ml |
| 血小板 | PLATELETS | 5天 | 20-24℃ | 1个治疗量 |
| 冷沉淀 | CRYOPRECIPITATE | 365天 | -25~-15℃ | 20-30ml/袋 |
| 粒细胞 | GRANULOCYTES | 1天 | 20-24℃ | 1个治疗量 |

**配置位置**: [config/settings.py](file:///c:/0601maolitong/mlt55-1/config/settings.py#L25-L38)

### 4.2 FIFO分配算法

```
┌─────────────────────────────────────────────────────────┐
│ 输入: ABO血型, Rh血型, 成分类型, 需求量                   │
└──────────────────┬───────────────────────────────────────┘
                   ↓
┌─────────────────────────────────────────────────────────┐
│ 候选池筛选:                                              │
│   WHERE abo_type = ABO AND rh_type = Rh                  │
│     AND component_type = 成分类型                        │
│     AND status = 'AVAILABLE'                             │
│     AND expiry_date > NOW + 24h (避免即将过期)           │
│     AND temperature_status = 'NORMAL'                    │
└──────────────────┬───────────────────────────────────────┘
                   ↓
┌─────────────────────────────────────────────────────────┐
│ 排序规则:                                                │
│   1. 按 expiry_date 升序 (效期优先)                      │
│   2. 按 created_at 升序 (入库时间优先)                   │
│   3. 按 volume_ml 降序 (大容量优先)                      │
└──────────────────┬───────────────────────────────────────┘
                   ↓
┌─────────────────────────────────────────────────────────┐
│ 分配逻辑:                                                │
│   WHILE 已分配量 < 需求量 AND 还有候选:                  │
│     取排序后的下一袋                                     │
│     IF 本袋血量 ≤ 剩余需求量:                             │
│       全部分配                                           │
│     ELSE:                                                │
│       部分分配 (拆分袋，实际操作中不允许)                 │
│       标记为 ALLOCATED                                   │
│       设置 reservation_holder = 订单号                   │
│       设置 reservation_expires_at = NOW + 4h             │
└─────────────────────────────────────────────────────────┘
```

**实现位置**: [blood_inventory_module/services/inventory_service.py](file:///c:/0601maolitong/mlt55-1/blood_inventory_module/services/inventory_service.py#L67-L128)

### 4.3 血型相容性规则

#### ABO血型相容性矩阵

| 受血者\献血者 | O- | O+ | A- | A+ | B- | B+ | AB- | AB+ |
|--------------|----|----|----|----|----|----|-----|-----|
| O- | ✅ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ |
| O+ | ✅ | ✅ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ |
| A- | ✅ | ❌ | ✅ | ❌ | ❌ | ❌ | ❌ | ❌ |
| A+ | ✅ | ✅ | ✅ | ✅ | ❌ | ❌ | ❌ | ❌ |
| B- | ✅ | ❌ | ❌ | ❌ | ✅ | ❌ | ❌ | ❌ |
| B+ | ✅ | ✅ | ❌ | ❌ | ✅ | ✅ | ❌ | ❌ |
| AB- | ✅ | ❌ | ✅ | ❌ | ✅ | ❌ | ✅ | ❌ |
| AB+ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |

#### Rh血型相容性

| 受血者Rh | 可接受Rh | 备注 |
|----------|----------|------|
| Rh+ | Rh+, Rh- | 紧急时可接受Rh- |
| Rh- | Rh- | 有抗-D抗体时只能Rh- |

#### 紧急情况下的相容性放宽

当库存不足且情况紧急时，可按以下优先级选择替代血液：

1. **首选**: 同型同Rh
2. **次选**: 同型Rh- (Rh+患者)
3. **三选**: O型Rh- (ABO不相容但无抗A/B抗体)
4. **最后**: O型Rh+ (仅男性或无生育计划女性)

**替代逻辑实现**: [blood_inventory_module/services/inventory_service.py](file:///c:/0601maolitong/mlt55-1/blood_inventory_module/services/inventory_service.py#L130-L178)

---

## 5. 退库规则与质量控制

### 5.1 退库原因分类

| 退库原因 | 代码 | 是否可重新入库 | 备注 |
|----------|------|----------------|------|
| 未使用 | UNUSED | 是 | 未打开包装 |
| 患者错误 | WRONG_PATIENT | 否 | 发错患者 |
| 血型错误 | WRONG_BLOOD_TYPE | 否 | 发错血型 |
| 过期 | EXPIRED | 否 | 超过效期 |
| 温度异常 | TEMPERATURE_ABNORMAL | 否 | 冷链中断 |
| 血袋破损 | BAG_DAMAGED | 否 | 包装损坏 |
| 患者拒绝 | PATIENT_REFUSED | 是 | 患者拒绝输血 |
| 输血反应 | TRANSFUSION_REACTION | 否 | 发生不良反应 |
| 其他 | OTHER | 视情况 | 需评估 |

### 5.2 可重新入库判定条件

```python
def can_restock(self) -> bool:
    # 条件1: 退库原因允许
    if self.return_reason in [WRONG_PATIENT, WRONG_BLOOD_TYPE,
                              TEMPERATURE_ABNORMAL, BAG_DAMAGED,
                              TRANSFUSION_REACTION]:
        return False

    # 条件2: 剩余量足够 (≥50ml)
    if self.returned_quantity_ml < 50:
        return False

    # 条件3: 温度符合要求
    if self.temperature_on_return is not None:
        temp_req = {
            "WHOLE_BLOOD": {"min": 2, "max": 10},
            "RED_CELLS": {"min": 2, "max": 10},
            "PLASMA": {"min": -25, "max": -15},
            "PLATELETS": {"min": 20, "max": 24},
        }
        if not (min <= temperature <= max):
            return False

    # 条件4: 出库未超过8小时
    if self.returned_at - self.dispatch.issued_at > timedelta(hours=8):
        return False

    return True
```

**实现位置**: [blood_dispatch_module/models/dispatch.py](file:///c:/0601maolitong/mlt55-1/blood_dispatch_module/models/dispatch.py#L233-L262)

### 5.3 床旁核对8项

输血前必须完成以下8项核对，双人复核：

| 核对项 | 检查内容 | 不通过处理 |
|--------|----------|------------|
| 1. 患者ID | 腕带ID与发血单一致 | 暂停输血，确认患者 |
| 2. 患者姓名 | 腕带姓名与发血单一致 | 暂停输血，确认患者 |
| 3. 血液条码 | 血袋条码与发血单一致 | 暂停输血，核对血液 |
| 4. ABO血型 | 血袋ABO与发血单一致 | 立即停止，更换血液 |
| 5. Rh血型 | 血袋Rh与发血单一致 | 立即停止，更换血液 |
| 6. 成分类型 | 血袋成分与申请一致 | 暂停输血，核对申请 |
| 7. 有效期 | 血液在有效期内 | 立即停止，更换血液 |
| 8. 配血结果 | 配血相合且在有效期 | 立即停止，重新配血 |

**核对状态机**:
- PENDING → IN_PROGRESS → VERIFIED / FAILED / TIMEOUT
- 30分钟内必须完成，否则自动超时
- 可临时锁定15分钟（暂停输血处理其他事情）

**实现位置**: [blood_dispatch_module/models/dispatch.py](file:///c:/0601maolitong/mlt55-1/blood_dispatch_module/models/dispatch.py#L136-L204)

---

## 6. 稀有血型调剂规则

### 6.1 12种稀有血型

| 代码 | 名称 | 人群频率 | 备注 |
|------|------|----------|------|
| RH_NULL | Rh缺失型 | 1/600万 | 恒河猴抗原全部缺失 |
| RH_D_NEGATIVE_WITH_ANTIBODY | Rh阴性含抗体 | 1/1000 | 有抗-D抗体 |
| DUFFY_NULL | Duffy抗原缺失 | 1/1000 | 抗疟原虫感染 |
| KELL_NULL | Kell抗原缺失 | 1/3000 | McLeod综合征 |
| KIDD_NULL | Kidd抗原缺失 | 1/5000 | 溶血性输血反应 |
| BOMBAY | 孟买型 | 1/10万 | 无H抗原 |
| PARA_BOMBAY | 类孟买型 | 1/5万 | 部分H抗原 |
| I_ANTIGEN_NEGATIVE | I抗原阴性 | 罕见 | 冷凝集素综合征 |
| P_ANTIGEN_NEGATIVE | P抗原阴性 | 罕见 | 抗-P抗体 |
| MNS_NULL | MNS抗原缺失 | 罕见 | 抗体产生 |
| RH_CDE_COMPLEX | Rh复合抗体 | 罕见 | 多种Rh抗体 |
| OTHER | 其他稀有血型 | - | 特殊情况 |

### 6.2 调剂优先级

1. **最高优先级**: 同医院紧急抢救
2. **高优先级**: 同城市医院紧急
3. **中优先级**: 同区域医院择期
4. **低优先级**: 跨区域医院择期

### 6.3 调剂审批流程

```
申请医院提交 → 血库值班员初审 → 稀有血型管理员审核
     ↓                   ↓                    ↓
  资料完整?        库存充足?          符合调剂规则?
     ↓ 是              ↓ 是               ↓ 是
批准调配 → 安排运输 → 温度监控 → 到达签收 → 质量确认
```

---

## 附录：关键业务接口清单

### 紧急订单抢占

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/v1/orders` | 创建订血单，自动计算优先级 |
| POST | `/api/v1/orders/{id}/allocate` | 执行FIFO分配，不足时自动抢占 |
| POST | `/api/v1/orders/{id}/preempt` | 手动触发抢占 |
| GET | `/api/v1/inventory/allocations/preempt-candidates` | 查询可抢占候选 |

### 配血约束链校验

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/v1/crossmatch/results` | 录入配血结果 |
| GET | `/api/v1/crossmatch/orders/{id}/summary` | 配血进度汇总 |
| GET | `/api/v1/crossmatch/orders/{id}/issue-eligibility` | 发血资格校验 |
| POST | `/api/v1/dispatches` | 创建发血记录（强制校验约束链） |

### 发血与床旁核对

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/v1/dispatches/{id}/scan` | 扫码核验血液条码 |
| POST | `/api/v1/dispatches/{id}/verify` | 配血/效期/温度二次校验 |
| POST | `/api/v1/dispatches/{id}/issue` | 确认发血出库 |
| POST | `/api/v1/bedside-checks/{id}/start` | 开始床旁核对 |
| PUT | `/api/v1/bedside-checks/{id}` | 逐项核对 |
| POST | `/api/v1/bedside-checks/{id}/complete` | 完成核对（双人复核） |
| POST | `/api/v1/returns` | 创建退血记录 |
| POST | `/api/v1/returns/{id}/restock-decision` | 退库/报废决策 |
