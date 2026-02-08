#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
应用 Handshake Method 到 beat_breakdown_generator.py
v7.3.2 - 安全修改版本
"""

import re

file_path = r"c:\Users\46572\video\src\script_generator\beat_breakdown_generator.py"

# 读取文件
with open(file_path, 'r', encoding='utf-8') as f:
    content = f.read()

# ============================================================
# 修改 1: 导入 JSONScriptParser
# ============================================================
content = content.replace(
    'from .stage3_script.script_parser import ChineseScriptParser',
    'from .stage3_script.json_script_parser import JSONScriptParser'
)

# ============================================================
# 修改 2: 使用 JSONScriptParser
# ============================================================
content = content.replace(
    'self._script_parser = script_parser or ChineseScriptParser()',
    'self._script_parser = script_parser or JSONScriptParser()'
)

# ============================================================
# 修改 3: 在类定义之前添加 Handshake Method 常量
# ============================================================

HANDSHAKE_RULES = '''
# ============================================================
# Handshake Method 验证规则 (v7.3.2)
# 基于 Kling, Runway Gen-3/4, Veo 3 最佳实践
# ============================================================

HANDSHAKE_METHOD_RULES = """
⚠️⚠️⚠️ HANDSHAKE METHOD - MANDATORY VERIFICATION ⚠️⚠️⚠️

For EVERY shot with start + end frames, verify the "handshake":

START FRAME → TRANSITION DESCRIPTION → END FRAME

The three must form a LOGICAL CLOSED LOOP with no gaps.

VERIFICATION CHECKLIST (Check ALL before finalizing shot):

1. OBJECT STATE CHANGES:
   □ Every object state change has a CAUSE (who/what did it)?
   □ The causing ACTION is described in transition_description?

2. SUBJECT POSITION:
   □ Movement distance ≤ 12 meters (8s walking limit)?
   □ Path is clear and logical?

3. OBJECT INTERACTIONS:
   □ Which hand is used for each action?
   □ Pick up → move → put down sequence complete?

4. MULTI-OBJECT COORDINATION:
   □ Enough hands for all actions? (humans have 2 hands)
   □ Actions don't conflict in timing?

5. PHYSICS LAWS:
   □ Objects have support (no floating)?
   □ Gravity applies?
   □ Doors/windows need force to move?

6. TIME CONSTRAINT (8 seconds):
   □ Count actions: 1-2 actions = OK, 3+ actions = consider splitting
   □ Total time ≤ 8 seconds?

HANDSHAKE FAILURE EXAMPLES (FORBIDDEN):

Example 1 - Door Entry Logic Failure:
- Start: "Door open, subject outside"
- Transition: "Subject enters room"
- End: "Door closed, subject inside"
❌ Problem: Door cannot close while entering + Who closed it?
✓ Solution: Keep door open in end frame OR split into 2 shots

Example 2 - Object Teleportation:
- Start: "Subject at door, book on table 5m away"
- Transition: "Subject walks to center"
- End: "Subject holding book"
❌ Problem: Book teleported from table to hand
✓ Solution: Add "walks to table, picks up book" to transition

Example 3 - Impossible Multi-tasking:
- Start: "Subject at door, both hands holding objects"
- Transition: "Subject opens door"
- End: "Inside room, door closed"
❌ Problem: Both hands occupied, cannot open door
✓ Solution: Put down one object first OR split shots

HANDSHAKE SUCCESS EXAMPLES (CORRECT):

Example 1 - Door Opening:
- Start: "Door closed, subject 1m away, both hands at sides"
- Transition: "Subject walks 1 step forward, right hand reaches for handle, pulls door open"
- End: "Door open 30°, subject's right hand on handle"
✓ All actions explained, time OK, physics OK, logic OK

Example 2 - Picking Up Object:
- Start: "Subject at table, both hands at sides, cup on table"
- Transition: "Subject right hand reaches to cup, grasps handle, lifts to chest"
- End: "Subject right hand holding cup at chest level"
✓ All actions explained, time OK, physics OK, logic OK

DECISION TREE - When to Split Shots:

1. Action requires >8 seconds? → Split
2. Involves 3+ independent steps? → Consider splitting
3. Conflicting hand requirements? → Split
4. Object state change lacks explanation? → Add explanation OR split
5. End state seems impossible from start? → Simplify OR split

FINAL INSTRUCTION:
Before outputting each shot, run through ALL 6 checks.
If ANY check fails → FIX or SPLIT.
Only output when handshake succeeds.

Remember: START → TRANSITION → END must form a perfect logical chain.
No gaps. No jumps. No magic.
"""

'''

# 在 class 定义之前插入常量
class_pattern = r'(from \.stage3_script\.json_script_parser import JSONScriptParser\n\n)(class BeatBreakdownGenerator)'
content = re.sub(class_pattern, r'\1' + HANDSHAKE_RULES + r'\n\2', content)

# ============================================================
# 修改 4: 在 System Prompt 中引用 Handshake Method
# ============================================================

# 找到 "DECISION RULES" 部分并在其后添加 Handshake Method
decision_rules_pattern = r'(⚠️ DEFAULT TO YES: Use "No" ONLY for extreme cases.*?\n\n)'

handshake_reference = r'''\1{HANDSHAKE_METHOD_RULES}

'''

content = re.sub(decision_rules_pattern, handshake_reference, content, flags=re.DOTALL)

# 写回文件
with open(file_path, 'w', encoding='utf-8') as f:
    f.write(content)

print("Modifications completed:")
print("  - Import JSONScriptParser")
print("  - Use JSONScriptParser")
print("  - Add Handshake Method constants")
print("  - Reference Handshake Method in System Prompt")
