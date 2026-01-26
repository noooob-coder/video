"""
新视频生成器
基于优化后的分镜图片生成独立视频，然后合并
支持 ffmpeg 和 moviepy 两种合并方式
"""
from typing import List, Optional, Dict, Any
import yaml
from pathlib import Path
from datetime import datetime
import subprocess
import os
import time

from ..models import Script, FinalVideo, ReviewStatus
from ..core.video_generator_api import VideoGeneratorAPI
from ..utils.video_merger import VideoMerger
from ..utils.content_filter import ContentFilter


class NewVideoGenerator:
    """新视频生成器"""

    def __init__(self, config_path: Optional[str] = None):
        """
        初始化新视频生成器

        Args:
            config_path: 配置文件路径
        """
        if config_path is None:
            config_path = Path(__file__).parent.parent.parent / "config" / "config.yaml"

        self._config_path = str(config_path)
        
        with open(config_path, 'r', encoding='utf-8') as f:
            self.config = yaml.safe_load(f)

        self.output_config = self.config['output']
        
        # 创建输出目录
        self.individual_videos_dir = Path(self.output_config.get('videos_dir', 'outputs/videos')) / "individual"
        self.individual_videos_dir.mkdir(parents=True, exist_ok=True)
        
        self.final_videos_dir = Path(self.output_config.get('final_videos_dir', 'outputs/final_videos'))
        self.final_videos_dir.mkdir(parents=True, exist_ok=True)

        # 初始化视频生成API客户端 (veo3.1)
        self.video_api = VideoGeneratorAPI(self._config_path)
        
        # 初始化视频合并器（moviepy）
        try:
            self.video_merger = VideoMerger()
            self.use_moviepy = True
        except ImportError:
            self.video_merger = None
            self.use_moviepy = False
            print("  ⚠️ moviepy 未安装，将使用 ffmpeg 合并视频")

        # 初始化内容过滤器
        self.content_filter = ContentFilter()

        print(f"  ✓ 新视频生成器初始化完成")

    def generate_videos_from_quad_grids(
        self,
        quad_grids: List[str],
        script: Script
    ) -> FinalVideo:
        """
        基于9个四宫格生成完整视频（新工作流 v4.0）
        
        Args:
            quad_grids: 9个四宫格图片路径列表
            script: 分镜脚本（9个镜头）
            
        Returns:
            FinalVideo: 最终合成的视频对象
        """
        print(f"开始基于四宫格生成{len(quad_grids)}个独立视频...")
        print(f"  使用四宫格模式（每个四宫格包含连续序列）")
        
        # 调试信息
        print(f"  剧本信息: shots={len(script.shots) if script.shots else 0}, scenes={len(script.scenes) if script.scenes else 0}")
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # Step 1: 为每个四宫格生成独立视频
        individual_videos = []
        
        # 使用 script.shots（结构化数据）而不是 script.scenes（字符串）
        shots_to_use = list(script.shots) if script.shots else list(script.scenes)
        
        # 确保镜头数量匹配
        if len(shots_to_use) < len(quad_grids):
            print(f"  ⚠️ 警告: 镜头数量({len(shots_to_use)})少于四宫格数量({len(quad_grids)})")
            while len(shots_to_use) < len(quad_grids):
                shots_to_use.append(shots_to_use[-1] if shots_to_use else {})
        
        print(f"  📊 最终数量: 四宫格={len(quad_grids)}, 镜头={len(shots_to_use)}")
        
        for i, (quad_grid_path, shot) in enumerate(zip(quad_grids, shots_to_use)):
            print(f"  生成视频 {i+1}/{len(quad_grids)}...")
            
            video_path = self._generate_video_from_quad_grid(
                quad_grid_path, shot, i + 1, timestamp, script
            )
            individual_videos.append(video_path)
        
        # Step 2: 合并所有视频
        print("开始合并所有视频...")
        final_video_path = self._merge_all_videos(individual_videos, timestamp)
        
        # 创建FinalVideo对象
        final_video = FinalVideo(
            script=script,
            segments=[],
            final_video_path=final_video_path
        )
        
        print(f"✓ 视频生成完成: {final_video_path}")
        return final_video

    def _generate_video_from_quad_grid(
        self,
        quad_grid_path: str,
        shot: dict,
        shot_number: int,
        timestamp: str,
        script: Script
    ) -> str:
        """
        基于四宫格生成单个视频（带重试机制）
        
        Args:
            quad_grid_path: 四宫格图片路径
            shot: 镜头信息
            shot_number: 镜头编号
            timestamp: 时间戳
            script: 剧本
            
        Returns:
            str: 生成的视频路径
        """
        video_filename = f"{timestamp}_shot_{shot_number:02d}.mp4"
        video_path = self.individual_videos_dir / video_filename
        
        # 构建视频生成提示词（基于四宫格）
        prompt = self._build_quad_grid_video_prompt(shot, shot_number, script)
        
        # 获取镜头时长
        duration = self._get_shot_duration(shot)
        
        # 获取重试配置
        retry_config = self.config['video_generation'].get('retry', {})
        max_retries = retry_config.get('max_retries', 3)
        retry_delay = retry_config.get('retry_delay', 10)
        backoff_multiplier = retry_config.get('backoff_multiplier', 1.5)
        
        # 重试循环
        last_error = None
        for attempt in range(max_retries):
            try:
                if attempt > 0:
                    delay = retry_delay * (backoff_multiplier ** (attempt - 1))
                    print(f"    ⏳ 等待 {delay:.1f} 秒后重试...")
                    time.sleep(delay)
                    print(f"    🔄 重试 {attempt + 1}/{max_retries}...")
                
                print(f"    🎬 生成镜头{shot_number}视频（{duration}秒，基于四宫格）...")
                
                # 使用单帧生成视频（四宫格作为参考）
                result_video_path = self.video_api.generate_from_image(
                    image_path=quad_grid_path,
                    prompt=prompt,
                    output_path=str(video_path),
                    duration=duration
                )
                
                if result_video_path and Path(result_video_path).exists():
                    print(f"    ✓ 镜头{shot_number}视频生成成功")
                    return result_video_path
                else:
                    raise ValueError(f"镜头{shot_number}视频生成失败：文件不存在")
                
            except TimeoutError as e:
                last_error = e
                print(f"    ⚠️ 镜头{shot_number}生成超时: {e}")
                if attempt < max_retries - 1:
                    print(f"    🔄 将在延长等待后重试...")
                    continue
                else:
                    print(f"    ❌ 镜头{shot_number}在{max_retries}次尝试后仍然超时")
                    
            except ValueError as e:
                last_error = e
                error_msg = str(e)
                
                # 检查是否是不可重试的错误
                if error_msg.startswith("UNRETRYABLE:"):
                    print(f"    ⚠️ 镜头{shot_number}生成失败: {error_msg.replace('UNRETRYABLE: ', '')}")
                    print(f"    ❌ 错误不可恢复（知名人物检测），停止重试")
                    print(f"    💡 建议：修改主题，避免使用真实人物描述")
                    break
                
                # 判断是否应该重试
                should_retry = False
                if "技术错误" in error_msg or "TECHNICAL_ERROR" in error_msg:
                    should_retry = True
                elif "生成超时" in error_msg or "TIMEOUT" in error_msg:
                    should_retry = True
                elif "无响应" in error_msg or "no URL found" in error_msg:
                    should_retry = True
                
                print(f"    ⚠️ 镜头{shot_number}生成失败: {e}")
                
                if should_retry and attempt < max_retries - 1:
                    print(f"    🔄 错误可恢复，将重试...")
                    continue
                else:
                    if not should_retry:
                        print(f"    ❌ 错误不可恢复，停止重试")
                    else:
                        print(f"    ❌ 镜头{shot_number}在{max_retries}次尝试后仍然失败")
                    break
                    
            except Exception as e:
                last_error = e
                print(f"    ⚠️ 镜头{shot_number}生成异常: {e}")
                if attempt < max_retries - 1:
                    print(f"    🔄 将重试...")
                    continue
                else:
                    print(f"    ❌ 镜头{shot_number}在{max_retries}次尝试后仍然失败")
        
        # 所有重试都失败了 - 终止程序
        error_message = f"镜头{shot_number}最终生成失败: {last_error}"
        print(f"    ❌ {error_message}")
        print(f"    💡 建议：检查API配额、网络连接或提示词内容")
        print(f"    🛑 程序终止")
        
        raise RuntimeError(error_message)

    def _build_quad_grid_video_prompt(self, shot: dict, shot_number: int, script: Script) -> str:
        """
        构建基于四宫格的视频生成提示词
        
        Args:
            shot: 镜头信息
            shot_number: 镜头编号
            script: 剧本
            
        Returns:
            str: 视频生成提示词
        """
        prompt = f"""⚠️⚠️⚠️ CRITICAL LANGUAGE REQUIREMENT ⚠️⚠️⚠️

YOU MUST RESPOND IN ENGLISH ONLY.
- ALL content MUST be in English
- This is NON-NEGOTIABLE for video generation compatibility

═══════════════════════════════════════════════════════════════

Generate a professional cinematic video for Shot {shot_number}/9 based on the provided QUAD GRID.

QUAD GRID REFERENCE:
The provided image is a 2x2 QUAD GRID showing 4 consecutive frames:
- Frame 1 (Top-Left): Beginning of the shot
- Frame 2 (Top-Right): Early progression
- Frame 3 (Bottom-Left): Mid-to-late progression
- Frame 4 (Bottom-Right): End of the shot

YOUR TASK:
Generate a smooth, continuous video that follows the sequence shown in the quad grid.
The video should naturally progress from Frame 1 to Frame 4.

STORY THEME: {script.theme}
"""
        
        if script.visual_style:
            prompt += f"VISUAL STYLE: {script.visual_style}\n"
        
        # 添加视觉内容
        prompt += self._add_visual_content_section(shot)
        
        # 添加摄像机运动
        prompt += self._add_camera_movement_section(shot, is_transition=False)
        
        # 添加导演备注
        prompt += self._add_director_note_section(shot)
        
        # 添加摄影器材
        prompt += self._add_camera_rig_section(script)
        
        # 添加四宫格特定要求
        prompt += """

QUAD GRID VIDEO GENERATION REQUIREMENTS:
1. FOLLOW THE SEQUENCE: The video must match the progression shown in the quad grid
2. SMOOTH TRANSITIONS: Create natural, fluid motion between the 4 key moments
3. VISUAL CONSISTENCY: Maintain the same subject, environment, and style throughout
4. TIMING: Distribute the 4 key moments evenly across the video duration
5. CONTINUITY: Ensure the video flows naturally from beginning to end

QUALITY REQUIREMENTS:
- High cinematic quality and smooth motion
- Professional video production standards
- Natural, realistic camera movement
- Preserve visual continuity with adjacent shots
"""
        
        # 内容安全检查
        is_safe, found_words = self.content_filter.check_content(prompt)
        if not is_safe:
            print(f"    ⚠️ 检测到敏感内容: {', '.join(found_words)}")
            prompt = self.content_filter.suggest_alternatives(prompt)
            print(f"    🔄 已自动替换敏感内容")
        
        return prompt

    def generate_all_videos(
        self,
        optimized_frames: List[str],
        script: Script,
        end_frames: Optional[List[str]] = None
    ) -> FinalVideo:
        """
        基于9张优化后的分镜图片生成完整视频
        
        Args:
            optimized_frames: 9张优化后的分镜图片路径列表（起始帧）
            script: 分镜脚本（9个镜头）
            end_frames: 9张尾帧路径列表（可选，用于首尾帧约束）
            
        Returns:
            FinalVideo: 最终合成的视频对象
        """
        print(f"开始生成{len(optimized_frames)}个独立视频...")
        if end_frames:
            print(f"  使用首尾帧约束模式（{len(end_frames)}个尾帧）")
        else:
            print(f"  使用单帧模式")
        
        # 调试信息
        print(f"  剧本信息: shots={len(script.shots) if script.shots else 0}, scenes={len(script.scenes) if script.scenes else 0}")
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # Step 1: 为每张图片生成独立视频
        individual_videos = []
        
        # 使用 script.shots（结构化数据）而不是 script.scenes（字符串）
        # 创建副本以避免修改原始数据
        shots_to_use = list(script.shots) if script.shots else list(script.scenes)
        
        # 确保镜头数量匹配
        if len(shots_to_use) < len(optimized_frames):
            print(f"  ⚠️ 警告: 镜头数量({len(shots_to_use)})少于帧数量({len(optimized_frames)})")
            # 使用最后一个镜头填充
            while len(shots_to_use) < len(optimized_frames):
                shots_to_use.append(shots_to_use[-1] if shots_to_use else {})
        
        # 确保尾帧数量匹配（如果提供了尾帧）
        if end_frames:
            if len(end_frames) < len(optimized_frames):
                print(f"  ⚠️ 警告: 尾帧数量({len(end_frames)})少于起始帧数量({len(optimized_frames)})")
                print(f"  🔧 自动填充缺失的尾帧（使用最后一个尾帧）")
                # 创建副本并填充
                end_frames = list(end_frames)
                while len(end_frames) < len(optimized_frames):
                    end_frames.append(end_frames[-1] if end_frames else None)
            elif len(end_frames) > len(optimized_frames):
                print(f"  ⚠️ 警告: 尾帧数量({len(end_frames)})多于起始帧数量({len(optimized_frames)})")
                print(f"  🔧 只使用前{len(optimized_frames)}个尾帧")
                end_frames = end_frames[:len(optimized_frames)]
        
        print(f"  📊 最终数量: 起始帧={len(optimized_frames)}, 镜头={len(shots_to_use)}, 尾帧={len(end_frames) if end_frames else 0}")
        
        # 调试信息：打印每个镜头的信息
        print(f"  🔍 调试信息:")
        print(f"     - optimized_frames 长度: {len(optimized_frames)}")
        print(f"     - shots_to_use 长度: {len(shots_to_use)}")
        print(f"     - end_frames 长度: {len(end_frames) if end_frames else 0}")
        if end_frames:
            for i, ef in enumerate(end_frames, 1):
                print(f"     - 尾帧{i}: {ef if ef else 'None'}")
        
        for i, (frame_path, shot) in enumerate(zip(optimized_frames, shots_to_use)):
            print(f"  生成视频 {i+1}/{len(optimized_frames)}...")
            
            # 获取对应的尾帧（如果有），安全检查索引
            end_frame_path = None
            if end_frames and i < len(end_frames):
                end_frame_path = end_frames[i]
            elif end_frames:
                print(f"    ⚠️ 警告: 镜头{i+1}没有对应的尾帧（这不应该发生）")
            
            video_path = self._generate_single_video(
                frame_path, shot, i + 1, timestamp, script, end_frame_path
            )
            individual_videos.append(video_path)
        
        # Step 2: 合并所有视频
        print("开始合并所有视频...")
        final_video_path = self._merge_all_videos(individual_videos, timestamp)
        
        # 创建FinalVideo对象
        final_video = FinalVideo(
            script=script,
            segments=[],  # 新流程不使用segments
            final_video_path=final_video_path
        )
        
        print(f"✓ 视频生成完成: {final_video_path}")
        return final_video

    def _generate_single_video(
        self,
        frame_path: str,
        shot: dict,
        shot_number: int,
        timestamp: str,
        script: Script,
        end_frame_path: Optional[str] = None
    ) -> str:
        """
        为单张分镜图片生成视频（带重试机制，支持首尾帧约束）
        
        Args:
            frame_path: 分镜图片路径（起始帧）
            shot: 镜头信息
            shot_number: 镜头编号
            timestamp: 时间戳
            script: 剧本
            end_frame_path: 尾帧路径（可选，用于首尾帧约束）
            
        Returns:
            str: 生成的视频路径
        """
        video_filename = f"{timestamp}_shot_{shot_number:02d}.mp4"
        video_path = self.individual_videos_dir / video_filename
        
        # 构建视频生成提示词（包含器材参数）
        # 如果有尾帧，则使用首尾帧约束模式
        is_transition = end_frame_path is not None
        prompt = self._build_video_prompt(shot, shot_number, script, is_transition)
        
        # 获取镜头时长
        duration = self._get_shot_duration(shot)
        
        # 获取重试配置
        retry_config = self.config['video_generation'].get('retry', {})
        max_retries = retry_config.get('max_retries', 3)
        retry_delay = retry_config.get('retry_delay', 10)
        backoff_multiplier = retry_config.get('backoff_multiplier', 1.5)
        
        # 重试循环
        last_error = None
        for attempt in range(max_retries):
            try:
                if attempt > 0:
                    # 计算退避延迟
                    delay = retry_delay * (backoff_multiplier ** (attempt - 1))
                    print(f"    ⏳ 等待 {delay:.1f} 秒后重试...")
                    time.sleep(delay)
                    print(f"    🔄 重试 {attempt + 1}/{max_retries}...")
                
                if end_frame_path:
                    print(f"    🎬 生成镜头{shot_number}视频（{duration}秒，首尾帧约束）...")
                    # 使用首尾帧约束生成视频
                    result_video_path = self.video_api.generate_transition(
                        from_image_path=frame_path,
                        to_image_path=end_frame_path,
                        prompt=prompt,
                        output_path=str(video_path),
                        duration=duration
                    )
                else:
                    print(f"    🎬 生成镜头{shot_number}视频（{duration}秒，单帧模式）...")
                    # 使用单帧生成视频
                    result_video_path = self.video_api.generate_from_image(
                        image_path=frame_path,
                        prompt=prompt,
                        output_path=str(video_path),
                        duration=duration
                    )
                
                if result_video_path and Path(result_video_path).exists():
                    print(f"    ✓ 镜头{shot_number}视频生成成功")
                    return result_video_path
                else:
                    raise ValueError(f"镜头{shot_number}视频生成失败：文件不存在")
                
            except TimeoutError as e:
                last_error = e
                print(f"    ⚠️ 镜头{shot_number}生成超时: {e}")
                if attempt < max_retries - 1:
                    print(f"    🔄 将在延长等待后重试...")
                    continue
                else:
                    print(f"    ❌ 镜头{shot_number}在{max_retries}次尝试后仍然超时")
                    
            except ValueError as e:
                last_error = e
                error_msg = str(e)
                
                # 检查是否是不可重试的错误
                if error_msg.startswith("UNRETRYABLE:"):
                    print(f"    ⚠️ 镜头{shot_number}生成失败: {error_msg.replace('UNRETRYABLE: ', '')}")
                    print(f"    ❌ 错误不可恢复（知名人物检测），停止重试")
                    print(f"    💡 建议：")
                    print(f"       1. 问题：Google Veo API 检测到内容中包含真实人物或名人")
                    print(f"       2. 解决方案：")
                    print(f"          - 修改主题，不要使用真实人物描述（如'白人指挥家'改为'虚拟指挥家'）")
                    print(f"          - 使用抽象或风格化的描述（如'卡通风格的指挥家'）")
                    print(f"          - 避免任何可能被识别为真实人物的特征描述")
                    print(f"       3. 当前主题包含了真实人物特征，建议重新生成剧本")
                    break
                
                # 判断是否应该重试
                should_retry = False
                if "技术错误" in error_msg or "TECHNICAL_ERROR" in error_msg:
                    should_retry = True
                elif "生成超时" in error_msg or "TIMEOUT" in error_msg:
                    should_retry = True
                elif "无响应" in error_msg or "no URL found" in error_msg:
                    should_retry = True
                
                print(f"    ⚠️ 镜头{shot_number}生成失败: {e}")
                
                if should_retry and attempt < max_retries - 1:
                    print(f"    🔄 错误可恢复，将重试...")
                    continue
                else:
                    if not should_retry:
                        print(f"    ❌ 错误不可恢复，停止重试")
                    else:
                        print(f"    ❌ 镜头{shot_number}在{max_retries}次尝试后仍然失败")
                    break
                    
            except Exception as e:
                last_error = e
                print(f"    ⚠️ 镜头{shot_number}生成异常: {e}")
                if attempt < max_retries - 1:
                    print(f"    🔄 将重试...")
                    continue
                else:
                    print(f"    ❌ 镜头{shot_number}在{max_retries}次尝试后仍然失败")
        
        # 所有重试都失败了 - 终止程序
        error_message = f"镜头{shot_number}最终生成失败: {last_error}"
        print(f"    ❌ {error_message}")
        print(f"    💡 建议：检查API配额、网络连接或提示词内容")
        print(f"    🛑 程序终止")
        
        # 抛出异常终止整个程序
        raise RuntimeError(error_message)

    def _get_shot_duration(self, shot: dict) -> int:
        """
        获取镜头时长
        
        Args:
            shot: 镜头信息
            
        Returns:
            int: 时长（秒）
        """
        # 从镜头信息中获取时长
        if hasattr(shot, 'duration'):
            return int(shot.duration)
        elif isinstance(shot, dict) and 'duration' in shot:
            return int(shot['duration'])
        else:
            # 默认时长
            return 6

    def _build_video_prompt(self, shot: dict, shot_number: int, script: Script, is_transition: bool = False) -> str:
        """
        构建视频生成提示词
        
        Args:
            shot: 镜头信息（ShotData 对象或 dict）
            shot_number: 镜头编号
            script: 剧本
            is_transition: 是否是首尾帧约束模式
            
        Returns:
            str: 视频生成提示词
        """
        prompt = f"""⚠️⚠️⚠️ CRITICAL LANGUAGE REQUIREMENT ⚠️⚠️⚠️

YOU MUST RESPOND IN ENGLISH ONLY.
- ALL content MUST be in English
- ALL descriptions MUST be in English
- This is NON-NEGOTIABLE for video generation compatibility

═══════════════════════════════════════════════════════════════

Generate a professional cinematic video for Shot {shot_number}/9.
"""
        
        # 如果是首尾帧约束模式，明确说明
        if is_transition:
            prompt += "\n⚠️ CRITICAL: START-END FRAME CONSTRAINT MODE"
            prompt += "\n- You are provided with TWO keyframes: START frame and END frame"
            prompt += "\n- MUST generate smooth transition video BETWEEN these two frames"
            prompt += "\n- START frame: Initial state of the shot"
            prompt += "\n- END frame: Final state of the shot (based on End Frame Intention)"
            prompt += "\n- Your task: Create natural, smooth motion from START to END"
            prompt += "\n- Preserve visual consistency: lighting, style, character appearance"
            prompt += "\n- Follow the camera movement and narrative intent to guide the transition"
            prompt += "\n"
        
        # 1. 主题和视觉风格
        prompt += f"\nSTORY THEME: {script.theme}"
        if script.visual_style:
            prompt += f"\nVISUAL STYLE: {script.visual_style}"
        
        # 2. 视觉内容
        prompt += self._add_visual_content_section(shot)
        
        # 3. 摄像机运动和叙事意图
        prompt += self._add_camera_movement_section(shot, is_transition)
        
        # 4. 导演备注
        prompt += self._add_director_note_section(shot)
        
        # 5. 摄影器材
        prompt += self._add_camera_rig_section(script)
        
        # 6. 质量要求
        prompt += self._add_quality_requirements(is_transition)
        
        # 7. 内容安全检查和过滤（知名人物检测）
        is_safe, found_words = self.content_filter.check_content(prompt)
        if not is_safe:
            print(f"    ⚠️ 检测到敏感内容: {', '.join(found_words)}")
            original_prompt = prompt
            prompt = self.content_filter.suggest_alternatives(prompt)
            print(f"    🔄 已自动替换敏感内容")
            print(f"    📝 原始提示词片段: {original_prompt[:100]}...")
            print(f"    ✓ 修改后提示词片段: {prompt[:100]}...")
        
        return prompt

    def _extract_field(self, shot: dict, field_name: str) -> str:
        """
        提取字段值（支持 ShotData 对象和 dict）
        
        Args:
            shot: 镜头信息
            field_name: 字段名
            
        Returns:
            str: 字段值
        """
        if hasattr(shot, field_name):
            value = getattr(shot, field_name, "")
            return str(value) if value else ""
        elif isinstance(shot, dict) and field_name in shot:
            value = shot[field_name]
            return str(value) if value else ""
        return ""



    def _add_visual_content_section(self, shot: dict) -> str:
        """添加视觉内容部分"""
        section = ""
        
        visual_desc = self._extract_field(shot, 'visual_description') or self._extract_field(shot, 'description')
        if visual_desc:
            section += f"\n\nVISUAL DESCRIPTION:\n{visual_desc}"
        
        shot_type = self._extract_field(shot, 'optical_rig')
        if shot_type:
            section += f"\n\nOPTICAL RIG: {shot_type}"
        
        return section

    def _add_camera_movement_section(self, shot: dict, is_transition: bool = False) -> str:
        """添加摄像机运动部分"""
        section = ""
        
        tri_axis = self._extract_field(shot, 'tri_axis_movement') or self._extract_field(shot, 'camera_movement')
        if tri_axis:
            section += f"\n\nTRI-AXIS CAMERA MOVEMENT:\n{tri_axis}"
            section += "\n\nIMPLEMENT THE CAMERA MOVEMENT:"
            section += "\n- Identify all axes involved in the movement"
            section += "\n- Simulate realistic camera rig operation (dolly, crane, pan-tilt head)"
            section += "\n- Ensure smooth, coordinated motion across all axes"
            section += "\n- Match movement speed and intensity to the narrative intent"
            
            if is_transition:
                section += "\n- CRITICAL: Camera movement must guide the transition from START to END frame"
                section += "\n- Use camera motion to create natural flow between the two keyframes"
        
        narrative_intent = self._extract_field(shot, 'narrative_intent')
        if narrative_intent:
            section += f"\n\nNARRATIVE INTENT: {narrative_intent}"
            section += "\n- Ensure the camera movement supports and reinforces this narrative intent"
            
            if is_transition:
                section += "\n- CRITICAL: The transition from START to END frame must fulfill this narrative intent"
        
        # 添加 End Frame Intention（结束帧意图）- 在所有模式下都使用
        end_frame_intention = self._extract_field(shot, 'end_frame_intention')
        if end_frame_intention:
            section += f"\n\nEND FRAME INTENTION (TARGET STATE):\n{end_frame_intention}"
            
            if is_transition:
                section += "\n\nCRITICAL TRANSITION REQUIREMENTS:"
                section += "\n- The END frame shows this specific state/composition"
                section += "\n- Your video MUST smoothly transition from START frame to achieve this END state"
                section += "\n- All motion (camera + subject) should naturally lead to this end state"
                section += "\n- Maintain physical plausibility: no teleportation or impossible jumps"
            else:
                section += "\n\nCRITICAL VIDEO END STATE:"
                section += "\n- The video MUST conclude with the subject and environment in this exact state"
                section += "\n- Plan the camera movement and action progression to reach this end state"
                section += "\n- The final frame of the video should match this intention precisely"
                section += "\n- This ensures continuity with the next shot"
        
        # 添加 Reference Anchor（一致性锚点）
        reference_anchor = self._extract_field(shot, 'reference_anchor')
        if reference_anchor:
            section += f"\n\nREFERENCE ANCHOR (CONSISTENCY):\n{reference_anchor}"
            section += "\n\nCRITICAL CONSISTENCY REQUIREMENTS:"
            section += "\n- MUST maintain the specified features across the entire shot"
            section += "\n- Use the specified consistency method (SoulID, Character Reference, etc.)"
            section += "\n- Preserve subject identity and appearance throughout the video"
            section += "\n- Ensure locked features remain consistent from frame to frame"
            
            if is_transition:
                section += "\n- CRITICAL: Maintain consistency while transitioning from START to END frame"
        
        return section



    def _add_director_note_section(self, shot: dict) -> str:
        """添加导演备注部分"""
        section = ""
        
        director_note = self._extract_field(shot, 'director_note')
        if director_note:
            section += f"\n\nDIRECTOR'S NOTE:\n{director_note}"
        
        return section

    def _add_camera_rig_section(self, script: Script) -> str:
        """添加摄影器材部分"""
        section = ""
        
        if script.camera_rig:
            section += "\n\nCAMERA RIG SPECIFICATIONS:"
            section += f"\n- Camera: {script.camera_rig.camera}"
            if script.camera_rig.lens:
                section += f"\n- Lens: {', '.join(script.camera_rig.lens)}"
            if script.camera_rig.film_stock:
                section += f"\n- Film Stock: {script.camera_rig.film_stock}"
            if script.camera_rig.focal_length:
                section += f"\n- Focal Length: {script.camera_rig.focal_length}"
            if script.camera_rig.aperture:
                section += f"\n- Aperture: {script.camera_rig.aperture}"
            section += f"\n- Aspect Ratio: {script.camera_rig.aspect_ratio}"
            if script.camera_rig.shutter:
                section += f"\n- Shutter: {script.camera_rig.shutter}"
            if script.camera_rig.texture:
                section += f"\n- Texture: {', '.join(script.camera_rig.texture)}"
        
        return section

    def _add_quality_requirements(self, is_transition: bool = False) -> str:
        """添加质量要求部分"""
        section = "\n\nQUALITY REQUIREMENTS:"
        section += "\n- Maintain high cinematic quality and smooth motion"
        section += "\n- Ensure professional video production standards"
        section += "\n- Coordinate all camera axes for natural, realistic movement"
        section += "\n- Preserve visual continuity with adjacent shots"
        
        if is_transition:
            section += "\n\nSTART-END FRAME TRANSITION QUALITY:"
            section += "\n- CRITICAL: Generate smooth, natural transition between START and END frames"
            section += "\n- No sudden jumps, teleportation, or impossible motion"
            section += "\n- Maintain consistent lighting, style, and character appearance"
            section += "\n- The transition should feel physically plausible and cinematically smooth"
            section += "\n- END frame state must match the provided END frame image"
        
        return section

    def _merge_all_videos(self, video_paths: List[str], timestamp: str) -> str:
        """
        合并所有视频为最终视频
        优先使用 moviepy，如果不可用则回退到 ffmpeg
        
        Args:
            video_paths: 所有视频路径列表
            timestamp: 时间戳
            
        Returns:
            str: 最终合并视频路径
        """
        final_video_filename = f"{timestamp}_final_video.mp4"
        final_video_path = self.final_videos_dir / final_video_filename
        
        # 验证视频文件
        valid_videos = []
        for video_path in video_paths:
            if Path(video_path).exists():
                valid_videos.append(video_path)
            else:
                print(f"    ⚠️ 视频文件不存在: {video_path}")
        
        if not valid_videos:
            print(f"    ❌ 没有有效的视频文件可以合并")
            return str(final_video_path)
        
        print(f"    📊 找到{len(valid_videos)}个有效视频文件")
        
        # 优先使用 moviepy
        if self.use_moviepy and self.video_merger:
            try:
                print(f"    🎬 使用 moviepy 合并视频...")
                result_path = self.video_merger.merge_videos(
                    valid_videos, 
                    str(final_video_path),
                    method="compose"
                )
                return result_path
            except Exception as e:
                print(f"    ⚠️ moviepy 合并失败: {e}")
                print(f"    🔄 回退到 ffmpeg...")
        
        # 回退到 ffmpeg
        return self._merge_with_ffmpeg(valid_videos, final_video_path, timestamp)
    
    def _merge_with_ffmpeg(self, video_paths: List[str], output_path: Path, timestamp: str) -> str:
        """
        使用 ffmpeg 合并视频（备用方法）
        
        Args:
            video_paths: 视频路径列表
            output_path: 输出路径
            timestamp: 时间戳
            
        Returns:
            str: 输出路径
        """
        try:
            # 检查FFmpeg是否可用
            try:
                ffmpeg_check = subprocess.run(['ffmpeg', '-version'], 
                                             capture_output=True, 
                                             text=True,
                                             timeout=5)
                if ffmpeg_check.returncode != 0:
                    raise FileNotFoundError("FFmpeg不可用")
            except (FileNotFoundError, subprocess.TimeoutExpired) as e:
                print(f"    ⚠️ FFmpeg未安装或不在PATH中")
                print(f"    💡 请安装FFmpeg: https://ffmpeg.org/download.html")
                print(f"    📝 跳过视频合并，独立视频已生成")
                # 返回第一个视频路径作为占位
                if video_paths:
                    return video_paths[0]
                return str(output_path)
            
            # 创建ffmpeg输入文件列表
            input_list_file = self.final_videos_dir / f"{timestamp}_input_list.txt"
            
            with open(input_list_file, 'w', encoding='utf-8') as f:
                for video_path in video_paths:
                    # 使用绝对路径并转换为正斜杠（FFmpeg兼容性更好）
                    abs_path = os.path.abspath(video_path).replace('\\', '/')
                    f.write(f"file '{abs_path}'\n")
            
            # 使用ffmpeg合并视频
            cmd = [
                'ffmpeg',
                '-f', 'concat',
                '-safe', '0',
                '-i', str(input_list_file),
                '-c', 'copy',
                '-y',  # 覆盖输出文件
                str(output_path)
            ]
            
            print(f"    🔧 执行 ffmpeg 视频合并...")
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
            
            if result.returncode == 0:
                print(f"    ✓ 视频合并成功: {output_path.name}")
                # 清理临时文件
                try:
                    input_list_file.unlink()
                except:
                    pass
                return str(output_path)
            else:
                print(f"    ❌ 视频合并失败: {result.stderr}")
                print(f"    💡 独立视频已生成在: {self.individual_videos_dir}")
                return str(output_path)
                
        except subprocess.TimeoutExpired:
            print(f"    ❌ 视频合并超时（超过5分钟）")
            print(f"    💡 独立视频已生成在: {self.individual_videos_dir}")
            return str(output_path)
        except Exception as e:
            print(f"    ❌ 视频合并异常: {e}")
            print(f"    💡 独立视频已生成在: {self.individual_videos_dir}")
            return str(output_path)

    def generate_video_with_metadata(
        self,
        optimized_frames: List[str],
        script: Script,
        metadata: Dict[str, Any] = None
    ) -> FinalVideo:
        """
        生成带有元数据的视频
        
        Args:
            optimized_frames: 优化后的分镜图片列表
            script: 剧本
            metadata: 额外的元数据
            
        Returns:
            FinalVideo: 最终视频对象
        """
        print("开始生成带元数据的视频...")
        
        # 调用主要的视频生成方法
        final_video = self.generate_all_videos(optimized_frames, script)
        
        # 添加元数据
        if metadata:
            for key, value in metadata.items():
                setattr(final_video, key, value)
        
        return final_video