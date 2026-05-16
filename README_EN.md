# Life Support Equipment Emergency Borrowing Path Optimizer

## Project Overview

ICU/operating rooms frequently encounter cross-department borrowing scenarios for ECMO/CRRT/ventilators. The borrowing approval process requires four-layer sign-off: "Requesting Department → Equipment科 → Source Department → Medical Affairs Office," making actual waiting time unpredictable. This tool takes the equipment's current location and borrowing urgency as input, solves for the optimal borrowing path with minimum sign-off steps, and outputs a CLI dynamic scheduling flow with median waiting time标注 at each node.

## Features

- **Smart Path Solving**: Models the borrowing process as a weighted directed graph, solving optimal borrowing paths based on historical waiting time data
- **Urgency-Aware**: Supports four urgency levels (critical/urgent/normal/low), automatically adjusting path selection strategy
- **Equipment Status Filtering**: Automatically filters unavailable equipment (on loan/maintenance), providing estimated return times
- **Visualized Scheduling Flow**: Rich library renders ASCII Gantt chart, clearly displaying waiting times at each node
- **CSV Export**: Supports exporting borrowing plans to CSV for archiving and distribution

## Target Users

- ICU Nurse Manager
- Operating Room Coordinator
- Equipment Department Scheduler

## Tech Stack

- Python 3.10+
- Rich (CLI rendering)
- PyYAML (configuration file parsing)
- Dijkstra Shortest Path Algorithm

## Directory Structure

```
equipment-borrow-optimizer/
├── README.md
├── buymeacoffee.png
├── .gitignore
├── requirements.txt
├── run.py
├── src/
│   ├── __init__.py
│   ├── data_loader.py    # Data loading module
│   ├── graph_model.py   # Graph modeling module
│   ├── path_solver.py    # Path solver
│   ├── cli_output.py    # CLI output module
│   └── main.py          # Main entry point
├── data/
│   ├── config.yaml           # Sign-off path configuration
│   ├── equipment_status.csv  # Equipment status data
│   └── borrowing_history.csv # Historical borrowing records
└── tests/
    ├── test_data_loader.py
    ├── test_graph_model.py
    ├── test_path_solver.py
    └── test_integration.py
```

## Installation

```bash
pip install -r requirements.txt
```

## Usage

### List All Equipment

```bash
python run.py --list-equipment
python run.py --list-equipment ICU  # Filter ICU department equipment
```

### Initiate Borrowing Request

```bash
python run.py --equipment-id E001 --requestor ICU --target OR --urgency urgent
```

### View All Feasible Paths

```bash
python run.py --equipment-id E001 --requestor ICU --target OR --all-paths
```

### Export Borrowing Plan

```bash
python run.py --equipment-id E001 --requestor ICU --target OR --urgency urgent --export
```

## Configuration File Description

### config.yaml

```yaml
workflows:
  - name: default
    from_node: Requesting Department
    to_node: Equipment Department
    avg_wait_hours: 2

nodes:
  - id: ICU
    name: Intensive Care Unit
    type: dept
    timeout_hours: 4
  - id: OR
    name: Operating Room
    type: dept
    timeout_hours: 2

timeouts:
  default: 24
  critical: 2
```

### equipment_status.csv Fields

| Field | Description |
|-------|-------------|
| equipment_id | Equipment unique identifier |
| equipment_name | Equipment name |
| equipment_type | Equipment type (ECMO/CRRT/ventilator/other) |
| current_location | Current department |
| status | Status (available/on_loan/maintenance) |
| last_return_time | Most recent return time |

### borrowing_history.csv Fields

| Field | Description |
|-------|-------------|
| record_id | Record ID |
| equipment_id | Equipment ID |
| requestor_dept | Requesting department |
| target_dept | Target department |
| request_time | Request time |
| node_sequence | Node sequence (comma-separated) |
| node_wait_times | Waiting time at each node (comma-separated) |
| total_wait_time | Total waiting time |
| completion_time | Completion time |
| outcome | Result (success/rejected/timeout) |

## Output Example

```
Borrowing Plan - ECMO E001
Requesting Department: ICU → Target Department: Operating Room
Urgency Level: urgent

Path Gantt Chart:
─────────────────────────────────────────────────────────
Node             Wait Time    Entry Time    Exit Time
─────────────────────────────────────────────────────────
ICU              0.0h         10:00          10:00
  ↓
Equipment Dept   2.5h         10:00          12:30
  ↓
Operating Room   1.0h         12:30          13:30
  ↓
Medical Affairs  3.0h         13:30          16:30
─────────────────────────────────────────────────────────

Total Wait Time: 6.5h | Total Sign-off Steps: 4
Estimated Equipment Arrival Time: 16:30
```