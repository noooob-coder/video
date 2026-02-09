#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
验证所有修改是否正确
"""

print("=" * 60)
print("验证所有修改")
print("=" * 60)

# 1. 检查导入
print("\n[1] 检查 beat_breakdown_generator.py 导入...")
with open('src/script_generator/beat_breakdown_generator.py', 'r', encoding='utf-8') as f:
    content = f.read()

if 'from .stage3_script.script_parser import SmartScriptParser' in content:
    print("  [OK] 导入 SmartScriptParser")
else:
    print("  [ERROR] 未找到 SmartScriptParser 导入")

if 'JSONScriptParser' in content:
    print("  [ERROR] 仍然存在 JSONScriptParser 引用")
else:
    print("  [OK] 没有 JSONScriptParser 残留引用")

# 2. 检查实例化
print("\n[2] 检查 SmartScriptParser 实例化...")
if 'self._script_parser = script_parser or SmartScriptParser()' in content:
    print("  [OK] 使用 SmartScriptParser 实例化")
else:
    print("  [ERROR] 实例化不正确")

# 3. 检查 Handshake Method 位置
print("\n[3] 检查 Handshake Method 位置...")
handshake_pos = content.find('{HANDSHAKE_METHOD_RULES}')
core_principles_pos = content.find('THREE CORE PRINCIPLES')
smart_end_frame_pos = content.find('SMART START/END FRAME CONTROL')

if handshake_pos > core_principles_pos and handshake_pos < smart_end_frame_pos:
    print("  [OK] Handshake Method 在核心原则之后、Smart End Frame 之前")
else:
    print("  [ERROR] Handshake Method 位置不正确")

# 4. 检查 Transition Description 说明
print("\n[4] 检查 Transition Description 字段说明...")
if 'SPECIFICALLY for Handshake Method verification' in content:
    print("  [OK] 明确说明 Transition Description 用于 Handshake Method")
else:
    print("  [ERROR] 缺少字段关系说明")

if 'This is the HANDSHAKE METHOD verification field' in content:
    print("  [OK] 在 Smart End Frame 部分再次强调")
else:
    print("  [ERROR] 缺少详细说明")

# 5. 检查最终提醒
print("\n[5] 检查最终提醒...")
if 'BEFORE OUTPUTTING EACH SHOT: Run Handshake Method verification' in content:
    print("  [OK] 包含最终提醒")
else:
    print("  [ERROR] 缺少最终提醒")

# 6. 检查 SmartScriptParser 支持 24 列
print("\n[6] 检查 SmartScriptParser 是否支持 24 列...")
with open('src/script_generator/stage3_script/script_parser.py', 'r', encoding='utf-8') as f:
    parser_content = f.read()

if 'shot_type' in parser_content and 'use_end_frame' in parser_content and 'transition_description' in parser_content:
    print("  [OK] SmartScriptParser 支持 v7.3 新增的 3 个字段")
else:
    print("  [ERROR] SmartScriptParser 不支持新字段")

# 7. 语法检查
print("\n[7] 语法检查...")
import py_compile
try:
    py_compile.compile('src/script_generator/beat_breakdown_generator.py', doraise=True)
    print("  [OK] beat_breakdown_generator.py 语法正确")
except py_compile.PyCompileError as e:
    print(f"  [ERROR] 语法错误: {e}")

# 8. 检查文档字符串版本
print("\n[8] 检查版本号...")
if 'v7.3.2' in content or 'Handshake Method' in content:
    print("  [OK] 版本号已更新或包含 Handshake Method 标记")
else:
    print("  [WARNING] 建议更新版本号")

print("\n" + "=" * 60)
print("验证完成")
print("=" * 60)
