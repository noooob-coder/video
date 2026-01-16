"""
构建剧本设计知识库的向量存储

用法：
    python scripts/build_script_knowledge_base.py
"""
import sys
from pathlib import Path

# 添加项目路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.rag.knowledge_base import KnowledgeBase


def build_script_knowledge_base():
    """构建剧本设计知识库"""
    print("\n" + "="*60)
    print("构建剧本设计知识库")
    print("="*60)
    
    try:
        # 初始化知识库
        kb = KnowledgeBase("script_design")
        
        # 加载文档
        print("\n📚 加载文档...")
        kb.load()
        
        # 检查向量存储
        vectorstore = kb.get_vectorstore()
        if vectorstore is not None:
            print("✓ 知识库已成功构建")
            
            # 获取统计信息
            try:
                # 尝试搜索以验证
                results = kb.search("剧本结构", top_k=3)
                print(f"✓ 搜索测试成功，找到 {len(results)} 个结果")
                
                for i, (doc, score) in enumerate(results, 1):
                    source = doc.metadata.get('source', 'unknown')
                    print(f"  {i}. {source} (相关度: {score:.2f})")
            except Exception as e:
                print(f"⚠️  搜索测试失败: {e}")
        else:
            print("❌ 知识库构建失败")
            return False
        
        print("\n" + "="*60)
        print("✓ 知识库构建完成")
        print("="*60)
        return True
        
    except Exception as e:
        print(f"❌ 错误: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    success = build_script_knowledge_base()
    sys.exit(0 if success else 1)
