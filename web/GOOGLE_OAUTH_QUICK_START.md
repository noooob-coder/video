# 🚀 Google OAuth 快速配置指南

**目标**: 5分钟内完成Google OAuth配置  
**难度**: ⭐ 非常简单

---

## 📋 配置步骤

### 第1步: 打开Google Cloud Console

1. 打开浏览器，访问: https://console.cloud.google.com/
2. 用你的Google账号登录
3. 如果没有Google账号，先创建一个

**截图位置**: 页面右上角有你的账号头像

---

### 第2步: 创建新项目

1. 在页面顶部，找到"项目选择器"（显示当前项目名称）
2. 点击它，会弹出一个窗口
3. 点击窗口右上角的"新建项目"按钮
4. 输入项目名称: `AI视频生成`
5. 点击"创建"按钮
6. 等待项目创建完成（通常需要1-2分钟）

**提示**: 创建完成后，页面会自动切换到新项目

---

### 第3步: 启用Google+ API

1. 在左侧菜单中，找到"API和服务"
2. 点击"库"
3. 在搜索框中输入: `Google+ API`
4. 点击搜索结果中的"Google+ API"
5. 点击蓝色的"启用"按钮
6. 等待启用完成

**提示**: 启用后，页面会显示"已启用"

---

### 第4步: 配置OAuth同意屏幕

1. 在左侧菜单中，点击"OAuth同意屏幕"
2. 选择"外部"用户类型
3. 点击"创建"按钮
4. 填写表单：
   - **应用名称**: `AI视频生成`
   - **用户支持电子邮件**: 输入你的邮箱
   - **开发者联系信息**: 输入你的邮箱
5. 点击"保存并继续"
6. 在"范围"页面，直接点击"保存并继续"（使用默认范围）
7. 在"测试用户"页面，直接点击"保存并继续"

**完成**: OAuth同意屏幕配置完成

---

### 第5步: 创建OAuth客户端ID

1. 在左侧菜单中，点击"凭证"
2. 点击"创建凭证"按钮
3. 选择"OAuth客户端ID"
4. 选择"Web应用"
5. 输入名称: `AI视频生成Web`
6. 在"授权的JavaScript来源"中，点击"添加URI"
7. 输入: `http://localhost:3000`
8. 再点击"添加URI"，输入: `http://localhost:8000`
9. 在"授权的重定向URI"中，点击"添加URI"
10. 输入: `http://localhost:3000`
11. 点击"创建"按钮

**完成**: OAuth客户端创建完成

---

### 第6步: 复制Client ID

1. 创建完成后，会显示一个弹窗，包含"客户端ID"和"客户端密钥"
2. **复制"客户端ID"** (这是你需要的)
3. 点击"关闭"按钮

**重要**: 保存好这个Client ID，下一步需要用到

---

### 第7步: 配置前端环境变量

1. 打开项目文件夹: `web/frontend/`
2. 创建文件: `.env.local` (如果不存在)
3. 添加以下内容:
   ```
   NEXT_PUBLIC_GOOGLE_CLIENT_ID=你的Client_ID
   ```
4. 将 `你的Client_ID` 替换为第6步复制的ID
5. 保存文件

**例子**:
```
NEXT_PUBLIC_GOOGLE_CLIENT_ID=123456789-abcdefghijklmnopqrstuvwxyz.apps.googleusercontent.com
```

---

### 第8步: 配置后端环境变量

1. 打开项目根目录
2. 创建文件: `.env` (如果不存在)
3. 添加以下内容:
   ```
   JWT_SECRET_KEY=your_secret_key_change_in_production
   ```
4. 将 `your_secret_key_change_in_production` 替换为一个强密钥
   - 可以使用任何复杂的字符串
   - 例如: `sk-1234567890abcdefghijklmnopqrstuvwxyz`
5. 保存文件

**提示**: 这个密钥用于签名JWT token，保持安全

---

### 第9步: 安装依赖

打开终端，执行以下命令:

```bash
# 安装后端依赖
pip install -r web/requirements.txt

# 安装前端依赖
cd web/frontend
npm install
```

**等待**: 这可能需要2-3分钟

---

### 第10步: 启动应用

打开两个终端窗口:

**终端1 - 启动后端**:
```bash
python web/app.py
```

你应该看到:
```
INFO:     Started server process [12345]
INFO:     Uvicorn running on http://0.0.0.0:8000
```

**终端2 - 启动前端**:
```bash
cd web/frontend
npm run dev
```

你应该看到:
```
> ready - started server on 0.0.0.0:3000
```

---

### 第11步: 测试登录

1. 打开浏览器，访问: http://localhost:3000
2. 你应该看到登录页面
3. 点击"Google登录"按钮
4. 使用你的Google账号登录
5. 授权应用访问你的基本信息
6. 登录成功后，应该看到主页面和你的用户信息

**成功**: Google OAuth配置完成！

---

## ✅ 配置检查清单

- [ ] 创建了Google Cloud项目
- [ ] 启用了Google+ API
- [ ] 配置了OAuth同意屏幕
- [ ] 创建了OAuth客户端ID
- [ ] 复制了Client ID
- [ ] 配置了前端.env.local
- [ ] 配置了后端.env
- [ ] 安装了依赖
- [ ] 启动了后端
- [ ] 启动了前端
- [ ] 测试了Google登录

---

## 🐛 常见问题

### Q: 找不到"项目选择器"

**A**: 在Google Cloud Console页面顶部，左边有一个下拉菜单，显示当前项目名称。点击它就是项目选择器。

### Q: Google+ API找不到

**A**: 
1. 确保你在正确的项目中
2. 在"库"页面搜索时，确保搜索框是空的
3. 尝试搜索"Google+ API"而不是"Google API"

### Q: 创建OAuth客户端时，选项是灰色的

**A**: 
1. 确保已经启用了Google+ API
2. 确保已经配置了OAuth同意屏幕
3. 刷新页面重试

### Q: 登录时显示"Client ID无效"

**A**:
1. 检查.env.local中的Client ID是否正确
2. 确保没有多余的空格或换行符
3. 重启前端应用

### Q: 登录后显示"Token无效"

**A**:
1. 检查后端.env中的JWT_SECRET_KEY是否设置
2. 确保后端已经重启
3. 检查浏览器控制台是否有错误信息

---

## 📱 生产环境配置

当你准备部署到生产环境时，需要:

1. **更新Google OAuth凭证**:
   - 在Google Cloud Console中编辑OAuth客户端ID
   - 添加你的生产域名到"授权的JavaScript来源"
   - 例如: `https://yourdomain.com`

2. **更新环境变量**:
   - Vercel (前端): 添加 `NEXT_PUBLIC_GOOGLE_CLIENT_ID`
   - Railway/Render (后端): 添加 `JWT_SECRET_KEY`

3. **更新.env.example**:
   - 确保包含所有必要的环境变量

---

## 🎉 完成！

现在你的系统已经支持Google登录了！

**下一步**:
1. 测试所有功能
2. 选择部署方案
3. 部署到生产环境

**需要帮助?** 查看 `web/GOOGLE_OAUTH_SETUP.md` 获取更详细的信息。

