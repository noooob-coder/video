# Google OAuth 2.0 配置指南

## 概述

本应用使用Google OAuth 2.0进行用户认证。用户可以通过Google账号快速登录，无需创建新账号。

## 配置步骤

### 第1步: 创建Google Cloud项目

1. 访问 [Google Cloud Console](https://console.cloud.google.com/)
2. 点击项目选择器（页面顶部）
3. 点击"新建项目"
4. 输入项目名称（例如：AI视频生成）
5. 点击"创建"

### 第2步: 启用Google+ API

1. 在Google Cloud Console中，搜索"Google+ API"
2. 点击"Google+ API"
3. 点击"启用"按钮

### 第3步: 创建OAuth 2.0凭证

1. 在Google Cloud Console中，点击左侧菜单的"凭证"
2. 点击"创建凭证" → "OAuth客户端ID"
3. 如果提示"配置OAuth同意屏幕"，先点击"配置同意屏幕"

### 第4步: 配置OAuth同意屏幕

1. 选择"外部"用户类型
2. 点击"创建"
3. 填写应用信息：
   - **应用名称**: AI视频生成
   - **用户支持电子邮件**: 你的邮箱
   - **开发者联系信息**: 你的邮箱
4. 点击"保存并继续"
5. 在"范围"页面，点击"保存并继续"（使用默认范围）
6. 在"测试用户"页面，点击"保存并继续"

### 第5步: 创建OAuth客户端ID

1. 返回"凭证"页面
2. 点击"创建凭证" → "OAuth客户端ID"
3. 选择"Web应用"
4. 输入名称（例如：AI视频生成Web）
5. 在"授权的JavaScript来源"中添加：
   ```
   http://localhost:3000
   http://localhost:8000
   https://yourdomain.com (生产环境)
   ```
6. 在"授权的重定向URI"中添加：
   ```
   http://localhost:3000
   http://localhost:8000/api/auth/callback
   https://yourdomain.com (生产环境)
   ```
7. 点击"创建"

### 第6步: 获取Client ID

1. 在凭证页面，找到刚创建的OAuth 2.0客户端ID
2. 点击下载按钮或查看详情
3. 复制"客户端ID"

### 第7步: 配置环境变量

#### 前端配置 (web/frontend/.env.local)

```bash
NEXT_PUBLIC_GOOGLE_CLIENT_ID=your_client_id_here
```

#### 后端配置 (web/.env)

```bash
JWT_SECRET_KEY=your_secret_key_here_change_in_production
```

### 第8步: 安装依赖

```bash
# 前端
cd web/frontend
npm install

# 后端
cd ../..
pip install -r web/requirements.txt
```

### 第9步: 启动应用

```bash
# 后端
python web/app.py

# 前端（新终端）
cd web/frontend
npm run dev
```

### 第10步: 测试登录

1. 访问 http://localhost:3000
2. 点击"Google登录"按钮
3. 使用Google账号登录
4. 应该能看到主页面

## 生产环境部署

### 更新Google OAuth凭证

1. 在Google Cloud Console中，编辑OAuth 2.0客户端ID
2. 添加生产环境的域名：
   ```
   https://yourdomain.com
   https://yourdomain.com/api/auth/callback
   ```
3. 保存更改

### 更新环境变量

#### Vercel (前端)

1. 在Vercel项目设置中，添加环境变量：
   ```
   NEXT_PUBLIC_GOOGLE_CLIENT_ID=your_production_client_id
   ```

#### Railway/Render (后端)

1. 在部署平台中，添加环境变量：
   ```
   JWT_SECRET_KEY=your_production_secret_key
   ```

## 常见问题

### Q: 登录后显示"Token无效"

**A**: 检查以下几点：
1. Google Client ID是否正确
2. 后端是否正确验证了Google token
3. JWT_SECRET_KEY是否已设置

### Q: 登录页面显示"Google登录失败"

**A**: 检查以下几点：
1. Google Client ID是否已添加到环境变量
2. 域名是否已添加到Google OAuth凭证的授权来源
3. 浏览器控制台是否有错误信息

### Q: 如何更改JWT过期时间

**A**: 编辑 `web/auth.py` 中的 `token_expire_hours` 参数：
```python
self.token_expire_hours = 24  # 改为需要的小时数
```

### Q: 如何添加更多用户信息

**A**: 编辑 `web/auth.py` 中的 `User` 模型，添加需要的字段：
```python
class User(BaseModel):
    id: str
    email: str
    name: str
    picture: Optional[str] = None
    # 添加新字段
    phone: Optional[str] = None
    company: Optional[str] = None
```

## 安全建议

1. **生产环境**:
   - 使用强的JWT_SECRET_KEY
   - 启用HTTPS
   - 定期轮换密钥
   - 监控异常登录活动

2. **数据保护**:
   - 不要在代码中硬编码密钥
   - 使用环境变量管理敏感信息
   - 定期备份用户数据

3. **API安全**:
   - 实现速率限制
   - 添加请求验证
   - 使用CORS白名单

## 参考资源

- [Google OAuth 2.0文档](https://developers.google.com/identity/protocols/oauth2)
- [Google Cloud Console](https://console.cloud.google.com/)
- [React OAuth Google库](https://www.npmjs.com/package/@react-oauth/google)
- [FastAPI安全文档](https://fastapi.tiangolo.com/tutorial/security/)

## 支持

如有问题，请参考：
- Google OAuth官方文档
- 应用的README.md
- 项目的GitHub Issues
