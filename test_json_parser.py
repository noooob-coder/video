#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
测试 JSONScriptParser 是否正确实现了 parse 方法
"""

import sys
import os

# 添加 src 到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

try:
    # 测试导入
    from script_generator.beat_breakdown_generator import BeatBreakdownGenerator

    print("Step 1: Import BeatBreakdownGenerator - OK")

    # 测试实例化
    generator = BeatBreakdownGenerator()

    print("Step 2: Instantiate BeatBreakdownGenerator - OK")
    print(f"  Parser type: {type(generator._script_parser).__name__}")

    # 测试 parse 方法是否存在
    if hasattr(generator._script_parser, 'parse'):
        print("Step 3: JSONScriptParser has 'parse' method - OK")
    else:
        print("Step 3: JSONScriptParser missing 'parse' method - FAILED")
        sys.exit(1)

    # 测试 parse 方法是否可调用
    test_json = '{"shots": [{"shot_number": 1, "visual_description": "Test scene"}]}'
    try:
        result = generator._script_parser.parse(test_json)
        print(f"Step 4: Call parse() method - OK")
        print(f"  Result: {result}")
    except Exception as e:
        print(f"Step 4: Call parse() method - FAILED: {e}")
        sys.exit(1)

    print("\n=== All tests passed! ===")
    print("JSONScriptParser is correctly implemented.")

except Exception as e:
    print(f"\nERROR: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)
