"""
提示词长度和冗余分析脚本
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))

# 分析 CompleteFrameGenerator 的提示词
print("="*60)
print("1. CompleteFrameGenerator 首帧提示词分析")
print("="*60)

# 模拟一个简单的提示词
subject = "A young woman in elegant dress"
environment = "Theater stage with red curtains"
relationship = "Standing center stage"
visual_desc = "Warm spotlight, dramatic atmosphere"
optical_rig = "35mm lens, f/2.8"
tri_axis = "Static shot"
narrative_intent = "Introduce the performer"
frame_intention = "Confident pose"
subject_action = "Standing with hands at sides"
camera_offset = "5% left, 3% above"

# 参考图部分（最长的部分）
reference_section = """
═══════════════════════════════════════════════════════════════
⚠️⚠️⚠️ CRITICAL: REFERENCE IMAGES FOR CONSISTENCY ⚠️⚠️⚠️
═══════════════════════════════════════════════════════════════

SUBJECT REFERENCE (Four-View) - ⚠️⚠️⚠️ HIGHEST PRIORITY ⚠️⚠️⚠️:
- Match the subject's appearance, clothing, and features EXACTLY
- Maintain consistent proportions and details
- The subject MUST look identical to the reference
- CLOTHING: Same colors, same style, same accessories
- FACE: Same facial features, same hairstyle, same expression style
- BODY: Same build, same proportions
- This reference OVERRIDES any conflicting descriptions

ENVIRONMENT REFERENCE (Scene) - CRITICAL FOR CONSISTENCY:
- Scene: Theater Stage
- Description: Red curtains, wooden floor, spotlights
- Background People: Audience members (50-100 people)

⚠️ YOU MUST REPLICATE THE EXACT SAME ENVIRONMENT FROM THE REFERENCE IMAGE:
- SAME architectural elements (walls, ceiling, floor, stage, seats)
- SAME lighting setup (spotlights, ambient light, shadows)
- SAME color palette and atmosphere
- SAME props and furniture positions

⚠️ BACKGROUND PEOPLE REQUIREMENT:
- This scene has background people: Audience members
- You MUST include background people matching the reference image
- Same density, same general arrangement, same attire style
- Background people should be slightly out of focus

❌ DO NOT:
- Change the environment layout
- Add or remove background people (follow the BACKGROUND setting above)
- Alter the lighting direction or color temperature
- Modify the architectural style

✅ The generated frame should look like it was shot in the EXACT SAME LOCATION as the reference.
"""

# 背景元素部分
background_elements_section = """
═══════════════════════════════════════════════════════════════
⚠️ BACKGROUND ELEMENTS CONSISTENCY (v7.5 Intelligent)
═══════════════════════════════════════════════════════════════

This shot belongs to scene "Theater Stage" (theater_stage_001).
The following background elements MUST be present:

PEOPLE [critical]: Audience members seated in rows
→ Consistency: must-match
→ Reasoning: Defines the theater scene identity

FURNITURE [high]: Theater seats arranged in rows
→ Consistency: should-match
→ Reasoning: Essential for scene recognition
→ Position: Facing the stage

⚠️ CRITICAL: These elements MUST match the scene reference image.
⚠️ Pay special attention to CRITICAL elements - they define the scene identity.
⚠️ Ensure all HIGH importance elements are clearly visible.
"""

# 质量要求部分
quality_section = """
═══════════════════════════════════════════════════════════════
⚠️ MANDATORY STYLE: PHOTOREALISTIC ONLY
═══════════════════════════════════════════════════════════════

This workflow REQUIRES photorealistic style. DO NOT use:
❌ Anime, manga, cartoon, or illustrated styles
❌ Stylized, cel-shaded, or 2D animation aesthetics

REQUIRED: Realistic textures, natural lighting,
photographic quality, cinema-grade rendering.

═══════════════════════════════════════════════════════════════
⚠️⚠️⚠️ CRITICAL REQUIREMENTS ⚠️⚠️⚠️
═══════════════════════════════════════════════════════════════

1. COMPOSITION:
   ✓ Subject naturally integrated into the environment
   ✓ Correct scale and perspective
   ✓ Professional cinematography framing
   ✓ 16:9 aspect ratio

2. LIGHTING:
   ✓ Consistent lighting between subject and environment
   ✓ Natural shadows from subject onto environment
   ✓ Appropriate ambient lighting for the scene
   ✓ Cinema-quality lighting setup

3. SUBJECT CONSISTENCY:
   ✓ If reference provided, match subject appearance EXACTLY
   ✓ Maintain consistent clothing, features, proportions
   ✓ Match the EXACT pose/gesture specified in Subject Action field
   ✓ Follow the pose description precisely - if it says "hands at sides", do NOT add gestures

4. ENVIRONMENT CONSISTENCY:
   ✓ If reference provided, match environment style
   ✓ Consistent color palette and atmosphere
   ✓ Appropriate depth and detail

5. VISUAL QUALITY:
   ✓ PHOTOREALISTIC, cinema-quality
   ✓ High resolution, sharp details
   ✓ Professional film production aesthetic
   ✓ No artifacts or inconsistencies

OUTPUT: One high-quality PHOTOREALISTIC cinematic frame with subject naturally placed in the environment.
"""

# 组合完整提示词
full_prompt = f"""Generate a COMPLETE CINEMATIC FRAME with subject and environment together.

═══════════════════════════════════════════════════════════════
STARTING FRAME
═══════════════════════════════════════════════════════════════

SUBJECT:
{subject}

SUBJECT ACTION/STATE:
{subject_action}

ENVIRONMENT:
{environment}

SUBJECT-ENVIRONMENT RELATIONSHIP:
{relationship}

VISUAL DESCRIPTION:
{visual_desc}

CAMERA/OPTICAL RIG:
{optical_rig}

CAMERA MOVEMENT CONTEXT:
{tri_axis}

NARRATIVE INTENT:
{narrative_intent}

FRAME INTENTION:
{frame_intention}

CAMERA OFFSET (Anti-Posed System):
{camera_offset}
- Apply this offset to create natural, documentary-style framing
- Avoid perfectly centered, staged-looking composition
{reference_section}{background_elements_section}{quality_section}"""

print(f"完整提示词长度: {len(full_prompt)} 字符")
print(f"预估Token数: ~{len(full_prompt) // 4} tokens")
print()

# 分析各部分长度
print("各部分长度分析:")
print(f"  基础信息: ~500 字符")
print(f"  参考图约束: {len(reference_section)} 字符")
print(f"  背景元素约束: {len(background_elements_section)} 字符")
print(f"  质量要求: {len(quality_section)} 字符")
print()

# 分析冗余
print("="*60)
print("2. 冗余分析")
print("="*60)

redundancies = [
    ("PHOTOREALISTIC", 4, "在多个地方重复强调写实风格"),
    ("CRITICAL/⚠️", 15, "过多的警告符号和CRITICAL标记"),
    ("MUST/EXACTLY", 12, "过多的强制性语言"),
    ("SAME", 8, "重复强调'相同'"),
    ("consistency", 10, "一致性概念重复"),
]

print("\n发现的冗余:")
for keyword, count, desc in redundancies:
    print(f"  - '{keyword}': 出现约{count}次 - {desc}")

print("\n="*60)
print("3. CompactPromptBuilder 视频生成提示词分析")
print("="*60)

# 物理约束
physics_constraints = """
═══════════════════════════════════════════════════════════════
⚠️ MANDATORY PHYSICS RULES (8-second video)
═══════════════════════════════════════════════════════════════

MOVEMENT LIMITS:
• Walking: 1.5m/s (max 12m in 8s)
• Running: 5m/s (max 40m in 8s)
• Camera Pan: max 90°, Dolly: max 3m, Tilt: max 60°

ACTION TIMES:
• Sit↔Stand: 2s | Open door: 1.5s | Turn: 1s | Pick object: 1s

PHYSICS LAWS:
• Gravity: Objects fall down, no floating
• Momentum: No instant stops/starts, smooth acceleration/deceleration
• Causality: Every state change needs visible cause
• Continuity: Same environment, same subject appearance

TIME BUDGET:
Total time = movement time + action time ≤ 8 seconds

VERIFY BEFORE GENERATION:
□ Movement speed realistic
□ All actions fit within 8 seconds
□ Every change has a cause
□ No impossible physics

═══════════════════════════════════════════════════════════════
"""

print(f"物理约束长度: {len(physics_constraints)} 字符")
print(f"预估Token数: ~{len(physics_constraints) // 4} tokens")

# 角色一致性
character_section = """
CHARACTER REFERENCES (MUST MAINTAIN CONSISTENCY):
- Sarah: 170cm tall, slender build, long wavy auburn hair, fair skin, green eyes
CRITICAL: Each character's appearance MUST remain IDENTICAL throughout ALL shots.
"""

print(f"角色一致性长度: {len(character_section)} 字符")

# 动作约束
action_section = """
ACTION SEQUENCE (MUST COMPLETE):
  START: Standing with hands at sides
  END: Walking forward with arms swinging
  CRITICAL: Subject MUST transition from START action to END action.
  The action sequence MUST be completed within the shot duration.
  NO incomplete actions (e.g., if opening door, subject MUST enter).
"""

print(f"动作约束长度: {len(action_section)} 字符")

# 物体交互约束
interaction_section = """
OBJECT INTERACTION (PHYSICAL CONSTRAINTS):
  Subject opening door and entering room
  CRITICAL PHYSICS RULES:
  - Doors: Open in realistic direction (push/pull), subject follows through
  - Objects: Maintain physical plausibility (gravity, momentum, collision)
  - Causality: If action starts, it MUST complete (open door → enter room)
  - NO impossible physics (objects floating, teleportation, etc.)
"""

print(f"物体交互约束长度: {len(interaction_section)} 字符")

# Anti-Posed系统
anti_posed_section = """
NATURAL CAMERA:
  Offset: 10% left of subject + 5% above + 3° dutch
  Rhythm: Slow drift → acceleration → micro-pause before settling
  Sync: Subject turns head 0.3s → Camera pans to follow
  Style: Handheld/documentary feel, NOT robotic or AI-smooth.
  ORGANIC MOTION RULES:
    - Include micro-jitters (subtle camera shake)
    - Add brief pauses/hesitations during movement
    - Vary speed: accelerate → pause → drift → settle
    - Breathing rhythm: slight up-down oscillation
    - Imperfect framing: don't center perfectly
"""

print(f"Anti-Posed系统长度: {len(anti_posed_section)} 字符")

# 质量要求
quality_video = """
QUALITY: PHOTOREALISTIC cinematic quality, ORGANIC motion with micro-jitters and brief pauses, professional standards. Camera movement should feel HANDHELD/DOCUMENTARY - NOT robotic or AI-smooth. Include subtle imperfections: slight hesitations, micro-adjustments, breathing rhythm. NO anime/cartoon styles.
"""

print(f"质量要求长度: {len(quality_video)} 字符")

# 总计
total_video = len(physics_constraints) + len(character_section) + len(action_section) + len(interaction_section) + len(anti_posed_section) + len(quality_video)
print(f"\n视频生成提示词总长度: ~{total_video} 字符")
print(f"预估Token数: ~{total_video // 4} tokens")

print("\n="*60)
print("4. 优化建议")
print("="*60)

print("""
发现的主要问题:

1. 过度使用警告符号和强调
   - ⚠️ 符号出现15+次
   - CRITICAL/MUST 出现12+次
   - 建议：减少到关键位置，其他地方用普通语言

2. 重复的概念
   - "一致性"概念在多个地方重复
   - "写实风格"在3个地方强调
   - 建议：合并相似的约束

3. 冗长的列表
   - 参考图约束有大量重复的"SAME"
   - 质量要求有5个大类，每个都有子项
   - 建议：精简为核心要点

4. 背景元素和参考图约束重叠
   - 两者都在约束环境一致性
   - 建议：合并或选择其一

5. Anti-Posed系统过于详细
   - 有机运动规则有5个子项
   - 建议：简化为2-3个核心点

预估优化效果:
- 当前: ~4000-5000 字符/提示词
- 优化后: ~2000-2500 字符/提示词
- 减少: 40-50%
- Token节省: ~500-750 tokens/帧
""")
