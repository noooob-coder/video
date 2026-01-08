"""
Google OAuth 2.0 认证模块
"""
from typing import Optional
from datetime import datetime, timedelta
import jwt
import os
from fastapi import HTTPException, status
from pydantic import BaseModel


class User(BaseModel):
    """用户模型"""
    id: str
    email: str
    name: str
    picture: Optional[str] = None
    created_at: datetime = None
    
    def __init__(self, **data):
        super().__init__(**data)
        if self.created_at is None:
            self.created_at = datetime.utcnow()


class TokenData(BaseModel):
    """Token数据"""
    user_id: str
    email: str
    exp: datetime


class AuthManager:
    """认证管理器"""
    
    def __init__(self):
        self.secret_key = os.getenv("JWT_SECRET_KEY", "your-secret-key-change-in-production")
        self.algorithm = "HS256"
        self.token_expire_hours = 24
        
        # 内存存储用户（生产环境应使用数据库）
        self.users: dict[str, User] = {}
        self.sessions: dict[str, TokenData] = {}
    
    def create_token(self, user: User) -> str:
        """创建JWT token"""
        expire = datetime.utcnow() + timedelta(hours=self.token_expire_hours)
        token_data = TokenData(
            user_id=user.id,
            email=user.email,
            exp=expire
        )
        
        payload = {
            "user_id": token_data.user_id,
            "email": token_data.email,
            "exp": expire
        }
        
        token = jwt.encode(payload, self.secret_key, algorithm=self.algorithm)
        self.sessions[user.id] = token_data
        
        return token
    
    def verify_token(self, token: str) -> Optional[TokenData]:
        """验证JWT token"""
        try:
            payload = jwt.decode(token, self.secret_key, algorithms=[self.algorithm])
            user_id = payload.get("user_id")
            email = payload.get("email")
            
            if user_id is None or email is None:
                return None
            
            return TokenData(
                user_id=user_id,
                email=email,
                exp=datetime.fromtimestamp(payload.get("exp"))
            )
        except jwt.InvalidTokenError:
            return None
    
    def create_or_update_user(self, google_user_data: dict) -> User:
        """从Google数据创建或更新用户"""
        user_id = google_user_data.get("sub")
        email = google_user_data.get("email")
        name = google_user_data.get("name")
        picture = google_user_data.get("picture")
        
        if user_id in self.users:
            # 更新现有用户
            user = self.users[user_id]
            user.name = name
            user.picture = picture
        else:
            # 创建新用户
            user = User(
                id=user_id,
                email=email,
                name=name,
                picture=picture
            )
            self.users[user_id] = user
        
        return user
    
    def get_user(self, user_id: str) -> Optional[User]:
        """获取用户"""
        return self.users.get(user_id)
    
    def logout(self, user_id: str) -> bool:
        """登出用户"""
        if user_id in self.sessions:
            del self.sessions[user_id]
            return True
        return False


# 全局认证管理器实例
auth_manager = AuthManager()
