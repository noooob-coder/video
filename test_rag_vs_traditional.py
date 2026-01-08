#!/usr/bin/env python3
"""
比较RAG审核器和传统审核器
"""
import sys
import os

# 添加项目根目录到路径
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)

from src.reviewers.script_reviewer import ScriptReviewer
from src.reviewers.rag_script_reviewer import RAGScriptReviewer
from src.models import Script, ReviewStatus

def test_comparison():
    """比较两种审核器的表现"""
    
    print("=" * 60)
    print("RAG审核器 vs 传统审核器对比测试")
    print("=" * 60)
    
    # 创建审核器
    traditional_reviewer = ScriptReviewer()
    rag_reviewer = RAGScriptReviewer()
    
    # 测试用例：模拟各种可能的LLM响应
    test_responses = [
        # 标准格式
        "APPROVED",
        "REJECTED: Scene count exceeds the 5-8 scene range",
        
        # 思考模型格式
        "> *Thought for a second*\nAPPROVED",
        "> *Thought for a moment*\nREJECTED: Too many scenes",
        
        # 自然语言表达
        "这个剧本很好，符合所有要求，可以通过审核",
        "剧本质量不错，场景安排合理，审核通过",
        "场景数量不够，只有3个场景，需要增加到5-8个",
        "描述太简单了，缺乏具体的视觉细节",
        
        # 英文自然表达
        "The script looks good and meets all requirements",
        "Script quality is poor, scenes are too vague",
        
        # 混合格式
        "> *Thinking*\n这个剧本符合要求，通过审核",
        "> *Analyzing*\nScene count is insufficient, only 3 scenes provided",
        
        # 异常情况
        "Something completely different",
        "",
        "模糊的回答，不太确定"
    ]
    
    print(f"\n测试 {len(test_responses)} 种不同的LLM响应格式:")
    print("-" * 60)
    
    for i, response in enumerate(test_responses, 1):
        print(f"\n[Test {i}] 响应: '{response}'")
        
        # 传统方法
        traditional_status, traditional_feedback = traditional_reviewer._parse_result(response)
        
        # RAG方法
        rag_status, rag_feedback = rag_reviewer._parse_result_with_rag(response)
        
        print(f"  传统方法: {traditional_status} - {traditional_feedback}")
        print(f"  RAG方法:  {rag_status} - {rag_feedback}")
        
        # 比较结果
        if traditional_status == rag_status:
            print(f"  ✓ 结果一致")
        else:
            print(f"  ⚠ 结果不同")
            
            # 分析哪个更合理
            if "好" in response or "通过" in response or "符合" in response or "good" in response.lower() or "approved" in response.lower():
                expected = ReviewStatus.APPROVED
                print(f"    期望: APPROVED")
                if rag_status == expected and traditional_status != expected:
                    print(f"    → RAG更准确")
                elif traditional_status == expected and rag_status != expected:
                    print(f"    → 传统方法更准确")
            elif "不够" in response or "太多" in response or "问题" in response or "poor" in response.lower() or "rejected" in response.lower():
                expected = ReviewStatus.REJECTED
                print(f"    期望: REJECTED")
                if rag_status == expected and traditional_status != expected:
                    print(f"    → RAG更准确")
                elif traditional_status == expected and rag_status != expected:
                    print(f"    → 传统方法更准确")

def test_online_learning():
    """测试RAG的在线学习能力"""
    
    print("\n" + "=" * 60)
    print("测试RAG在线学习能力")
    print("=" * 60)
    
    rag_reviewer = RAGScriptReviewer()
    
    # 添加新的示例
    new_examples = [
        ("剧本质量优秀，完全符合标准", ReviewStatus.APPROVED),
        ("场景过于简单，需要更多细节", ReviewStatus.REJECTED),
        ("Perfect script structure", ReviewStatus.APPROVED),
        ("Needs more visual details", ReviewStatus.REJECTED)
    ]
    
    print("\n添加新的学习示例:")
    for response, status in new_examples:
        rag_reviewer.add_example(response, status)
    
    # 测试相似的新响应
    test_cases = [
        "剧本结构完美，质量很高",  # 应该识别为APPROVED
        "场景描述过于简单",        # 应该识别为REJECTED
        "Excellent script quality", # 应该识别为APPROVED
        "More details needed"       # 应该识别为REJECTED
    ]
    
    print(f"\n测试学习后的识别能力:")
    for response in test_cases:
        status, feedback = rag_reviewer._parse_result_with_rag(response)
        print(f"  '{response}' → {status}")

if __name__ == "__main__":
    test_comparison()
    test_online_learning()