# Artificial Civilization v3.6 — Primary Action Audit / 主行动审计

## 中文

本版基于 v3.5，修复 Godot 服务端将 Counter 当成列表切片的错误，并新增主行动审计。每次由学习策略执行的主行动会记录意图、基础动作、状态、原因、能量变化、位置变化、库存变化及学习反馈。原有技能执行审计仍然保留。

**范围限制：** 这不是完整统一的世界行动结算。生态、贸易、教学、建造等旧版后台行为可能在主行动之外发生。不得将 `primary_actions` 当作所有世界行动的数量。

### 运行

```bash
python run_v36.py --steps 150 --seed 42
python server_v36.py --width 128 --height 128 --agents 30
python -m pytest -q
```

在 Godot 4 打开 `godot_v09/project.godot`。WebSocket 状态新增 `recent_primary_actions`、`primary_action_metrics` 和每个 NPC 的 `primary_history`。现有 Godot 面板不一定显示所有新增字段。

### 输出

`results/v36/summary.json`、`primary_actions.json/.csv`、`skill_outcomes.json/.csv`。

## English

This release extends v3.5 with a per-agent primary-action audit and fixes a bridge bug where a Counter was sliced as if it were a list. Audited fields include intent, action, status, reason, energy, position, inventory changes, and learning feedback. Skill-executor audit remains separate.

**Scope:** This is not a globally unified action settlement engine. Legacy ecology, trade, teaching and construction may still execute outside the primary-action path. Do not interpret the audit as covering every world action.

Run `python run_v36.py --steps 150 --seed 42`, or start `python server_v36.py` and open the existing Godot project. See exported JSON and CSV in `results/v36/`.
