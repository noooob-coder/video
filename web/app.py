"""
FastAPI Web应用主入口
基于统一AI视频生成系统的Web接口
"""
import sys
import os
from pathlib import Path
from fastapi import FastAPI, WebSocket, HTTPException, BackgroundTasks, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
import asyncio
import json
from datetime import datetime
import uuid
import os

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))
os.chdir(project_root)

from src.simplified_pipeline import (
    generate_video_from_theme_simplified, 
    generate_video_from_script_simplified,
    SimplifiedPipelineConfig
)
from src.models import ReviewStatus, Script
from auth import auth_manager, User
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import httpx

app = FastAPI(title="AI视频生成系统", version="2.0.0")
security = HTTPBearer()

# CORS配置 - 允许前端访问
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 存储活跃的WebSocket连接
active_connections: dict[str, WebSocket] = {}

# 存储任务状态
tasks_db: dict[str, dict] = {}


class NewVideoGenerationRequest(BaseModel):
    """新工作流视频生成请求"""
    mode: str  # 'theme', 'script' (移除inspiration模式，简化为主题模式)
    content: str
    style: str = "cinematic"
    special_requests: str = ""
    style_prefix: Optional[str] = "cinematic, high quality, 4k"
    enable_rag: bool = True
    auto_approve: bool = False
    max_retry: int = 3


class GoogleTokenRequest(BaseModel):
    """Google Token请求"""
    token: str


class LoginResponse(BaseModel):
    """登录响应"""
    access_token: str
    user: dict
    message: str


@app.post("/api/auth/google", response_model=LoginResponse)
async def google_login(request: GoogleTokenRequest):
    """Google OAuth登录"""
    try:
        import jwt as pyjwt
        
        # 验证Google ID token
        # Google ID token 是一个JWT，需要验证签名
        try:
            # 首先不验证签名地解码，获取 kid（密钥ID）
            unverified_header = pyjwt.get_unverified_header(request.token)
            
            # 获取Google的公钥
            async with httpx.AsyncClient() as client:
                certs_response = await client.get("https://www.googleapis.com/oauth2/v1/certs")
                certs = certs_response.json()
            
            # 获取对应的公钥
            kid = unverified_header.get("kid")
            if kid not in certs:
                raise HTTPException(status_code=401, detail="无效的token密钥")
            
            public_key = certs[kid]
            
            # 验证token签名
            google_user_data = pyjwt.decode(
                request.token,
                public_key,
                algorithms=["RS256"],
                audience=os.getenv("NEXT_PUBLIC_GOOGLE_CLIENT_ID", "670245860232-u006n7b2ndejrm0o3akqcmsabndkh91n.apps.googleusercontent.com")
            )
        except pyjwt.ExpiredSignatureError:
            raise HTTPException(status_code=401, detail="Token已过期")
        except pyjwt.InvalidTokenError as e:
            raise HTTPException(status_code=401, detail=f"Token验证失败: {str(e)}")
        
        # 创建或更新用户
        user = auth_manager.create_or_update_user(google_user_data)
        
        # 创建JWT token
        access_token = auth_manager.create_token(user)
        
        return LoginResponse(
            access_token=access_token,
            user={
                "id": user.id,
                "email": user.email,
                "name": user.name,
                "picture": user.picture
            },
            message="登录成功"
        )
    
    except HTTPException:
        raise
    except Exception as e:
        print(f"Google登录错误: {str(e)}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=400, detail=f"登录失败: {str(e)}")


@app.post("/api/auth/logout")
async def logout(credentials: HTTPAuthorizationCredentials = None):
    """登出"""
    if credentials:
        token_data = auth_manager.verify_token(credentials.credentials)
        if token_data:
            auth_manager.logout(token_data.user_id)
    
    return {"message": "登出成功"}


@app.get("/api/auth/me")
async def get_current_user(credentials: HTTPAuthorizationCredentials = None):
    """获取当前用户信息"""
    if not credentials:
        raise HTTPException(status_code=401, detail="未授权")
    
    token_data = auth_manager.verify_token(credentials.credentials)
    if not token_data:
        raise HTTPException(status_code=401, detail="Token无效")
    
    user = auth_manager.get_user(token_data.user_id)
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")
    
    return {
        "id": user.id,
        "email": user.email,
        "name": user.name,
        "picture": user.picture
    }


class TaskResponse(BaseModel):
    """任务响应"""
    task_id: str
    status: str
    message: str


@app.get("/")
async def root():
    """根路径"""
    return {"message": "AI视频生成系统API", "version": "1.0.0"}


@app.get("/api/health")
async def health_check():
    """健康检查"""
    return {"status": "healthy", "timestamp": datetime.now().isoformat()}


@app.post("/api/tasks/create", response_model=TaskResponse)
async def create_task(request: NewVideoGenerationRequest, background_tasks: BackgroundTasks):
    """创建新工作流视频生成任务"""
    if not request.content or not request.content.strip():
        raise HTTPException(status_code=400, detail="内容不能为空")
    
    if request.mode not in ['theme', 'script']:  # 移除inspiration模式
        raise HTTPException(status_code=400, detail="无效的模式，支持: theme, script")
    
    # 生成任务ID
    task_id = str(uuid.uuid4())
    
    # 初始化任务状态
    tasks_db[task_id] = {
        "task_id": task_id,
        "mode": request.mode,
        "content": request.content,
        "style": request.style,
        "special_requests": request.special_requests,
        "style_prefix": request.style_prefix,
        "enable_rag": request.enable_rag,
        "auto_approve": request.auto_approve,
        "max_retry": request.max_retry,
        "status": "pending",
        "progress": 0,
        "current_step": "初始化新工作流",
        "current_stage": None,
        "stages_completed": [],
        "created_at": datetime.now().isoformat(),
        "updated_at": datetime.now().isoformat(),
        "result": None,
        "error": None,
        "script": None,
        "mood_board": None,
        "character_view": None,
        "final_video_path": None
    }
    
    # 在后台执行新工作流任务
    background_tasks.add_task(execute_new_video_generation, task_id, request)
    
    return TaskResponse(
        task_id=task_id,
        status="pending",
        message="新工作流任务已创建，开始处理"
    )


@app.get("/api/tasks/{task_id}")
async def get_task(task_id: str):
    """获取任务状态"""
    if task_id not in tasks_db:
        raise HTTPException(status_code=404, detail="任务不存在")
    
    return tasks_db[task_id]


@app.get("/api/tasks")
async def list_tasks(limit: int = 50, offset: int = 0):
    """获取任务列表"""
    all_tasks = list(tasks_db.values())
    # 按创建时间倒序排列
    all_tasks.sort(key=lambda x: x["created_at"], reverse=True)
    
    return {
        "total": len(all_tasks),
        "tasks": all_tasks[offset:offset + limit]
    }


@app.delete("/api/tasks/{task_id}")
async def delete_task(task_id: str):
    """删除任务"""
    if task_id not in tasks_db:
        raise HTTPException(status_code=404, detail="任务不存在")
    
    # TODO: 清理相关文件
    del tasks_db[task_id]
    
    return {"message": "任务已删除"}


@app.websocket("/ws/{task_id}")
async def websocket_endpoint(websocket: WebSocket, task_id: str):
    """WebSocket连接 - 实时推送任务进度"""
    await websocket.accept()
    active_connections[task_id] = websocket
    
    try:
        # 发送当前任务状态
        if task_id in tasks_db:
            await websocket.send_json(tasks_db[task_id])
        
        # 保持连接
        while True:
            # 接收客户端消息（心跳）
            data = await websocket.receive_text()
            
            # 发送最新状态
            if task_id in tasks_db:
                await websocket.send_json(tasks_db[task_id])
            
            await asyncio.sleep(1)
            
    except Exception as e:
        print(f"WebSocket错误: {e}")
    finally:
        if task_id in active_connections:
            del active_connections[task_id]


async def send_progress_update(task_id: str, update: dict):
    """发送进度更新到WebSocket客户端"""
    if task_id in active_connections:
        try:
            await active_connections[task_id].send_json(update)
        except Exception as e:
            print(f"发送进度更新失败: {e}")


async def extract_main_subject_description(script: Script) -> str:
    """
    从剧本中提取主要主体的详细描述（可能是角色、物体、场所等）
    
    Args:
        script: 剧本对象
        
    Returns:
        详细的主体描述
    """
    # 基础描述
    base_description = f"剧本《{script.theme}》中的主要主体"
    
    if not hasattr(script, 'content') or not script.content:
        return base_description
    
    # 分析剧本内容
    content = script.content.lower()
    theme_lower = script.theme.lower()
    
    # 主体类型识别
    subject_type = identify_subject_type(content, theme_lower)
    subject_traits = []
    
    if subject_type == "character":
        subject_traits = extract_character_traits(content)
    elif subject_type == "creature":
        subject_traits = extract_creature_traits(content, theme_lower)
    elif subject_type == "object":
        subject_traits = extract_object_traits(content, theme_lower)
    elif subject_type == "location":
        subject_traits = extract_location_traits(content, theme_lower)
    elif subject_type == "vehicle":
        subject_traits = extract_vehicle_traits(content, theme_lower)
    else:
        subject_traits = ["现代风格", "自然外观"]
    
    # 构建详细描述
    if subject_traits:
        detailed_description = f"{base_description}，类型：{subject_type}，特征：{', '.join(subject_traits)}"
    else:
        detailed_description = f"{base_description}，类型：{subject_type}，现代风格"
    
    return detailed_description


def identify_subject_type(content: str, theme: str) -> str:
    """识别主体类型"""
    
    # 角色类型
    if any(word in content or word in theme for word in [
        '人', '角色', '他', '她', '男', '女', 'character', 'person', 'man', 'woman', 'hero', 'protagonist'
    ]):
        return "character"
    
    # 生物类型
    if any(word in content or word in theme for word in [
        '动物', '生物', '怪物', '龙', '鸟', '鱼', 'animal', 'creature', 'monster', 'dragon', 'beast', 'alien'
    ]):
        return "creature"
    
    # 交通工具
    if any(word in content or word in theme for word in [
        '车', '船', '飞机', '火箭', '宇宙飞船', 'car', 'ship', 'plane', 'rocket', 'spaceship', 'vehicle'
    ]):
        return "vehicle"
    
    # 地点/场所
    if any(word in content or word in theme for word in [
        '星球', '城市', '建筑', '房子', '宫殿', '星球', 'planet', 'city', 'building', 'house', 'palace', 'world'
    ]):
        return "location"
    
    # 物体
    if any(word in content or word in theme for word in [
        '机器', '机器人', '武器', '宝石', '神器', 'robot', 'machine', 'weapon', 'artifact', 'device', 'object'
    ]):
        return "object"
    
    return "character"  # 默认为角色


def extract_character_traits(content: str) -> list:
    """提取角色特征"""
    traits = []
    
    # 性别
    if any(word in content for word in ['他', '男', 'he', 'him', 'man', 'boy']):
        traits.append("男性")
    elif any(word in content for word in ['她', '女', 'she', 'her', 'woman', 'girl']):
        traits.append("女性")
    
    # 年龄
    if any(word in content for word in ['孩子', '小孩', '儿童', 'child', 'kid']):
        traits.append("儿童")
    elif any(word in content for word in ['青年', '年轻', 'young', 'teenager']):
        traits.append("年轻人")
    elif any(word in content for word in ['老人', '老者', 'old', 'elderly']):
        traits.append("老年人")
    
    return traits


def extract_creature_traits(content: str, theme: str) -> list:
    """提取生物特征"""
    traits = []
    
    # 生物类型
    creature_types = {
        '龙': ['龙', 'dragon'],
        '鸟类': ['鸟', '鹰', '凤凰', 'bird', 'eagle', 'phoenix'],
        '海洋生物': ['鱼', '鲸鱼', '海豚', 'fish', 'whale', 'dolphin'],
        '外星生物': ['外星人', '异形', 'alien', 'extraterrestrial'],
        '神话生物': ['独角兽', '狮鹫', 'unicorn', 'griffin']
    }
    
    for creature_type, keywords in creature_types.items():
        if any(keyword in content or keyword in theme for keyword in keywords):
            traits.append(creature_type)
            break
    
    # 大小特征
    if any(word in content or word in theme for word in ['巨大', '巨型', 'giant', 'huge', 'massive']):
        traits.append("巨大体型")
    elif any(word in content or word in theme for word in ['小', '迷你', 'small', 'tiny', 'mini']):
        traits.append("小型体型")
    
    return traits


def extract_object_traits(content: str, theme: str) -> list:
    """提取物体特征"""
    traits = []
    
    # 物体类型
    object_types = {
        '机器人': ['机器人', '人工智能', 'robot', 'android', 'ai'],
        '飞行器': ['飞船', '无人机', 'spacecraft', 'drone', 'ufo'],
        '武器': ['剑', '枪', '激光', 'sword', 'gun', 'laser'],
        '神器': ['宝石', '水晶', '神器', 'gem', 'crystal', 'artifact']
    }
    
    for obj_type, keywords in object_types.items():
        if any(keyword in content or keyword in theme for keyword in keywords):
            traits.append(obj_type)
            break
    
    # 材质特征
    if any(word in content or word in theme for word in ['金属', '钢铁', 'metal', 'steel']):
        traits.append("金属材质")
    elif any(word in content or word in theme for word in ['水晶', '玻璃', 'crystal', 'glass']):
        traits.append("透明材质")
    
    return traits


def extract_location_traits(content: str, theme: str) -> list:
    """提取地点特征"""
    traits = []
    
    # 地点类型
    location_types = {
        '星球': ['星球', '行星', 'planet', 'world'],
        '城市': ['城市', '都市', 'city', 'metropolis'],
        '建筑': ['建筑', '宫殿', '城堡', 'building', 'palace', 'castle'],
        '自然环境': ['森林', '海洋', '山脉', 'forest', 'ocean', 'mountain']
    }
    
    for loc_type, keywords in location_types.items():
        if any(keyword in content or keyword in theme for keyword in keywords):
            traits.append(loc_type)
            break
    
    # 环境特征
    if any(word in content or word in theme for word in ['未来', '科幻', 'futuristic', 'sci-fi']):
        traits.append("未来风格")
    elif any(word in content or word in theme for word in ['古代', '古典', 'ancient', 'classical']):
        traits.append("古典风格")
    
    return traits


def extract_vehicle_traits(content: str, theme: str) -> list:
    """提取交通工具特征"""
    traits = []
    
    # 交通工具类型
    vehicle_types = {
        '宇宙飞船': ['宇宙飞船', '飞船', 'spaceship', 'spacecraft'],
        '汽车': ['汽车', '车', 'car', 'automobile'],
        '飞机': ['飞机', '战斗机', 'plane', 'aircraft', 'fighter'],
        '船只': ['船', '舰', 'ship', 'boat', 'vessel']
    }
    
    for vehicle_type, keywords in vehicle_types.items():
        if any(keyword in content or keyword in theme for keyword in keywords):
            traits.append(vehicle_type)
            break
    
    return traits


async def execute_new_video_generation(task_id: str, request: NewVideoGenerationRequest):
    """执行新工作流视频生成任务（后台任务）"""
    try:
        # 更新状态为处理中
        tasks_db[task_id]["status"] = "processing"
        tasks_db[task_id]["current_step"] = "初始化新工作流"
        tasks_db[task_id]["progress"] = 5
        await send_progress_update(task_id, tasks_db[task_id])
        
        # 创建简化版工作流配置
        config = SimplifiedPipelineConfig(
            enable_rag=request.enable_rag,
            auto_approve=request.auto_approve,
            max_retry=request.max_retry
        )
        
        # 根据模式执行不同的流程
        if request.mode == 'theme':
            await execute_theme_mode_simplified(task_id, config, request)
        elif request.mode == 'script':
            await execute_script_mode_simplified(task_id, config, request)
        
    except Exception as e:
        # 错误处理
        tasks_db[task_id]["status"] = "failed"
        tasks_db[task_id]["error"] = str(e)
        tasks_db[task_id]["updated_at"] = datetime.now().isoformat()
        await send_progress_update(task_id, tasks_db[task_id])
        print(f"简化版工作流任务执行失败: {e}")
        import traceback
        traceback.print_exc()


async def execute_theme_mode_simplified(task_id: str, config: SimplifiedPipelineConfig, request: NewVideoGenerationRequest):
    """执行简化版工作流的主题模式视频生成"""
    try:
        # 更新任务状态
        tasks_db[task_id]["current_step"] = "开始简化版工作流主题模式生成"
        tasks_db[task_id]["current_stage"] = "theme_to_video_simplified"
        tasks_db[task_id]["progress"] = 10
        await send_progress_update(task_id, tasks_db[task_id])
        
        # 准备风格偏好
        style_preferences = {
            "style_prefix": request.style_prefix
        } if request.style_prefix else None
        
        print(f"    🚀 开始简化版工作流主题生成流程...")
        
        # 调用简化版工作流
        final_video = await generate_video_from_theme_simplified(
            theme=request.content,
            style=request.style,
            special_requests=request.special_requests,
            style_preferences=style_preferences,
            config=config
        )
        
        print(f"    ✅ 简化版工作流主题生成流程完成")
        
        # 更新任务结果
        tasks_db[task_id]["status"] = "completed"
        tasks_db[task_id]["progress"] = 100
        tasks_db[task_id]["current_step"] = "简化版工作流视频生成完成"
        tasks_db[task_id]["final_video_path"] = final_video.final_video_path
        tasks_db[task_id]["updated_at"] = datetime.now().isoformat()
        
        # 提取结果信息用于前端显示
        if hasattr(final_video, 'mood_board') and final_video.mood_board:
            tasks_db[task_id]["mood_board"] = {
                "mood_board_path": final_video.mood_board.mood_board_path,
                "color_palette": final_video.mood_board.color_palette,
                "style_keywords": final_video.mood_board.style_keywords,
                "visual_style_guide": final_video.mood_board.visual_style_guide
            }
        
        if hasattr(final_video, 'character_view') and final_video.character_view:
            tasks_db[task_id]["character_view"] = {
                "character_view_path": final_video.character_view.character_view_path,
                "character_description": final_video.character_view.character_description
            }
        
        await send_progress_update(task_id, tasks_db[task_id])
        
    except Exception as e:
        tasks_db[task_id]["status"] = "failed"
        tasks_db[task_id]["error"] = f"简化版工作流主题模式失败: {str(e)}"
        tasks_db[task_id]["updated_at"] = datetime.now().isoformat()
        await send_progress_update(task_id, tasks_db[task_id])
        print(f"简化版工作流主题模式执行失败: {e}")
        import traceback
        traceback.print_exc()


async def execute_script_mode_simplified(task_id: str, config: SimplifiedPipelineConfig, request: NewVideoGenerationRequest):
    """执行简化版工作流的剧本模式视频生成"""
    try:
        # 更新任务状态
        tasks_db[task_id]["current_step"] = "开始简化版工作流剧本模式生成"
        tasks_db[task_id]["current_stage"] = "script_to_video_simplified"
        tasks_db[task_id]["progress"] = 10
        await send_progress_update(task_id, tasks_db[task_id])
        
        # 创建Script对象（简化处理）
        script = Script(
            theme="用户提供的剧本",
            content=request.content,
            scenes=request.content.split('\n')  # 简单按行分割
        )
        
        # 准备风格偏好
        style_preferences = {
            "style_prefix": request.style_prefix
        } if request.style_prefix else None
        
        print(f"    🚀 开始简化版工作流剧本生成流程...")
        
        # 调用简化版工作流
        final_video = await generate_video_from_script_simplified(
            script=script,
            style_preferences=style_preferences,
            config=config
        )
        
        print(f"    ✅ 简化版工作流剧本生成流程完成")
        
        # 更新任务结果
        tasks_db[task_id]["status"] = "completed"
        tasks_db[task_id]["progress"] = 100
        tasks_db[task_id]["current_step"] = "简化版工作流视频生成完成"
        tasks_db[task_id]["final_video_path"] = final_video.final_video_path
        tasks_db[task_id]["updated_at"] = datetime.now().isoformat()
        
        # 提取结果信息用于前端显示
        if hasattr(final_video, 'mood_board') and final_video.mood_board:
            tasks_db[task_id]["mood_board"] = {
                "mood_board_path": final_video.mood_board.mood_board_path,
                "color_palette": final_video.mood_board.color_palette,
                "style_keywords": final_video.mood_board.style_keywords,
                "visual_style_guide": final_video.mood_board.visual_style_guide
            }
        
        if hasattr(final_video, 'character_view') and final_video.character_view:
            tasks_db[task_id]["character_view"] = {
                "character_view_path": final_video.character_view.character_view_path,
                "character_description": final_video.character_view.character_description
            }
        
        await send_progress_update(task_id, tasks_db[task_id])
        
    except Exception as e:
        tasks_db[task_id]["status"] = "failed"
        tasks_db[task_id]["error"] = f"简化版工作流剧本模式失败: {str(e)}"
        tasks_db[task_id]["updated_at"] = datetime.now().isoformat()
        await send_progress_update(task_id, tasks_db[task_id])
        print(f"简化版工作流剧本模式执行失败: {e}")
        import traceback
        traceback.print_exc()


async def execute_inspiration_mode(task_id: str, pipeline: UnifiedPipeline, request: UnifiedVideoGenerationRequest):
    """执行灵感模式的视频生成"""
    
    # 构建风格偏好参数
    style_preferences = None
    if request.style_prefix:
        style_preferences = {"style_prefix": request.style_prefix}
    
    # 直接调用完整的灵感生成流程（包含概念设计→剧本生成→Stage 4-8）
    tasks_db[task_id]["current_step"] = "从灵感生成完整视频（概念→剧本→情绪板→角色→分段→种子帧→九宫格→视频）"
    tasks_db[task_id]["current_stage"] = "inspiration_to_video_complete"
    tasks_db[task_id]["progress"] = 10
    await send_progress_update(task_id, tasks_db[task_id])
    
    print(f"    🚀 开始完整灵感生成流程...")
    final_video = await pipeline.generate_video_from_inspiration(request.content, style_preferences)
    print(f"    ✅ 完整灵感生成流程完成")
    
    # 提取结果信息用于前端显示（从final_video中提取或设置默认值）
    tasks_db[task_id]["concept_design"] = {
        "core_theme": "从灵感提取的主题",
        "theme_statement": "主题陈述",
        "emotional_goal": "情感目标",
        "genre": "剧情",
        "tone": "基调",
        "characters": []
    }
    
    tasks_db[task_id]["script"] = {
        "content": "灵感生成的剧本内容",
        "scenes": [],
        "has_character": True
    }
    
    # 从统一管道结果中提取各阶段信息用于前端显示
    if hasattr(final_video, 'mood_board') and final_video.mood_board:
        tasks_db[task_id]["mood_board"] = {
            "color_palette": final_video.mood_board.color_palette,
            "style_keywords": final_video.mood_board.style_keywords,
            "mood_images": final_video.mood_board.mood_images,
            "visual_style_guide": final_video.mood_board.visual_style_guide
        }
    
    if hasattr(final_video, 'character_view') and final_video.character_view:
        tasks_db[task_id]["character_view"] = {
            "character_view_path": final_video.character_view.character_view_path,
            "character_description": final_video.character_view.character_description
        }
    else:
        tasks_db[task_id]["character_view"] = {
            "character_view_path": None,
            "character_description": "无特定主体"
        }
    
    tasks_db[task_id]["final_video"] = {
        "video_path": final_video.final_video_path,
        "segments_count": len(final_video.segments) if hasattr(final_video, 'segments') else 3
    }
    tasks_db[task_id]["stages_completed"].extend(["concept_design", "script_writing", "mood_board", "character_view", "inspiration_to_video_complete", "final_video"])
    
    # 完成
    tasks_db[task_id]["status"] = "completed"
    tasks_db[task_id]["current_step"] = "完成"
    tasks_db[task_id]["current_stage"] = "completed"
    tasks_db[task_id]["progress"] = 100
    tasks_db[task_id]["result"] = {
        "final_video_path": final_video.final_video_path,
        "message": "视频生成完成"
    }
    await send_progress_update(task_id, tasks_db[task_id])


async def execute_theme_mode(task_id: str, pipeline: UnifiedPipeline, request: UnifiedVideoGenerationRequest):
    """执行主题模式的视频生成"""
    
    # 构建风格偏好参数
    style_preferences = None
    if request.style_prefix:
        style_preferences = {"style_prefix": request.style_prefix}
    
    # 直接调用完整的主题生成流程（包含剧本生成 + Stage 4-8）
    tasks_db[task_id]["current_step"] = "从主题生成完整视频（剧本→情绪板→角色→分段→种子帧→九宫格→视频）"
    tasks_db[task_id]["current_stage"] = "theme_to_video_complete"
    tasks_db[task_id]["progress"] = 20
    await send_progress_update(task_id, tasks_db[task_id])
    
    print(f"    🚀 开始完整主题生成流程...")
    final_video = await pipeline.generate_video_from_theme(request.content, style_preferences)
    print(f"    ✅ 完整主题生成流程完成")
    
    # 提取结果信息用于前端显示
    # 剧本信息（从final_video中提取或重新获取）
    tasks_db[task_id]["script"] = {
        "content": "主题生成的剧本内容",  # TODO: 从final_video中提取
        "scenes": [],
        "has_character": True
    }
    
    # 从统一管道结果中提取各阶段信息用于前端显示
    if hasattr(final_video, 'mood_board') and final_video.mood_board:
        tasks_db[task_id]["mood_board"] = {
            "color_palette": final_video.mood_board.color_palette,
            "style_keywords": final_video.mood_board.style_keywords,
            "mood_images": final_video.mood_board.mood_images,
            "visual_style_guide": final_video.mood_board.visual_style_guide
        }
    
    if hasattr(final_video, 'character_view') and final_video.character_view:
        tasks_db[task_id]["character_view"] = {
            "character_view_path": final_video.character_view.character_view_path,
            "character_description": final_video.character_view.character_description
        }
    else:
        tasks_db[task_id]["character_view"] = {
            "character_view_path": None,
            "character_description": "无特定主体"
        }
    
    tasks_db[task_id]["final_video"] = {
        "video_path": final_video.final_video_path,
        "segments_count": len(final_video.segments) if hasattr(final_video, 'segments') else 3
    }
    tasks_db[task_id]["stages_completed"].extend(["script_generation", "mood_board", "character_view", "theme_to_video_complete", "final_video"])
    
    # 完成
    tasks_db[task_id]["status"] = "completed"
    tasks_db[task_id]["current_step"] = "完成"
    tasks_db[task_id]["current_stage"] = "completed"
    tasks_db[task_id]["progress"] = 100
    tasks_db[task_id]["result"] = {
        "final_video_path": final_video.final_video_path,
        "message": "视频生成完成"
    }
    await send_progress_update(task_id, tasks_db[task_id])


async def execute_script_mode(task_id: str, pipeline: UnifiedPipeline, request: UnifiedVideoGenerationRequest):
    """执行剧本模式的视频生成"""
    
    # 构建风格偏好参数
    style_preferences = None
    if request.style_prefix:
        style_preferences = {"style_prefix": request.style_prefix}
    
    # 创建Script对象
    script = Script(
        theme="用户提供的剧本",
        content=request.content,
        scenes=[],  # TODO: 解析场景
        has_main_character=True  # 假设有主角
    )
    
    # 直接调用完整的剧本生成流程（只执行Stage 4-8）
    tasks_db[task_id]["current_step"] = "从剧本生成完整视频（情绪板→角色→分段→种子帧→九宫格→视频）"
    tasks_db[task_id]["current_stage"] = "script_to_video_complete"
    tasks_db[task_id]["progress"] = 10
    await send_progress_update(task_id, tasks_db[task_id])
    
    print(f"    🚀 开始完整剧本生成流程...")
    final_video = await pipeline.generate_video_from_script(script, style_preferences)
    print(f"    ✅ 完整剧本生成流程完成")
    
    # 提取结果信息用于前端显示
    tasks_db[task_id]["script"] = {
        "content": script.content,
        "scenes": script.scenes,
        "has_character": script.has_main_character
    }
    
    # 从统一管道结果中提取各阶段信息用于前端显示
    if hasattr(final_video, 'mood_board') and final_video.mood_board:
        tasks_db[task_id]["mood_board"] = {
            "color_palette": final_video.mood_board.color_palette,
            "style_keywords": final_video.mood_board.style_keywords,
            "mood_images": final_video.mood_board.mood_images,
            "visual_style_guide": final_video.mood_board.visual_style_guide
        }
    
    if hasattr(final_video, 'character_view') and final_video.character_view:
        tasks_db[task_id]["character_view"] = {
            "character_view_path": final_video.character_view.character_view_path,
            "character_description": final_video.character_view.character_description
        }
    else:
        tasks_db[task_id]["character_view"] = {
            "character_view_path": None,
            "character_description": "无特定主体"
        }
    
    tasks_db[task_id]["final_video"] = {
        "video_path": final_video.final_video_path,
        "segments_count": len(final_video.segments) if hasattr(final_video, 'segments') else 3
    }
    tasks_db[task_id]["stages_completed"].extend(["script_parsing", "mood_board", "character_view", "script_to_video_complete", "final_video"])
    
    # 完成
    tasks_db[task_id]["status"] = "completed"
    tasks_db[task_id]["current_step"] = "完成"
    tasks_db[task_id]["current_stage"] = "completed"
    tasks_db[task_id]["progress"] = 100
    tasks_db[task_id]["result"] = {
        "final_video_path": final_video.final_video_path,
        "message": "视频生成完成"
    }
    await send_progress_update(task_id, tasks_db[task_id])


# 注意：此函数已废弃，因为会导致重复调用
# 现在直接使用 pipeline.generate_video_from_* 方法
# async def execute_video_generation_stages(task_id: str, pipeline: UnifiedPipeline, script: Script, request: UnifiedVideoGenerationRequest):
#     """执行视频生成阶段（Stage 4-8）- 使用新的分段工作流"""
#     
#     # 准备风格偏好
#     # Stage 4-8: 使用统一流水线完成所有步骤
#     tasks_db[task_id]["current_step"] = "Stage 4-8: 统一流水线处理（情绪板→主体分析→内容分段→种子首帧→九宫格→视频生成→合成）"
#     tasks_db[task_id]["current_stage"] = "unified_pipeline_complete"
#     tasks_db[task_id]["progress"] = 40
#     await send_progress_update(task_id, tasks_db[task_id])
#     
#     # 直接调用统一流水线的完整视频生成流程
#     # 这会自动处理：情绪板生成 → 主体分析 → 内容分段 → 种子首帧审核 → 九宫格生成 → 视频生成 → 最终合成
#     print(f"    🚀 开始统一流水线处理...")
#     
#     # 构建风格偏好参数
#     style_preferences = None
#     if request.style_prefix:
#         style_preferences = {"style_prefix": request.style_prefix}
#     
#     final_video = await pipeline._stages4to8_video_generation(script, style_preferences)
#     
#     # 从统一管道结果中提取各阶段信息用于前端显示
#     if hasattr(final_video, 'mood_board') and final_video.mood_board:
#         tasks_db[task_id]["mood_board"] = {
#             "color_palette": final_video.mood_board.color_palette,
#             "style_keywords": final_video.mood_board.style_keywords,
#             "mood_images": final_video.mood_board.mood_images,
#             "visual_style_guide": final_video.mood_board.visual_style_guide
#         }
#     
#     if hasattr(final_video, 'character_view') and final_video.character_view:
#         tasks_db[task_id]["character_view"] = {
#             "character_view_path": final_video.character_view.character_view_path,
#             "character_description": final_video.character_view.character_description
#         }
#     else:
#         tasks_db[task_id]["character_view"] = {
#             "character_view_path": None,
#             "character_description": "无特定主体"
#         }
#     
#     tasks_db[task_id]["final_video"] = {
#         "video_path": final_video.final_video_path,
#         "segments_count": len(final_video.segments) if hasattr(final_video, 'segments') else 3
#     }
#     tasks_db[task_id]["stages_completed"].extend(["mood_board", "character_view", "unified_pipeline_complete", "final_video"])
#     print(f"    ✅ 统一流水线处理完成")
#     
#     # 完成
#     tasks_db[task_id]["status"] = "completed"
#     tasks_db[task_id]["current_step"] = "完成"
#     tasks_db[task_id]["current_stage"] = "completed"
#     tasks_db[task_id]["progress"] = 100
#     tasks_db[task_id]["result"] = {
#         "final_video_path": final_video.final_video_path,
#         "video_url": f"/api/files/{Path(final_video.final_video_path).name}" if final_video.final_video_path else None
#     }
#     tasks_db[task_id]["stages_completed"].append("completed")
#     tasks_db[task_id]["updated_at"] = datetime.now().isoformat()
#     await send_progress_update(task_id, tasks_db[task_id])


@app.get("/api/files/{filename}")
@app.head("/api/files/{filename}")
async def get_file(filename: str, request: Request):
    """获取生成的文件，支持范围请求"""
    # 搜索outputs目录
    outputs_dir = Path(__file__).parent.parent / "outputs"
    
    # 搜索所有子目录
    for subdir in ["final_videos", "videos", "keyframes", "mood_boards"]:
        file_path = outputs_dir / subdir / filename
        if file_path.exists():
            # 根据文件扩展名设置正确的媒体类型
            if filename.endswith('.mp4'):
                media_type = "video/mp4"
            elif filename.endswith('.png'):
                media_type = "image/png"
            elif filename.endswith('.jpg') or filename.endswith('.jpeg'):
                media_type = "image/jpeg"
            else:
                media_type = "application/octet-stream"
            
            # 获取文件大小
            file_size = os.path.getsize(file_path)
            
            # 检查是否有Range请求头
            range_header = request.headers.get('range')
            
            if range_header:
                # 解析Range头
                range_match = range_header.replace('bytes=', '').split('-')
                start = int(range_match[0]) if range_match[0] else 0
                end = int(range_match[1]) if range_match[1] else file_size - 1
                
                # 确保范围有效
                start = max(0, start)
                end = min(file_size - 1, end)
                content_length = end - start + 1
                
                def iter_file_range():
                    with open(file_path, 'rb') as f:
                        f.seek(start)
                        remaining = content_length
                        while remaining > 0:
                            chunk_size = min(8192, remaining)
                            chunk = f.read(chunk_size)
                            if not chunk:
                                break
                            remaining -= len(chunk)
                            yield chunk
                
                headers = {
                    "Content-Range": f"bytes {start}-{end}/{file_size}",
                    "Accept-Ranges": "bytes",
                    "Content-Length": str(content_length),
                    "Content-Type": media_type,
                    "Cache-Control": "public, max-age=3600"
                }
                
                return StreamingResponse(
                    iter_file_range(),
                    status_code=206,
                    headers=headers,
                    media_type=media_type
                )
            else:
                # 普通请求，返回整个文件
                return FileResponse(
                    file_path, 
                    media_type=media_type,
                    headers={
                        "Accept-Ranges": "bytes",
                        "Content-Disposition": f"inline; filename={filename}",
                        "Cache-Control": "public, max-age=3600"
                    }
                )
    
    raise HTTPException(status_code=404, detail="文件不存在")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
