#!/usr/bin/env python3
"""
调试剧本生成问题的脚本
"""
import sys
import os

# 添加项目根目录到路径
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)

from src.script_generator import ScriptGenerator
from src.reviewers import ScriptReviewer
from src.models import ReviewStatus

def debug_script_generation():
    """调试剧本生成和审核过程"""
    
    # 测试主题
    theme = "一个关于友谊的温馨故事"
    
    print("=" * 60)
    print(f"调试剧本生成 - 主题: {theme}")
    print("=" * 60)
    
    # 初始化生成器和审核器
    try:
        generator = ScriptGenerator()
        reviewer = ScriptReviewer()
        print("✓ 生成器和审核器初始化成功")
    except Exception as e:
        print(f"✗ 初始化失败: {e}")
        import traceback
        traceback.print_exc()
        return
    
    # 生成剧本
    print("\n[Step 1] 生成剧本...")
    try:
        script = generator.generate(theme)
        print(f"✓ 剧本生成成功")
        print(f"  原始内容长度: {len(script.content)} 字符")
        print(f"  解析出的场景数量: {len(script.scenes)}")
        
        # 显示原始内容
        print(f"\n原始剧本内容:")
        print("-" * 40)
        print(script.content)
        print("-" * 40)
        
        # 显示解析出的场景
        print(f"\n解析出的场景:")
        for i, scene in enumerate(script.scenes, 1):
            print(f"  场景 {i}: {scene[:100]}{'...' if len(scene) > 100 else ''}")
            
    except Exception as e:
        print(f"✗ 剧本生成失败: {e}")
        import traceback
        traceback.print_exc()
        return
    
    # 审核剧本
    print(f"\n[Step 2] 审核剧本...")
    try:
        status, feedback = reviewer.review(script)
        print(f"审核状态: {status}")
        print(f"审核反馈: {feedback}")
        
        if status == ReviewStatus.APPROVED:
            print("✓ 剧本审核通过")
        else:
            print("✗ 剧本审核未通过")
            
            # 分析具体问题
            print(f"\n问题分析:")
            print(f"  要求场景数量: 5-8")
            print(f"  实际场景数量: {len(script.scenes)}")
            
            if len(script.scenes) < 5:
                print("  问题: 场景数量不足")
            elif len(script.scenes) > 8:
                print("  问题: 场景数量过多")
            else:
                print("  场景数量符合要求，可能是其他问题")
                
    except Exception as e:
        print(f"✗ 剧本审核失败: {e}")
        import traceback
        traceback.print_exc()
        return

if __name__ == "__main__":
    debug_script_generation()