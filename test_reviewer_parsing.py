#!/usr/bin/env python3
"""
测试审核器解析逻辑
"""
import sys
import os

# 添加项目根目录到路径
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)

from src.reviewers.script_reviewer import ScriptReviewer
from src.models import ReviewStatus

def test_parsing():
    """测试不同响应的解析结果"""
    
    reviewer = ScriptReviewer()
    
    # 测试用例
    test_cases = [
        "APPROVED",
        "REJECTED: Scene count exceeds the 5-8 scene range.",
        "REJECTED: 审核结果不明确，需要人工复核",
        "REJECTED: Scene count is less than the required 5-8 scenes range.",
        "审核结果不明确，需要人工复核",
        "The script looks good overall.",
        "",
        "   APPROVED   ",
        "   REJECTED: Too many scenes   ",
        "Something else entirely"
    ]
    
    print("=" * 60)
    print("测试审核器解析逻辑")
    print("=" * 60)
    
    for i, response in enumerate(test_cases, 1):
        print(f"\n[Test {i}] 响应: '{response}'")
        
        status, feedback = reviewer._parse_result(response)
        
        print(f"  解析结果:")
        print(f"    状态: {status}")
        print(f"    反馈: {feedback}")
        
        # 验证逻辑
        result = response.strip()
        expected_status = None
        expected_feedback = None
        
        if result.startswith("APPROVED"):
            expected_status = ReviewStatus.APPROVED
            expected_feedback = "剧本审核通过"
        elif result.startswith("REJECTED"):
            expected_status = ReviewStatus.REJECTED
            expected_feedback = result.replace("REJECTED:", "").strip()
        else:
            expected_status = ReviewStatus.REJECTED
            expected_feedback = "审核结果不明确，需要人工复核"
        
        if status == expected_status and feedback == expected_feedback:
            print(f"    ✓ 解析正确")
        else:
            print(f"    ✗ 解析错误")
            print(f"      期望状态: {expected_status}")
            print(f"      期望反馈: {expected_feedback}")

if __name__ == "__main__":
    test_parsing()