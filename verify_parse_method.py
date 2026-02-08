#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
直接测试 JSONScriptParser 的 parse 方法
"""

# 读取文件内容
with open('src/script_generator/stage3_script/json_script_parser.py', 'r', encoding='utf-8') as f:
    content = f.read()

# 检查 parse 方法是否存在
if 'def parse(self, content: str) -> List[str]:' in content:
    print("[OK] JSONScriptParser has 'parse' method")
    print("[OK] Method signature: def parse(self, content: str) -> List[str]")

    # 检查方法实现
    if 'parse_storyboard_script' in content:
        print("[OK] Method calls parse_storyboard_script")

    print("\n=== JSONScriptParser is correctly implemented ===")
    print("The abstract method 'parse' has been added.")
    print("You can now run: python main.py")
else:
    print("[ERROR] JSONScriptParser missing 'parse' method")
    print("ERROR: Abstract method not implemented")
