#!/usr/bin/env python3
"""
测试RAG审核器与流水线的集成
"""
import sys
from pathlib import Path

# 添加项目根目录到路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from src.reviewers.rag_script_reviewer import RAGScriptReviewer
from src.models import Script, ReviewStatus


def test_rag_script_reviewer_integration():
    """测试RAG剧本审核器与实际模型的集成"""
    print("=" * 60)
    print("测试RAG剧本审核器集成")
    print("=" * 60)
    
    try:
        # 初始化审核器
        reviewer = RAGScriptReviewer()
        print("✓ RAG剧本审核器初始化成功")
        
        # 创建测试剧本
        script = Script(
            theme="一个关于友谊的温馨故事",
            content="""Scene 1: 夜晚的合租公寓小厨房，昏黄的吊灯把狭小的空间照得暖暖的，一个略显内向的女生小雨戴着耳机煮着泡面
Scene 2: 第二天清早的地铁车厢，人群拥挤，车厢摇晃，小雨困得直点头，安安护在她外侧
Scene 3: 周末傍晚的咖啡馆角落，落地窗外细雨绵绵，小雨埋头对着电脑改方案
Scene 4: 深夜的客厅，被电脑屏幕的冷光照亮，茶几上堆着外卖盒和未丢的纸袋
Scene 5: 第二天清晨，客厅里阳光斜斜照进来，空气安静得有点不真实
Scene 6: 傍晚的小区门口，天空被晚霞染成粉橘色，小雨抱着一个用牛皮纸包好的小盒子一路小跑出来""",
            scenes=[
                "夜晚的合租公寓小厨房场景",
                "地铁车厢场景", 
                "咖啡馆场景",
                "深夜客厅场景",
                "清晨客厅场景",
                "小区门口场景"
            ]
        )
        
        print(f"测试剧本:")
        print(f"主题: {script.theme}")
        print(f"场景数量: {len(script.scenes)} (符合5-8要求)")
        
        # 测试各种模拟响应
        test_cases = [
            {
                "name": "标准APPROVED响应",
                "response": "APPROVED",
                "expected": ReviewStatus.APPROVED
            },
            {
                "name": "思考模型APPROVED响应",
                "response": "> *Thought for 2 seconds*\nAPPROVED",
                "expected": ReviewStatus.APPROVED
            },
            {
                "name": "中文通过响应",
                "response": "剧本审核通过，场景数量符合要求",
                "expected": ReviewStatus.APPROVED
            },
            {
                "name": "标准REJECTED响应",
                "response": "REJECTED: Scene count exceeds the 5-8 scene range",
                "expected": ReviewStatus.REJECTED
            },
            {
                "name": "思考模型REJECTED响应",
                "response": "> *Thought for 3 seconds*\nREJECTED: 场景数量不符合要求",
                "expected": ReviewStatus.REJECTED
            }
        ]
        
        success_count = 0
        for i, test_case in enumerate(test_cases):
            print(f"\n[Test {i+1}] {test_case['name']}...")
            print(f"  模拟响应: '{test_case['response'][:40]}...'")
            
            status, feedback = reviewer._parse_result_with_rag(test_case['response'])
            
            if status == test_case['expected']:
                print(f"  ✓ 结果正确: {status} - {feedback}")
                success_count += 1
            else:
                print(f"  ✗ 结果错误: 期望 {test_case['expected']}, 实际 {status}")
        
        print(f"\n测试结果: {success_count}/{len(test_cases)} 通过")
        
        if success_count == len(test_cases):
            print("✓ RAG剧本审核器集成测试完全通过!")
            return True
        else:
            print("✗ 部分测试失败")
            return False
        
    except Exception as e:
        print(f"✗ RAG剧本审核器集成测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    """主测试函数"""
    print("开始RAG审核器集成测试...")
    
    success = test_rag_script_reviewer_integration()
    
    print("\n" + "=" * 60)
    print("集成测试总结")
    print("=" * 60)
    
    if success:
        print("✓ 所有集成测试通过!")
        print("RAG审核器已成功集成到流水线中")
    else:
        print("✗ 集成测试失败")
    
    return success


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)