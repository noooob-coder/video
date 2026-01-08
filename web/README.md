# AI视频生成系统 - Web界面

## 项目结构

```
web/
├── app.py                 # FastAPI后端服务
├── requirements.txt       # Python依赖
├── frontend/             # Next.js前端应用
│   ├── src/
│   │   ├── app/         # 页面
│   │   ├── components/  # 组件
│   │   └── types/       # 类型定义
│   ├── package.json
│   └── ...
└── README.md
```

## 快速开始

### 1. 安装后端依赖

```bash
# 在项目根目录
pip install -r requirements.txt
pip install -r web/requirements.txt
```

### 2. 启动后端服务

```bash
# 在项目根目录
python web/app.py
```

后端服务将在 http://localhost:8000 启动

### 3. 安装前端依赖

```bash
cd web/frontend
npm install
```

### 4. 启动前端开发服务器

```bash
npm run dev
```

前端应用将在 http://localhost:3000 启动

## 访问应用

打开浏览器访问: http://localhost:3000

## API文档

后端API文档: http://localhost:8000/docs

## 功能特性

- ✅ 左侧历史任务列表
- ✅ 右侧工作区域
- ✅ 实时进度显示（WebSocket）
- ✅ 视频生成任务创建
- ✅ 中间结果预览（剧本、情绪板、分镜、关键帧）
- ✅ 最终视频播放和下载
- ✅ 响应式设计（支持移动端）

## 技术栈

### 后端
- FastAPI - Web框架
- WebSocket - 实时通信
- 现有AI视频生成Pipeline

### 前端
- Next.js 14 - React框架
- TypeScript - 类型安全
- Tailwind CSS - 样式
- Axios - HTTP客户端

## 开发说明

### 后端开发

后端代码在 `web/app.py`，主要功能：
- RESTful API接口
- WebSocket实时进度推送
- 集成现有VideoPipeline
- 文件服务

### 前端开发

前端代码在 `web/frontend/src/`：
- `app/` - 页面路由
- `components/` - React组件
- `types/` - TypeScript类型定义

## 部署

### 生产环境构建

```bash
# 构建前端
cd web/frontend
npm run build

# 启动生产服务器
npm start
```

### 使用Docker部署

```bash
# TODO: 添加Dockerfile
```

## 故障排除

### 后端无法启动
- 检查Python依赖是否安装完整
- 确认端口8000未被占用
- 检查.env文件中的API密钥配置

### 前端无法连接后端
- 确认后端服务已启动
- 检查next.config.js中的API代理配置
- 查看浏览器控制台错误信息

### WebSocket连接失败
- 确认后端WebSocket端点正常
- 检查防火墙设置
- 查看浏览器WebSocket连接状态

## License

MIT
