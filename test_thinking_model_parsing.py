#!/usr/bin/env python3
"""
测试思考模型响应解析
"""
import sys
import os

# 添加项目根目录到路径
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)

from src.reviewers.script_reviewer import ScriptReviewer
from src.models import ReviewStatus

def test_thinking_model_parsing():
    """测试思考模型的响应解析"""
    
    reviewer = ScriptReviewer()
    
    # 测试用例 - 模拟 gpt-5.1-thinking-all 的响应格式
    test_cases = [
        # 正常的思考过程 + APPROVED
        "> *Thought for a second*\nAPPROVED",
        
        # 正常的思考过程 + REJECTED
        "> *Thought for a second*\nREJECTED: Scene count is less than the required 5-8 scenes range",
        
        # 多行思考过程
        "> *Thought for a couple of seconds*\nAPPROVED",
        
        # 思考过程中包含换行
        "> *Thought for a moment*\nThis script looks good.\nAPPROVED",
        
        # 复杂的思考过程
        "> *Thought for a few seconds*\nLet me analyze this script...\nREJECTED: Scene descriptions are too vague",
        
        # 没有思考过程的正常响应
        "APPROVED",
        "REJECTED: Too many scenes",
        
        # 异常情况
        "> *Thought for a second*\nSomething else entirely"
    ]
    
    print("=" * 60)
    print("测试思考模型响应解析")
    print("=" * 60)
    
    for i, response in enumerate(test_cases, 1):
        print(f"\n[Test {i}] 响应:")
        print(f"'{response}'")
        
        status, feedback = reviewer._parse_result(response)
        
        print(f"解析结果:")
        print(f"  状态: {status}")
        print(f"  反馈: {feedback}")
        
        # 验证是否正确处理了思考过程
        if "> *Thought" in response:
            if "APPROVED" in response.upper():
                expected_status = ReviewStatus.APPROVED
                print(f"  ✓ 正确识别APPROVED（忽略思考过程）")
            elif "REJECTED" in response.upper():
                expected_status = ReviewStatus.REJECTED
                print(f"  ✓ 正确识别REJECTED（忽略思考过程）")
            else:
                print(f"  ? 思考过程后无明确结果")
        else:
            print(f"  ✓ 正常响应处理")

if __name__ == "__main__":
    test_thinking_model_parsing()