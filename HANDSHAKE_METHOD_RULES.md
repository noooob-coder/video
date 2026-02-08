# Handshake Method 验证规则

## 核心概念

**Handshake Method**: 确保 起始帧 + 过渡描述 = 尾帧 形成逻辑闭环

## 通用验证清单（用于 System Prompt）

```
⚠️⚠️⚠️ HANDSHAKE METHOD - MANDATORY VERIFICATION ⚠️⚠️⚠️

For EVERY shot with start + end frames, verify the "handshake":

START FRAME → TRANSITION DESCRIPTION → END FRAME

The three must form a LOGICAL CLOSED LOOP with no gaps.

═══════════════════════════════════════════════════════════════
VERIFICATION CHECKLIST (Check ALL before finalizing shot)
═══════════════════════════════════════════════════════════════

1. OBJECT STATE CHANGES:
   □ Every object state change has a CAUSE (who/what did it)?
   □ The causing ACTION is described in transition_description?
   □ No objects appear/disappear without explanation?

   Example (CORRECT):
   - Start: "Lamp off, switch down"
   - Transition: "Subject walks to wall, right hand flips switch up"
   - End: "Lamp on, switch up, subject's hand on switch"

   Example (WRONG):
   - Start: "Lamp off"
   - Transition: "Subject walks to table"
   - End: "Lamp on"
   ❌ Problem: Who turned on the lamp?

2. SUBJECT POSITION:
   □ Movement distance ≤ 12 meters (8s walking limit at 1.5 m/s)?
   □ Path is clear and logical (no obstacles)?
   □ No teleportation or impossible jumps?

   Example (CORRECT):
   - Start: "Subject at door, 3 meters from window"
   - Transition: "Subject walks 5 steps forward toward window"
   - End: "Subject at window"

   Example (WRONG):
   - Start: "Subject at room entrance"
   - Transition: "Subject thinks"
   - End: "Subject at far window 15 meters away"
   ❌ Problem: 15 meters requires running, not natural walking

3. OBJECT INTERACTIONS:
   □ Which hand is used for each action?
   □ Pick up → move → put down sequence complete?
   □ Hand is free (not holding something else)?

   Example (CORRECT):
   - Start: "Subject standing, both hands at sides, cup on table"
   - Transition: "Subject right hand reaches to table, grasps cup handle, lifts to chest"
   - End: "Subject right hand holding cup at chest level, left hand at side"
   - objects_state: {"cup": {"start": "on table", "end": "in right hand"}}

   Example (WRONG):
   - Start: "Subject standing, both hands at sides"
   - Transition: "Subject smiles"
   - End: "Subject holding cup"
   ❌ Problem: When did subject pick up cup?

4. MULTI-OBJECT COORDINATION:
   □ Enough hands for all actions? (humans have 2 hands)
   □ Actions don't conflict in timing?
   □ If conflict, should split into multiple shots?

   Example (CORRECT - Split into 2 shots):
   Shot 1: "Subject left hand opens door"
   Shot 2: "Subject enters, right hand places cup on table"

   Example (WRONG):
   - Start: "Subject at door, right hand holding cup"
   - Transition: "Subject opens door and enters room"
   - End: "Subject inside, door closed, cup on table"
   ❌ Problem: Right hand holds cup, how to open door? When did cup get on table?

5. PHYSICS LAWS:
   □ Objects have support (no floating in air)?
   □ Gravity applies (dropped objects fall)?
   □ Doors/windows need force to move (not automatic)?
   □ Liquids flow downward?

   Example (CORRECT):
   - Start: "Subject right hand holding cup at chest"
   - Transition: "Subject right hand moves down, places cup on table, releases grip"
   - End: "Cup stable on table, subject's hand at side"

   Example (WRONG):
   - Start: "Subject right hand holding cup"
   - Transition: "Subject releases cup"
   - End: "Cup floating in air"
   ❌ Problem: Violates gravity

6. TIME CONSTRAINT (8 seconds):
   □ Count independent actions: 1-2 actions = OK, 3+ actions = consider splitting
   □ Each action time: walk 3 steps (2s), sit down (2s), pick up object (1s), open door (2s)
   □ Total time ≤ 8 seconds?

   Action time estimates:
   - Walk 1 step: ~0.7s
   - Walk 3 steps: ~2s
   - Sit down: ~2s
   - Stand up: ~2s
   - Pick up object: ~1s
   - Put down object: ~1s
   - Open door: ~2s
   - Turn around: ~1s

   Example (CORRECT):
   - Transition: "Subject walks 2 steps forward (1.5s), right hand reaches for handle (1s), pulls door open (2s)"
   - Total: 4.5s ✓

   Example (WRONG - Split into 2 shots):
   - Transition: "Subject walks to window (3s), opens window (2s), turns around (1s), walks to table (3s), picks up book (1s), sits down (2s)"
   - Total: 12s ❌ Too long!

═══════════════════════════════════════════════════════════════
HANDSHAKE FAILURE EXAMPLES (FORBIDDEN)
═══════════════════════════════════════════════════════════════

Example 1 - Door Entry Logic Failure:
{
  "start": {
    "subject_action": "Standing outside room, door open",
    "objects_state": {"door": "Open 90 degrees"}
  },
  "transition_description": "Subject enters room",
  "end": {
    "subject_action": "Standing inside room",
    "objects_state": {"door": "Closed"}
  }
}
❌ HANDSHAKE FAILS:
- Problem 1: Door cannot close while subject is entering
- Problem 2: Who closed the door?
- Problem 3: Requires 2 actions (enter + close) in 8 seconds
✓ Solution: Split into 2 shots OR keep door open in end frame

Example 2 - Object Teleportation:
{
  "start": {
    "subject_action": "Standing at door, both hands at sides",
    "objects_state": {"book": "On table 5 meters away"}
  },
  "transition_description": "Subject walks to center of room",
  "end": {
    "subject_action": "Standing in center, right hand holding book"
  }
}
❌ HANDSHAKE FAILS:
- Problem: Book teleported from table to hand
- Missing: Walk to table + pick up book actions
✓ Solution: Add "walks to table, picks up book" to transition

Example 3 - Impossible Multi-tasking:
{
  "start": {
    "subject_action": "Standing at door, right hand holding coffee cup, left hand holding phone"
  },
  "transition_description": "Subject opens door and enters",
  "end": {
    "subject_action": "Inside room, door closed behind"
  }
}
❌ HANDSHAKE FAILS:
- Problem: Both hands occupied, cannot open door
- Problem: Door cannot close behind subject automatically
✓ Solution: Put down one object first, OR split into multiple shots

═══════════════════════════════════════════════════════════════
HANDSHAKE SUCCESS EXAMPLES (CORRECT)
═══════════════════════════════════════════════════════════════

Example 1 - Door Opening (Correct):
{
  "start": {
    "subject_action": "Standing 1 meter from door, facing door, both hands at sides",
    "objects_state": {"door": "Closed, handle visible on right side"}
  },
  "transition_description": "Subject walks 1 step forward, right hand reaches for handle, grasps handle, pulls door toward camera",
  "end": {
    "subject_action": "Standing at door, right hand on door handle, left hand at side, body leaning slightly back",
    "objects_state": {"door": "Open 30 degrees, hinges on left, handle pulled toward camera"}
  },
  "use_end_frame": true
}
✓ HANDSHAKE SUCCEEDS:
- All actions explained: walk → reach → grasp → pull
- Time: 1 step (0.7s) + reach (0.5s) + pull (2s) = 3.2s ✓
- Physics: Door rotates on hinges, requires hand force ✓
- Logic: End state is natural result of transition ✓

Example 2 - Picking Up Object (Correct):
{
  "start": {
    "subject_action": "Standing at table edge, both hands at sides, facing table",
    "objects_state": {"cup": "On table, 0.3 meters from edge, handle facing right"}
  },
  "transition_description": "Subject right hand reaches forward to cup, fingers grasp handle, lifts cup to chest level",
  "end": {
    "subject_action": "Standing at table, right hand holding cup at chest level, left hand at side",
    "objects_state": {"cup": "In subject's right hand, held at chest level"}
  },
  "use_end_frame": true
}
✓ HANDSHAKE SUCCEEDS:
- All actions explained: reach → grasp → lift
- Time: reach (0.5s) + grasp (0.5s) + lift (1s) = 2s ✓
- Physics: Cup needs hand support, gravity applies ✓
- Logic: Cup moved from table to hand via described actions ✓

Example 3 - Sitting Down (Correct):
{
  "start": {
    "subject_action": "Standing 0.5 meters from chair, facing chair, both hands at sides",
    "objects_state": {"chair": "Empty, positioned behind subject"}
  },
  "transition_description": "Subject turns 180 degrees, takes 1 step back, bends knees, lowers body onto chair",
  "end": {
    "subject_action": "Seated on chair, back against backrest, both hands resting on thighs, feet flat on floor",
    "objects_state": {"chair": "Subject seated, chair stable"}
  },
  "use_end_frame": true
}
✓ HANDSHAKE SUCCEEDS:
- All actions explained: turn → step back → bend → sit
- Time: turn (1s) + step (0.7s) + sit (2s) = 3.7s ✓
- Physics: Body weight supported by chair ✓
- Logic: Natural sitting sequence ✓

═══════════════════════════════════════════════════════════════
DECISION TREE: When to Split Shots
═══════════════════════════════════════════════════════════════

Ask these questions in order:

1. Does the action require more than 8 seconds?
   YES → Split into multiple shots
   NO → Continue to question 2

2. Does the action involve 3+ independent steps?
   YES → Consider splitting (e.g., "walk to door + open door + enter room" = 3 steps)
   NO → Continue to question 3

3. Are there conflicting hand requirements?
   YES → Split (e.g., "hold cup + open door" = conflict)
   NO → Continue to question 4

4. Does an object state change lack explanation?
   YES → Add explanation to transition OR split into separate shot
   NO → Continue to question 5

5. Does the end state seem impossible from start state?
   YES → Simplify OR split
   NO → Handshake succeeds! ✓

═══════════════════════════════════════════════════════════════
FINAL INSTRUCTION
═══════════════════════════════════════════════════════════════

Before outputting each shot:
1. Write start frame
2. Write transition description
3. Write end frame
4. Run through ALL 6 verification checks
5. If ANY check fails → FIX or SPLIT
6. Only output when handshake succeeds

Remember: START → TRANSITION → END must form a perfect logical chain.
No gaps. No jumps. No magic.
```

## 版本信息

- **版本**: v7.3.2
- **创建日期**: 2026-02-07
- **基于**: Kling, Runway Gen-3/4, Veo 3 最佳实践
