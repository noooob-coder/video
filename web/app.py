"""
FastAPI Web应用主入口
基于现有AI视频生成系统的Web接口
"""
import sys
import os
from pathlib import Path
from fastapi import FastAPI, WebSocket, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import Optional, List
import asyncio
import json
from datetime import datetime
import uuid

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))
os.chdir(project_root)

from src.pipeline import VideoPipeline
from src.models import ReviewStatus
from auth import auth_manager, User
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import httpx

app = FastAPI(title="AI视频生成系统", version="1.0.0")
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


class VideoGenerationRequest(BaseModel):
    """视频生成请求"""
    theme: str
    style_prefix: Optional[str] = "cinematic, high quality, 4k"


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
async def create_task(request: VideoGenerationRequest, background_tasks: BackgroundTasks):
    """创建视频生成任务"""
    if not request.theme or not request.theme.strip():
        raise HTTPException(status_code=400, detail="主题不能为空")
    
    # 生成任务ID
    task_id = str(uuid.uuid4())
    
    # 初始化任务状态
    tasks_db[task_id] = {
        "task_id": task_id,
        "theme": request.theme,
        "style_prefix": request.style_prefix,
        "status": "pending",
        "progress": 0,
        "current_step": "初始化",
        "created_at": datetime.now().isoformat(),
        "updated_at": datetime.now().isoformat(),
        "result": None,
        "error": None
    }
    
    # 在后台执行任务
    background_tasks.add_task(execute_video_generation, task_id, request.theme, request.style_prefix)
    
    return TaskResponse(
        task_id=task_id,
        status="pending",
        message="任务已创建，开始处理"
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


async def execute_video_generation(task_id: str, theme: str, style_prefix: str):
    """执行视频生成任务（后台任务）"""
    try:
        # 更新状态为处理中
        tasks_db[task_id]["status"] = "processing"
        tasks_db[task_id]["current_step"] = "初始化Pipeline"
        tasks_db[task_id]["progress"] = 5
        await send_progress_update(task_id, tasks_db[task_id])
        
        # 创建Pipeline
        pipeline = VideoPipeline()
        
        # Step 1: 生成剧本
        tasks_db[task_id]["current_step"] = "生成剧本"
        tasks_db[task_id]["progress"] = 10
        await send_progress_update(task_id, tasks_db[task_id])
        
        script = pipeline._generate_script_with_review(theme)
        tasks_db[task_id]["script"] = {
            "content": script.content,
            "scenes": script.scenes,
            "has_character": script.has_main_character
        }
        
        # Step 1.5: 生成情绪板
        tasks_db[task_id]["current_step"] = "生成情绪板"
        tasks_db[task_id]["progress"] = 30
        await send_progress_update(task_id, tasks_db[task_id])
        
        mood_board = pipeline._generate_mood_board(script)
        tasks_db[task_id]["mood_board"] = {
            "color_palette": mood_board.color_palette,
            "style_keywords": mood_board.style_keywords,
            "mood_images": mood_board.mood_images
        }
        
        # Step 2: 生成关键帧（直接从剧本和情绪板）
        tasks_db[task_id]["current_step"] = "生成关键帧"
        tasks_db[task_id]["progress"] = 55
        await send_progress_update(task_id, tasks_db[task_id])
        
        keyframe_sequence = pipeline._generate_keyframes_with_review(script, mood_board, style_prefix)
        tasks_db[task_id]["keyframes"] = [
            {
                "scene_index": kf.scene_index,
                "description": kf.scene_description,
                "image_path": kf.image_path
            }
            for kf in keyframe_sequence.keyframes
        ]
        
        # Step 3: 选择运镜
        tasks_db[task_id]["current_step"] = "选择运镜方式"
        tasks_db[task_id]["progress"] = 70
        await send_progress_update(task_id, tasks_db[task_id])
        
        transitions = pipeline._select_camera_with_review(script, keyframe_sequence)
        
        # Step 4: 生成视频
        tasks_db[task_id]["current_step"] = "生成视频片段"
        tasks_db[task_id]["progress"] = 80
        await send_progress_update(task_id, tasks_db[task_id])
        
        segments = pipeline._generate_segments_with_review(keyframe_sequence.keyframes, transitions)
        
        # 合并最终视频
        tasks_db[task_id]["current_step"] = "合并最终视频"
        tasks_db[task_id]["progress"] = 95
        await send_progress_update(task_id, tasks_db[task_id])
        
        final_video_path = pipeline.video_generator.merge_segments(segments)
        
        # 完成
        tasks_db[task_id]["status"] = "completed"
        tasks_db[task_id]["current_step"] = "完成"
        tasks_db[task_id]["progress"] = 100
        tasks_db[task_id]["result"] = {
            "final_video_path": final_video_path,
            "video_url": f"/api/files/{Path(final_video_path).name}"
        }
        tasks_db[task_id]["updated_at"] = datetime.now().isoformat()
        await send_progress_update(task_id, tasks_db[task_id])
        
    except Exception as e:
        # 错误处理
        tasks_db[task_id]["status"] = "failed"
        tasks_db[task_id]["error"] = str(e)
        tasks_db[task_id]["updated_at"] = datetime.now().isoformat()
        await send_progress_update(task_id, tasks_db[task_id])
        print(f"任务执行失败: {e}")
        import traceback
        traceback.print_exc()


@app.get("/api/files/{filename}")
async def get_file(filename: str):
    """获取生成的文件"""
    # 搜索outputs目录
    outputs_dir = Path(__file__).parent.parent / "outputs"
    
    # 搜索所有子目录
    for subdir in ["final_videos", "videos", "keyframes", "mood_boards"]:
        file_path = outputs_dir / subdir / filename
        if file_path.exists():
            return FileResponse(file_path)
    
    raise HTTPException(status_code=404, detail="文件不存在")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
