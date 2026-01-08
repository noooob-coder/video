#!/usr/bin/env python3
"""
调试剧本审核器问题的脚本
"""
import sys
import os

# 添加项目根目录到路径
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)

from src.reviewers import ScriptReviewer
from src.models import Script, ReviewStatus
from langchain_core.messages import SystemMessage, HumanMessage
from src.core import PromptManager, LangChainLLMProvider

def debug_reviewer():
    """调试审核器的响应解析"""
    
    # 创建测试剧本
    script = Script(
        theme="一个关于友谊的温馨故事",
        content="""Scene 1: 傍晚的学校操场边，小学男孩阿泽独自坐在看台上低头摆弄坏掉的风筝
Scene 2: 教室里阳光斜斜照进来，两人并排趴在最后一排的桌子上
Scene 3: 狂风暴雨的夜晚，小区门口，已经上初中的阿泽打着伞跑来
Scene 4: 多年后拥挤的地铁车厢里，上班族阿泽拎着电脑包被人群挤得东倒西歪
Scene 5: 雨后城市小公园长椅上，树叶上还挂着水滴，天空泛着淡淡晚霞
Scene 6: 深夜的便利店门口，路灯昏黄，两人从店里走出来
Scene 7: 次日清晨的城市天台，天空刚泛鱼肚白，风轻轻吹动两人的衣角""",
        scenes=[
            "傍晚的学校操场边，小学男孩阿泽独自坐在看台上低头摆弄坏掉的风筝",
            "教室里阳光斜斜照进来，两人并排趴在最后一排的桌子上",
            "狂风暴雨的夜晚，小区门口，已经上初中的阿泽打着伞跑来",
            "多年后拥挤的地铁车厢里，上班族阿泽拎着电脑包被人群挤得东倒西歪",
            "雨后城市小公园长椅上，树叶上还挂着水滴，天空泛着淡淡晚霞",
            "深夜的便利店门口，路灯昏黄，两人从店里走出来",
            "次日清晨的城市天台，天空刚泛鱼肚白，风轻轻吹动两人的衣角"
        ],
        review_status=ReviewStatus.PENDING
    )
    
    print("=" * 60)
    print("调试剧本审核器")
    print("=" * 60)
    
    # 直接调用LLM看原始响应
    print("\n[Step 1] 直接调用LLM查看原始响应...")
    
    try:
        llm_provider = LangChainLLMProvider("script_reviewer")
        prompt_manager = PromptManager()
        
        system_prompt = prompt_manager.get("script_reviewer")
        print(f"系统提示词:")
        print("-" * 40)
        print(system_prompt)
        print("-" * 40)
        
        review_request = (
            f"主题：{script.theme}\n\n"
            f"剧本内容：\n{script.content}\n\n"
            f"场景数量：{len(script.scenes)}"
        )
        
        print(f"\n审核请求:")
        print("-" * 40)
        print(review_request)
        print("-" * 40)
        
        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=review_request)
        ]
        
        response = llm_provider.invoke(messages)
        print(f"\nLLM原始响应:")
        print("-" * 40)
        print(f"'{response}'")
        print("-" * 40)
        print(f"响应长度: {len(response)} 字符")
        print(f"响应类型: {type(response)}")
        
        # 分析响应内容
        print(f"\n响应分析:")
        print(f"  是否以'APPROVED'开头: {response.strip().startswith('APPROVED')}")
        print(f"  是否以'REJECTED'开头: {response.strip().startswith('REJECTED')}")
        print(f"  去除空白后的内容: '{response.strip()}'")
        
        # 测试解析逻辑
        result = response.strip()
        if result.startswith("APPROVED"):
            status = ReviewStatus.APPROVED
            feedback = "剧本审核通过"
        elif result.startswith("REJECTED"):
            status = ReviewStatus.REJECTED
            feedback = result.replace("REJECTED:", "").strip()
        else:
            status = ReviewStatus.REJECTED
            feedback = "审核结果不明确，需要人工复核"
            
        print(f"\n解析结果:")
        print(f"  状态: {status}")
        print(f"  反馈: {feedback}")
        
    except Exception as e:
        print(f"✗ 调用失败: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    debug_reviewer()