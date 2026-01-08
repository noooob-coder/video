#!/usr/bin/env python3
"""
测试所有RAG审核器的功能
"""
import sys
from pathlib import Path

# 添加项目根目录到路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from src.reviewers.rag_script_reviewer import RAGScriptReviewer
from src.reviewers.rag_keyframe_reviewer import RAGKeyframeReviewer
from src.reviewers.rag_camera_reviewer import RAGCameraReviewer
from src.reviewers.rag_video_reviewer import RAGVideoReviewer
from src.models import Script, KeyframeSequence, Keyframe, VideoSegment, CameraTransition, CameraMovement, ReviewStatus


def test_rag_script_reviewer():
    """测试RAG剧本审核器"""
    print("=" * 60)
    print("测试RAG剧本审核器")
    print("=" * 60)
    
    try:
        reviewer = RAGScriptReviewer()
        
        # 创建测试剧本
        script = Script(
            theme="一个关于友谊的温馨故事",
            content="Scene 1: 场景1描述\nScene 2: 场景2描述\nScene 3: 场景3描述\nScene 4: 场景4描述\nScene 5: 场景5描述\nScene 6: 场景6描述",
            scenes=["场景1", "场景2", "场景3", "场景4", "场景5", "场景6"]
        )
        
        print(f"测试剧本:")
        print(f"主题: {script.theme}")
        print(f"场景数量: {len(script.scenes)} (符合5-8要求)")
        
        # 测试正常审核
        print("\n[Test 1] 测试正常审核...")
        
        # 模拟思考模型的响应
        test_responses = [
            "APPROVED",
            "> *Thought for a second*\nAPPROVED",
            "剧本审核通过",
            "> *Thought for 3 seconds*\n剧本质量很好，符合要求",
            "REJECTED: Scene count exceeds the 5-8 scene range",
            "> *Thought for a moment*\nREJECTED: 场景数量不符合要求"
        ]
        
        for i, response in enumerate(test_responses):
            print(f"\n  测试响应 {i+1}: '{response[:30]}...'")
            status, feedback = reviewer._parse_result_with_rag(response)
            print(f"  结果: {status} - {feedback}")
        
        print("\n✓ RAG剧本审核器测试完成")
        return True
        
    except Exception as e:
        print(f"✗ RAG剧本审核器测试失败: {e}")
        return False


def test_rag_keyframe_reviewer():
    """测试RAG关键帧审核器"""
    print("\n" + "=" * 60)
    print("测试RAG关键帧审核器")
    print("=" * 60)
    
    try:
        reviewer = RAGKeyframeReviewer()
        
        # 创建测试关键帧序列
        script = Script(
            theme="友谊故事",
            content="测试剧本内容",
            scenes=["场景1", "场景2"]
        )
        
        # 创建简单的情绪板
        from src.models import MoodBoard
        mood_board = MoodBoard(
            color_palette=["#FF0000", "#00FF00"],
            style_keywords=["test", "style"],
            mood_images=[],
            visual_style_guide="Test style",
            lighting_style="Test lighting",
            texture_style="Test texture"
        )
        
        keyframes = [
            Keyframe(scene_description="场景1描述", image_path="test1.jpg", scene_index=0),
            Keyframe(scene_description="场景2描述", image_path="test2.jpg", scene_index=1)
        ]
        
        sequence = KeyframeSequence(script=script, mood_board=mood_board, keyframes=keyframes)
        
        print(f"测试关键帧序列:")
        print(f"剧本主题: {sequence.script.theme}")
        print(f"关键帧数量: {len(sequence.keyframes)}")
        
        # 测试响应解析
        test_responses = [
            "APPROVED",
            "> *Thought for a moment*\nAPPROVED",
            "关键帧序列审核通过",
            "风格一致性良好",
            "REJECTED: 风格不一致",
            "> *Thought for 2 seconds*\nREJECTED: 场景缺乏连贯性"
        ]
        
        for i, response in enumerate(test_responses):
            print(f"\n  测试响应 {i+1}: '{response[:30]}...'")
            status, feedback = reviewer._parse_result_with_rag(response)
            print(f"  结果: {status} - {feedback}")
        
        print("\n✓ RAG关键帧审核器测试完成")
        return True
        
    except Exception as e:
        print(f"✗ RAG关键帧审核器测试失败: {e}")
        return False


def test_rag_camera_reviewer():
    """测试RAG运镜审核器"""
    print("\n" + "=" * 60)
    print("测试RAG运镜审核器")
    print("=" * 60)
    
    try:
        reviewer = RAGCameraReviewer()
        
        # 测试响应解析
        test_responses = [
            "APPROVED",
            "> *Thought for a moment*\nAPPROVED",
            "运镜方式审核通过",
            "结论：通过",
            "运镜合理",
            "REJECTED: 运镜与场景不匹配",
            "> *Thought for 2 seconds*\nREJECTED: 情绪表达不当",
            "结论：不通过，原因：技术不可行"
        ]
        
        for i, response in enumerate(test_responses):
            print(f"\n  测试响应 {i+1}: '{response[:30]}...'")
            status, feedback = reviewer._parse_result_with_rag(response)
            print(f"  结果: {status} - {feedback}")
        
        print("\n✓ RAG运镜审核器测试完成")
        return True
        
    except Exception as e:
        print(f"✗ RAG运镜审核器测试失败: {e}")
        return False


def test_rag_video_reviewer():
    """测试RAG视频审核器"""
    print("\n" + "=" * 60)
    print("测试RAG视频审核器")
    print("=" * 60)
    
    try:
        reviewer = RAGVideoReviewer()
        
        # 测试响应解析
        test_responses = [
            "APPROVED",
            "> *Thought for a moment*\nAPPROVED",
            "视频片段审核通过",
            "基础检查通过",
            "视频流畅",
            "REJECTED: 视频卡顿",
            "> *Thought for 2 seconds*\nREJECTED: 画面质量差",
            "视频文件不存在"
        ]
        
        for i, response in enumerate(test_responses):
            print(f"\n  测试响应 {i+1}: '{response[:30]}...'")
            status, feedback = reviewer._parse_result_with_rag(response)
            print(f"  结果: {status} - {feedback}")
        
        print("\n✓ RAG视频审核器测试完成")
        return True
        
    except Exception as e:
        print(f"✗ RAG视频审核器测试失败: {e}")
        return False


def main():
    """主测试函数"""
    print("开始测试所有RAG审核器...")
    
    results = []
    
    # 测试各个审核器
    results.append(test_rag_script_reviewer())
    results.append(test_rag_keyframe_reviewer())
    results.append(test_rag_camera_reviewer())
    results.append(test_rag_video_reviewer())
    
    # 总结
    print("\n" + "=" * 60)
    print("测试总结")
    print("=" * 60)
    
    success_count = sum(results)
    total_count = len(results)
    
    print(f"成功: {success_count}/{total_count}")
    
    if success_count == total_count:
        print("✓ 所有RAG审核器测试通过!")
    else:
        print("✗ 部分RAG审核器测试失败")
    
    return success_count == total_count


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)