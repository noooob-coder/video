#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""删除 System Prompt 中的重复验证规则"""

import re

file_path = r"c:\Users\46572\video\src\script_generator\beat_breakdown_generator.py"

with open(file_path, 'r', encoding='utf-8') as f:
    content = f.read()

# 找到并删除重复的 CRITICAL CONSISTENCY RULES 部分
# 从 "⚠️ CRITICAL CONSISTENCY RULES (v7.3.1 ENHANCED):" 到下一个 "═══" 分隔线
pattern = r'⚠️ CRITICAL CONSISTENCY RULES \(v7\.3\.1 ENHANCED\):\s*\n\s*\n1\. PHYSICAL REACHABILITY.*?(?=═{60,})'

# 使用 DOTALL 标志让 . 匹配换行符
content = re.sub(pattern, '', content, flags=re.DOTALL)

# 同样删除 MANDATORY VERIFICATION CHECKLIST 部分
pattern2 = r'⚠️ MANDATORY VERIFICATION CHECKLIST.*?(?=OBJECT STATE SPECIFICATION:)'
content = re.sub(pattern2, '', content, flags=re.DOTALL)

with open(file_path, 'w', encoding='utf-8') as f:
    f.write(content)

print("删除完成")
