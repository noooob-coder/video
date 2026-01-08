#!/usr/bin/env python3
"""
完整调试剧本审核流程
"""
import sys
import os

# 添加项目根目录到路径
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)

from src.script_generator import ScriptGenerator
from src.reviewers import ScriptReviewer
from src.models import ReviewStatus

def debug_full_review():
    """完整调试审核流程"""
    
    theme = "一个关于友谊的温馨故事"
    
    print("=" * 60)
    print(f"完整调试剧本审核流程 - 主题: {theme}")
    print("=" * 60)
    
    # 生成剧本
    print("\n[Step 1] 生成剧本...")
    generator = ScriptGenerator()
    script = generator.generate(theme)
    
    print(f"✓ 剧本生成成功")
    print(f"  场景数量: {len(script.scenes)}")
    
    # 创建审核器并添加调试
    print("\n[Step 2] 创建审核器...")
    reviewer = ScriptReviewer()
    
    # 手动调用审核过程，添加调试信息
    print("\n[Step 3] 手动审核过程...")
    
    system_prompt = reviewer._prompt_manager.get("script_reviewer")
    
    review_request = (
        f"主题：{script.theme}\n\n"
        f"剧本内容：\n{script.content}\n\n"
        f"场景数量：{len(script.scenes)}"
    )
    
    print(f"审核请求内容:")
    print("-" * 40)
    print(review_request)
    print("-" * 40)
    
    from langchain_core.messages import SystemMessage, HumanMessage
    
    messages = [
        SystemMessage(content=system_prompt),
        HumanMessage(content=review_request)
    ]
    
    # 调用LLM
    print(f"\n调用LLM...")
    response = reviewer._llm_provider.invoke(messages)
    
    print(f"LLM原始响应:")
    print(f"  内容: '{response}'")
    print(f"  长度: {len(response)}")
    print(f"  类型: {type(response)}")
    print(f"  repr: {repr(response)}")
    
    # 手动解析
    print(f"\n手动解析响应...")
    result = response.strip()
    print(f"  去除空白后: '{result}'")
    print(f"  长度: {len(result)}")
    
    if result.startswith("APPROVED"):
        status = ReviewStatus.APPROVED
        feedback = "剧本审核通过"
        print(f"  ✓ 识别为APPROVED")
    elif result.startswith("REJECTED"):
        status = ReviewStatus.REJECTED
        feedback = result.replace("REJECTED:", "").strip()
        print(f"  ✗ 识别为REJECTED: {feedback}")
    else:
        status = ReviewStatus.REJECTED
        feedback = "审核结果不明确，需要人工复核"
        print(f"  ? 无法识别，默认为REJECTED")
        
        # 详细分析无法识别的原因
        print(f"\n  详细分析:")
        print(f"    原始字符: {[ord(c) for c in result[:20]]}")  # 显示前20个字符的ASCII码
        print(f"    是否包含APPROVED: {'APPROVED' in result}")
        print(f"    是否包含REJECTED: {'REJECTED' in result}")
        print(f"    是否以APPROVED开头: {result.startswith('APPROVED')}")
        print(f"    是否以REJECTED开头: {result.startswith('REJECTED')}")
    
    print(f"\n最终解析结果:")
    print(f"  状态: {status}")
    print(f"  反馈: {feedback}")
    
    # 对比官方审核方法
    print(f"\n[Step 4] 对比官方审核方法...")
    official_status, official_feedback = reviewer.review(script)
    print(f"  官方状态: {official_status}")
    print(f"  官方反馈: {official_feedback}")
    
    if status == official_status and feedback == official_feedback:
        print(f"  ✓ 结果一致")
    else:
        print(f"  ✗ 结果不一致！")

if __name__ == "__main__":
    debug_full_review()