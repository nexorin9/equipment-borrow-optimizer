# 生命支持设备紧急借用路径优化器

## 项目简介

ICU/手术室经常出现 ECMO/CRRT/呼吸机跨科借用场景，借用审批需经过「使用科室→设备科→对方科室→医务科」四层会签，实际等待时间不可控。本工具输入设备当前位置和借用急迫程度，求解最少会签步数的最优借用路径，输出 CLI 动态调度流，标注每个节点的等待时间中位数。

## 功能说明

- **智能路径求解**：将借用流程建模为加权有向图，基于历史等待时间数据求最优借用路径
- **急迫程度感知**：支持 critical/urgent/normal/low 四种急迫程度，自动调整路径选择策略
- **设备状态过滤**：自动过滤不可用设备（借出中/维护中），提供预计归还时间
- **可视化调度流**：Rich 库渲染 ASCII 甘特图，清晰展示各节点等待时间
- **CSV 导出**：支持将借用计划导出为 CSV 便于存档和分发

## 目标用户

- ICU 护士长
- 手术室协调员
- 设备科调度员

## 技术栈

- Python 3.10+
- Rich（CLI 渲染）
- PyYAML（配置文件解析）
- Dijkstra 最短路径算法

## 目录结构

```
equipment-borrow-optimizer/
├── README.md
├── buymeacoffee.png
├── .gitignore
├── requirements.txt
├── run.py
├── src/
│   ├── __init__.py
│   ├── data_loader.py    # 数据加载模块
│   ├── graph_model.py   # 图建模模块
│   ├── path_solver.py   # 路径求解器
│   ├── cli_output.py    # CLI 输出模块
│   └── main.py          # 主入口
├── data/
│   ├── config.yaml           # 会签路径配置
│   ├── equipment_status.csv  # 设备状态数据
│   └── borrowing_history.csv # 历史借用记录
└── tests/
    ├── test_data_loader.py
    ├── test_graph_model.py
    ├── test_path_solver.py
    └── test_integration.py
```

## 依赖安装

```bash
pip install -r requirements.txt
```

## 使用方法

### 列出所有设备

```bash
python run.py --list-equipment
python run.py --list-equipment ICU  # 过滤 ICU 科室的设备
```

### 发起借用请求

```bash
python run.py --equipment-id E001 --requestor ICU --target OR --urgency urgent
```

### 查看所有可行路径

```bash
python run.py --equipment-id E001 --requestor ICU --target OR --all-paths
```

### 导出借用计划

```bash
python run.py --equipment-id E001 --requestor ICU --target OR --urgency urgent --export
```

## 配置文件说明

### config.yaml

```yaml
workflows:
  - name: default
    from_node: 使用科室
    to_node: 设备科
    avg_wait_hours: 2

nodes:
  - id: ICU
    name: 重症医学科
    type: dept
    timeout_hours: 4
  - id: OR
    name: 手术室
    type: dept
    timeout_hours: 2

timeouts:
  default: 24
  critical: 2
```

### equipment_status.csv 字段

| 字段 | 说明 |
|------|------|
| equipment_id | 设备唯一标识 |
| equipment_name | 设备名称 |
| equipment_type | 设备类型（ECMO/CRRT/呼吸机/其他） |
| current_location | 当前所在科室 |
| status | 状态（available/on_loan/maintenance） |
| last_return_time | 最近归还时间 |

### borrowing_history.csv 字段

| 字段 | 说明 |
|------|------|
| record_id | 记录ID |
| equipment_id | 设备ID |
| requestor_dept | 申请科室 |
| target_dept | 目标科室 |
| request_time | 申请时间 |
| node_sequence | 节点序列（逗号分隔） |
| node_wait_times | 各节点等待时间（逗号分隔） |
| total_wait_time | 总等待时间 |
| completion_time | 完成时间 |
| outcome | 结果（success/rejected/timeout） |

## 输出示例

```
借用计划 - ECMO E001
申请科室: ICU → 目标科室: 手术室
急迫程度: urgent

路径甘特图:
─────────────────────────────────────────────────────────
节点           等待时间    进入时间      离开时间
─────────────────────────────────────────────────────────
ICU            0.0h        10:00         10:00
  ↓
设备科          2.5h        10:00         12:30
  ↓
手术室          1.0h        12:30         13:30
  ↓
医务科          3.0h        13:30         16:30
─────────────────────────────────────────────────────────

总等待时间: 6.5h | 总会签步数: 4步
预计设备到位时间: 16:30
```

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |