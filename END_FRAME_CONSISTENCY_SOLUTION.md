# 尾帧逻辑一致性解决方案

## 问题描述

用户提出了关于首尾帧逻辑一致性的关键问题：

**问题示例**：
- 起始帧：门开着
- 尾帧：人还在门外
- 结果：8秒视频中出现逻辑矛盾（人应该进门，但门开了人却还在外面）

**核心问题**：
1. 是否所有镜头都需要尾帧？
2. 如何确保首尾帧之间的逻辑一致性？
3. 如何避免物理上不可能的状态变化？

---

## 解决方案：五层验证机制

### 1. 物理可达性验证（Physical Reachability）

**8秒约束规则**：

| 动作类型 | 是否可达 | 说明 |
|---------|---------|------|
| 走 3-5 步（2-4米） | ✅ 可达 | 自然步行速度 |
| 从站立到坐下 | ✅ 可达 | 单一动作 |
| 开门并跨过门槛 | ✅ 可达 | 两步动作 |
| 拿起物品并查看 | ✅ 可达 | 简单交互 |
| 走过大房间（>10米） | ❌ 不可达 | 需要跑步，不自然 |
| 复杂多步骤动作 | ❌ 不可达 | 超过8秒 |

**验证清单**：
- [ ] 动作能否在8秒内以自然速度完成？
- [ ] 移动距离是否合理（<10米）？
- [ ] 是否只需要1-2个步骤，而非复杂序列？

---

### 2. 因果逻辑验证（Causal Logic）

**正确示例**：
```
起始帧：
- 门：关闭状态，把手可见
- 人物：站在门前1米，右手在身侧

尾帧：
- 门：打开45度，铰链在左侧
- 人物：右手握住门把手，身体前倾

过渡描述：
"人物向前走一步，右手伸向把手，向镜头方向拉开门"
```

**错误示例（禁止）**：
```
起始帧：
- 门：打开状态
- 人物：站在门外

尾帧：
- 门：关闭状态
- 人物：站在房间内

问题：门无法在人进入后自动关闭，这需要两个独立动作
```

**验证清单**：
- [ ] 尾帧状态是起始帧的逻辑结果吗？
- [ ] 过渡描述解释了"如何"发生变化吗？
- [ ] 是否存在不可能的状态变化？

---

### 3. 物体状态一致性（Object State Consistency）

**规则**：
- 起始帧中提到的所有物体，必须在尾帧中有一致的状态
- 如果物体状态改变，过渡描述必须解释"如何"改变
- 如果物体不改变，起始和尾帧状态必须完全相同

**正确示例**：
```json
{
  "frames": {
    "start": {
      "objects_state": {
        "door": "关闭，把手在右侧可见",
        "chair": "空置，位于人物身后"
      }
    },
    "end": {
      "objects_state": {
        "door": "打开45度，铰链在左侧",
        "chair": "空置，位于人物身后（未改变）"
      }
    }
  },
  "transition_description": "人物伸手抓住把手，向镜头方向拉开门"
}
```

**错误示例（禁止）**：
```json
{
  "frames": {
    "start": {
      "objects_state": {"door": "关闭"}
    },
    "end": {
      "objects_state": {"door": "关闭"}
    }
  },
  "subject_action": "走过门口"
}
// 问题：无法穿过关闭的门
```

**验证清单**：
- [ ] 起始帧的所有物体是否也在尾帧中？
- [ ] 物体状态变化是否遵循物理规律？
- [ ] 如果物体不变，状态是否完全相同？

---

### 4. 人物位置连续性（Subject Position Continuity）

**规则**：
- 尾帧中人物的位置必须从起始位置在8秒内可达
- 如果人物移动，必须指定精确的距离和方向
- 禁止瞬移或不可能的跳跃

**正确示例**：
```
"人物向前走3步（约2米）朝向窗户"
```

**错误示例**：
```
起始：站在房间入口
尾帧：站在15米外的窗户旁
// 问题：15米需要跑步，不是自然行走
```

**验证清单**：
- [ ] 人物能否在8秒内从起始位置到达尾帧位置？
- [ ] 移动方向和距离是否明确指定？
- [ ] 是否存在瞬移或不可能的跳跃？

---

### 5. 过渡描述准确性（Transition Description Accuracy）

**规则**：
- 必须匹配起始帧和尾帧之间的差异
- 必须指定精确的动作（不能模糊如"自然移动"）
- 必须在8秒内可实现

**正确示例**：
```
"人物向前走1步，右手伸向门把手，向镜头方向拉开门30度"
```

**错误示例**：
```
"人物自然地移动到房间另一侧"  // 太模糊
"人物跑过房间，跳上桌子，打开窗户"  // 太复杂，超过8秒
```

**验证清单**：
- [ ] 是否匹配起始和尾帧的差异？
- [ ] 是否指定了精确动作（非模糊描述）？
- [ ] 是否在8秒内可实现？

---

## 何时不使用尾帧（use_end_frame = false）

**适用场景**：
1. 动作需要 >8秒 才能自然完成
2. 移动距离 >10米
3. 复杂多阶段动作（如"做饭"、"打扫整个房间"）

**在这些情况下**：
- 设置 `use_end_frame = false`
- 让 Veo 3.1 Pro 自然插值，不使用尾帧约束
- 避免强制不自然的状态变化

---

## 实施建议

### 方案1：在 System Prompt 中添加验证清单（推荐）

在 `beat_breakdown_generator.py` 的 System Prompt 中添加：

```python
⚠️ MANDATORY VERIFICATION CHECKLIST (Check BEFORE outputting each shot):

For EVERY shot where use_end_frame = true, verify:

□ PHYSICAL REACHABILITY:
  - Can the action complete in 8 seconds at natural speed?
  - Is the movement distance reasonable (<10 meters)?
  - Does the action require only 1-2 steps, not complex sequences?

□ CAUSAL LOGIC:
  - Is end frame state a logical result of start frame state?
  - Does transition_description explain HOW the change happens?
  - Are there any impossible state changes?

□ OBJECT STATE CONSISTENCY:
  - Are ALL objects in start.objects_state also in end.objects_state?
  - Do object state changes follow physical rules?
  - If object doesn't change, is state identical in start and end?

□ SUBJECT POSITION CONTINUITY:
  - Can subject reach end position from start position in 8 seconds?
  - Is movement direction and distance specified clearly?
  - No teleportation or impossible jumps?

□ TRANSITION DESCRIPTION ACCURACY:
  - Does it match the difference between start and end frames?
  - Does it specify exact actions (not vague like "moves naturally")?
  - Is it achievable in 8 seconds?

If ANY checkbox fails, either:
- Simplify the action to make it achievable in 8 seconds, OR
- Set use_end_frame = false and let Veo interpolate naturally
```

### 方案2：后处理验证（可选）

创建一个验证器类，在生成分镜后检查逻辑一致性：

```python
class ShotConsistencyValidator:
    def validate_shot(self, shot: ShotData) -> List[str]:
        """验证单个镜头的逻辑一致性，返回错误列表"""
        errors = []

        if shot.use_end_frame:
            # 检查物理可达性
            if self._estimate_action_time(shot) > 8:
                errors.append("动作超过8秒")

            # 检查物体状态一致性
            start_objects = set(shot.start_objects_state.keys())
            end_objects = set(shot.end_objects_state.keys())
            if start_objects != end_objects:
                errors.append(f"物体不一致: {start_objects ^ end_objects}")

        return errors
```

### 方案3：示例驱动学习（最简单）

在 System Prompt 中添加更多正确和错误的示例，让 LLM 通过示例学习：

```
CORRECT EXAMPLES (Logically Consistent):

Example 1 - Door Entry:
{
  "shot_type": "dynamic",
  "use_end_frame": true,
  "frames": {
    "start": {
      "subject_action": "Standing 1 meter from door, both hands at sides",
      "objects_state": {"door": "Closed, handle visible"}
    },
    "end": {
      "subject_action": "Right hand on door handle, leaning forward",
      "objects_state": {"door": "Open 30 degrees, hinges on left"}
    }
  },
  "transition_description": "Subject walks forward, reaches for handle, pulls door open"
}

WRONG EXAMPLES (Logically Inconsistent - FORBIDDEN):

Example 1 - Impossible Door State:
{
  "frames": {
    "start": {"objects_state": {"door": "Open"}},
    "end": {"objects_state": {"door": "Closed"}, "subject_action": "Inside room"}
  }
}
❌ PROBLEM: Door cannot close behind subject in 8 seconds
```

---

## 总结

**核心原则**：
1. ✅ 默认使用尾帧（`use_end_frame = true`），只在极端情况下设为 false
2. ✅ 每个镜头生成前进行五层验证
3. ✅ 如果任何验证失败，简化动作或取消尾帧约束
4. ✅ 过渡描述必须精确、可实现、符合物理规律

**预期效果**：
- 消除逻辑矛盾（如门的例子）
- 确保所有状态变化在8秒内可实现
- 提高视频生成的自然度和连贯性
- 减少 Veo 3.1 Pro 生成的怪异插值

---

## 下一步行动

1. **立即实施**：在 `beat_breakdown_generator.py` 的 System Prompt 中添加验证清单
2. **测试验证**：生成几个测试分镜，检查 LLM 是否遵守验证规则
3. **迭代优化**：根据实际生成结果调整验证规则的严格程度
4. **可选增强**：如果 LLM 仍然生成不一致的镜头，添加后处理验证器

---

**文档版本**: v7.3.1
**创建日期**: 2026-02-07
**相关文件**: `src/script_generator/beat_breakdown_generator.py`
