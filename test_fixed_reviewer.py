#!/usr/bin/env python3
"""
测试修复后的审核器
"""
import sys
import os

# 添加项目根目录到路径
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)

from src.script_generator import ScriptGenerator
from src.reviewers import ScriptReviewer
from src.models import Script, ReviewStatus

def test_fixed_reviewer():
    """测试修复后的审核器"""
    
    print("=" * 60)
    print("测试修复后的剧本审核器")
    print("=" * 60)
    
    # 创建一个符合要求的测试剧本
    test_script = Script(
        theme="一个关于友谊的温馨故事",
        content="""Scene 1: 傍晚的学校操场边，小学男孩阿泽独自坐在看台上低头摆弄坏掉的风筝，夕阳把他和身旁的空位拉出长长影子
Scene 2: 教室里阳光斜斜照进来，两人并排趴在最后一排的桌子上，用彩笔在同一张纸上画我们的小秘密基地
Scene 3: 狂风暴雨的夜晚，小区门口，已经上初中的阿泽打着伞跑来，校服被雨淋湿一大片
Scene 4: 多年后拥挤的地铁车厢里，上班族阿泽拎着电脑包被人群挤得东倒西歪，抬眼却看见对面扶着扶手的糖糖
Scene 5: 雨后城市小公园长椅上，树叶上还挂着水滴，天空泛着淡淡晚霞，两人并排坐着
Scene 6: 深夜的便利店门口，路灯昏黄，两人从店里走出来，一人一根关东煮，肩并肩慢慢走在空旷的人行道上""",
        scenes=[
            "傍晚的学校操场边，小学男孩阿泽独自坐在看台上低头摆弄坏掉的风筝，夕阳把他和身旁的空位拉出长长影子",
            "教室里阳光斜斜照进来，两人并排趴在最后一排的桌子上，用彩笔在同一张纸上画我们的小秘密基地",
            "狂风暴雨的夜晚，小区门口，已经上初中的阿泽打着伞跑来，校服被雨淋湿一大片",
            "多年后拥挤的地铁车厢里，上班族阿泽拎着电脑包被人群挤得东倒西歪，抬眼却看见对面扶着扶手的糖糖",
            "雨后城市小公园长椅上，树叶上还挂着水滴，天空泛着淡淡晚霞，两人并排坐着",
            "深夜的便利店门口，路灯昏黄，两人从店里走出来，一人一根关东煮，肩并肩慢慢走在空旷的人行道上"
        ],
        review_status=ReviewStatus.PENDING
    )
    
    print(f"测试剧本:")
    print(f"  主题: {test_script.theme}")
    print(f"  场景数量: {len(test_script.scenes)} (符合5-8要求)")
    
    # 测试审核
    print(f"\n[Test 1] 测试符合要求的剧本...")
    reviewer = ScriptReviewer()
    
    try:
        status, feedback = reviewer.review(test_script)
        print(f"  审核状态: {status}")
        print(f"  审核反馈: {feedback}")
        
        if status == ReviewStatus.APPROVED:
            print(f"  ✓ 审核通过")
        else:
            print(f"  ✗ 审核未通过")
            
    except Exception as e:
        print(f"  ✗ 审核失败: {e}")
        import traceback
        traceback.print_exc()
    
    # 测试场景数量不足的情况
    print(f"\n[Test 2] 测试场景数量不足的剧本...")
    
    insufficient_script = Script(
        theme="测试主题",
        content="Scene 1: 第一个场景\nScene 2: 第二个场景\nScene 3: 第三个场景",
        scenes=["第一个场景", "第二个场景", "第三个场景"],
        review_status=ReviewStatus.PENDING
    )
    
    try:
        status, feedback = reviewer.review(insufficient_script)
        print(f"  审核状态: {status}")
        print(f"  审核反馈: {feedback}")
        
        if status == ReviewStatus.REJECTED and ("scene" in feedback.lower() or "场景" in feedback):
            print(f"  ✓ 正确识别场景数量不足")
        else:
            print(f"  ? 未能正确识别场景数量问题")
            
    except Exception as e:
        print(f"  ✗ 审核失败: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_fixed_reviewer()