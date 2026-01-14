"""
视频合并工具
使用 moviepy 库替代 ffmpeg 命令行进行视频合并
"""
from typing import List
from pathlib import Path
import logging

try:
    from moviepy.editor import VideoFileClip, concatenate_videoclips
    MOVIEPY_AVAILABLE = True
except ImportError:
    MOVIEPY_AVAILABLE = False
    logging.warning("moviepy 未安装，视频合并功能不可用。请运行: pip install moviepy")


logger = logging.getLogger(__name__)


class VideoMerger:
    """视频合并器 - 使用 moviepy"""
    
    def __init__(self):
        """初始化视频合并器"""
        if not MOVIEPY_AVAILABLE:
            raise ImportError(
                "moviepy 库未安装。请运行: pip install moviepy\n"
                "或者: pip install moviepy[optional]  # 包含更多编解码器支持"
            )
        
        print("  ✓ 视频合并器初始化完成 (使用 moviepy)")
    
    def merge_videos(
        self, 
        video_paths: List[str], 
        output_path: str,
        method: str = "compose"
    ) -> str:
        """
        合并多个视频文件
        
        Args:
            video_paths: 视频文件路径列表
            output_path: 输出文件路径
            method: 合并方法
                - "compose": 使用 concatenate_videoclips (推荐)
                - "chain": 逐个拼接
                
        Returns:
            str: 输出文件路径
        """
        if not video_paths:
            raise ValueError("视频路径列表不能为空")
        
        # 验证所有视频文件存在
        for video_path in video_paths:
            if not Path(video_path).exists():
                raise FileNotFoundError(f"视频文件不存在: {video_path}")
        
        print(f"\n🎬 开始合并 {len(video_paths)} 个视频...")
        print(f"   方法: {method}")
        
        try:
            if method == "compose":
                return self._merge_with_concatenate(video_paths, output_path)
            elif method == "chain":
                return self._merge_with_chain(video_paths, output_path)
            else:
                raise ValueError(f"不支持的合并方法: {method}")
                
        except Exception as e:
            logger.error(f"视频合并失败: {e}")
            raise
    
    def _merge_with_concatenate(self, video_paths: List[str], output_path: str) -> str:
        """
        使用 concatenate_videoclips 合并视频（推荐方法）
        
        Args:
            video_paths: 视频文件路径列表
            output_path: 输出文件路径
            
        Returns:
            str: 输出文件路径
        """
        clips = []
        
        try:
            # 加载所有视频片段
            print("   📂 加载视频片段...")
            for i, video_path in enumerate(video_paths, 1):
                print(f"      {i}/{len(video_paths)}: {Path(video_path).name}")
                clip = VideoFileClip(video_path)
                clips.append(clip)
            
            # 合并视频
            print("   🔗 合并视频片段...")
            final_clip = concatenate_videoclips(clips, method="compose")
            
            # 输出视频
            print(f"   💾 写入输出文件: {Path(output_path).name}")
            final_clip.write_videofile(
                output_path,
                codec='libx264',
                audio_codec='aac',
                temp_audiofile='temp-audio.m4a',
                remove_temp=True,
                fps=24
            )
            
            # 清理资源
            print("   🧹 清理资源...")
            final_clip.close()
            for clip in clips:
                clip.close()
            
            print(f"   ✓ 视频合并完成: {output_path}")
            return output_path
            
        except Exception as e:
            # 确保清理资源
            for clip in clips:
                try:
                    clip.close()
                except:
                    pass
            raise e
    
    def _merge_with_chain(self, video_paths: List[str], output_path: str) -> str:
        """
        逐个拼接视频（备用方法）
        
        Args:
            video_paths: 视频文件路径列表
            output_path: 输出文件路径
            
        Returns:
            str: 输出文件路径
        """
        if len(video_paths) == 1:
            # 只有一个视频，直接复制
            import shutil
            shutil.copy(video_paths[0], output_path)
            return output_path
        
        clips = []
        
        try:
            # 加载所有视频片段
            print("   📂 加载视频片段...")
            for i, video_path in enumerate(video_paths, 1):
                print(f"      {i}/{len(video_paths)}: {Path(video_path).name}")
                clip = VideoFileClip(video_path)
                clips.append(clip)
            
            # 逐个拼接
            print("   🔗 逐个拼接视频...")
            result = clips[0]
            for i, clip in enumerate(clips[1:], 2):
                print(f"      拼接第 {i}/{len(clips)} 个片段...")
                result = concatenate_videoclips([result, clip])
            
            # 输出视频
            print(f"   💾 写入输出文件: {Path(output_path).name}")
            result.write_videofile(
                output_path,
                codec='libx264',
                audio_codec='aac',
                temp_audiofile='temp-audio.m4a',
                remove_temp=True,
                fps=24
            )
            
            # 清理资源
            print("   🧹 清理资源...")
            result.close()
            for clip in clips:
                clip.close()
            
            print(f"   ✓ 视频合并完成: {output_path}")
            return output_path
            
        except Exception as e:
            # 确保清理资源
            for clip in clips:
                try:
                    clip.close()
                except:
                    pass
            raise e
    
    def get_video_info(self, video_path: str) -> dict:
        """
        获取视频信息
        
        Args:
            video_path: 视频文件路径
            
        Returns:
            dict: 视频信息
        """
        if not Path(video_path).exists():
            raise FileNotFoundError(f"视频文件不存在: {video_path}")
        
        clip = VideoFileClip(video_path)
        
        info = {
            "duration": clip.duration,
            "fps": clip.fps,
            "size": clip.size,
            "width": clip.w,
            "height": clip.h,
            "aspect_ratio": f"{clip.w}:{clip.h}"
        }
        
        clip.close()
        
        return info
