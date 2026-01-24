"""
构建知识库脚本

从data/knowledge_base/目录加载文档并构建向量索引
"""
import sys
from pathlib import Path

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.rag import KnowledgeBase, DocumentLoader


def build_kb(kb_name: str, source_dir: str):
    """
    构建指定的知识库

    Args:
        kb_name: 知识库名称
        source_dir: 源文档目录
    """
    print("=" * 60)
    print(f"构建知识库: {kb_name}")
    print("=" * 60)

    # 检查源目录
    source_path = project_root / source_dir
    if not source_path.exists():
        print(f"错误: 源目录不存在: {source_path}")
        return

    # 加载文档
    print(f"\n步骤1: 加载文档...")
    loader = DocumentLoader()
    documents = loader.load_directory(str(source_path), glob_pattern="**/*.md")

    if not documents:
        print(f"警告: 没有找到文档")
        return

    print(f"已加载 {len(documents)} 个文档")

    # 构建索引
    print(f"\n步骤2: 构建向量索引...")
    kb = KnowledgeBase(kb_name)
    kb.build_index(documents, chunk_size=1000, chunk_overlap=200)

    # 验证
    print(f"\n步骤3: 验证知识库...")
    kb.load()
    doc_count = kb.get_doc_count()
    print(f"知识库文档块数量: {doc_count}")

    # 测试检索
    print(f"\n步骤4: 测试检索...")
    test_query = "孤独"
    results = kb.search(test_query, top_k=2)
    print(f"测试查询: '{test_query}'")
    print(f"检索结果数: {len(results)}")

    if results:
        print(f"\n示例结果:")
        print(results[0].page_content[:200] + "...")

    print("\n" + "=" * 60)
    print(f"知识库构建完成: {kb_name}")
    print("=" * 60)


def main():
    """主函数"""
    import argparse

    parser = argparse.ArgumentParser(description="构建知识库")
    parser.add_argument(
        "--type",
        type=str,
        default="concept",
        choices=["concept", "conceptual", "script", "character", "camera", "director", "all"],
        help="知识库类型"
    )

    args = parser.parse_args()

    # 知识库配置
    kb_configs = {
        "concept": "data/knowledge_base/concepts",
        "conceptual": "data/knowledge_base/conceptual",  # 存在主义等哲学思想
        "script": "data/knowledge_base/script_design",  # 剧本设计知识库
        "character": "data/knowledge_base/characters",
        "camera": "data/knowledge_base/camera_techniques",
        "director": "data/knowledge_base/director_notes",
    }

    if args.type == "all":
        # 构建所有知识库
        for kb_name, source_dir in kb_configs.items():
            build_kb(kb_name, source_dir)
            print("\n")
    else:
        # 构建指定知识库
        kb_name = args.type
        source_dir = kb_configs[kb_name]
        build_kb(kb_name, source_dir)


if __name__ == "__main__":
    main()
