# FFmpeg 安装指南

## 什么是FFmpeg？

FFmpeg是一个开源的音视频处理工具，本项目使用它来合并17个独立视频片段为最终完整视频。

## 为什么需要FFmpeg？

在新工作流程中，系统会生成17个独立的视频片段（对应17个镜头），然后使用FFmpeg将它们无缝拼接成一个完整的视频文件。

## Windows安装步骤

### 方法1：使用Chocolatey（推荐）

如果你已经安装了Chocolatey包管理器：

```powershell
choco install ffmpeg
```

### 方法2：手动安装

1. **下载FFmpeg**
   - 访问官方网站：https://ffmpeg.org/download.html
   - 选择Windows版本
   - 或直接访问：https://www.gyan.dev/ffmpeg/builds/
   - 下载"ffmpeg-release-essentials.zip"

2. **解压文件**
   - 将下载的zip文件解压到一个目录，例如：`C:\ffmpeg`
   - 解压后应该有类似这样的结构：`C:\ffmpeg\bin\ffmpeg.exe`

3. **添加到系统PATH**
   - 右键点击"此电脑" → "属性"
   - 点击"高级系统设置"
   - 点击"环境变量"
   - 在"系统变量"中找到"Path"，点击"编辑"
   - 点击"新建"，添加FFmpeg的bin目录路径，例如：`C:\ffmpeg\bin`
   - 点击"确定"保存所有更改

4. **验证安装**
   - 打开新的命令提示符或PowerShell窗口
   - 运行命令：
   ```bash
   ffmpeg -version
   ```
   - 如果显示FFmpeg版本信息，说明安装成功

## Linux安装步骤

### Ubuntu/Debian
```bash
sudo apt update
sudo apt install ffmpeg
```

### CentOS/RHEL
```bash
sudo yum install ffmpeg
```

### Arch Linux
```bash
sudo pacman -S ffmpeg
```

## macOS安装步骤

### 使用Homebrew（推荐）
```bash
brew install ffmpeg
```

## 验证安装

安装完成后，在终端运行：

```bash
ffmpeg -version
```

应该看到类似这样的输出：
```
ffmpeg version 6.0 Copyright (c) 2000-2023 the FFmpeg developers
built with gcc 12.2.0 (Rev10, Built by MSYS2 project)
...
```

## 常见问题

### Q: 安装后仍然提示找不到FFmpeg？

**A:** 请确保：
1. 已经重启了命令提示符/PowerShell窗口
2. FFmpeg的bin目录已正确添加到系统PATH
3. 在新的终端窗口中测试

### Q: 视频合并失败怎么办？

**A:** 即使FFmpeg不可用，系统仍会生成17个独立的视频片段，保存在：
```
outputs/videos/individual/
```

你可以：
1. 安装FFmpeg后手动合并这些视频
2. 使用其他视频编辑软件合并
3. 重新运行程序，系统会自动合并

### Q: 如何手动合并视频？

**A:** 如果你已经有17个视频文件，可以创建一个文本文件（例如`filelist.txt`）：

```
file 'video1.mp4'
file 'video2.mp4'
file 'video3.mp4'
...
file 'video17.mp4'
```

然后运行：
```bash
ffmpeg -f concat -safe 0 -i filelist.txt -c copy output.mp4
```

## 项目中的FFmpeg使用

本项目在以下场景使用FFmpeg：

1. **视频合并**：将17个独立视频片段合并为完整视频
2. **格式转换**：确保所有视频片段格式一致
3. **无缝拼接**：使用`-c copy`参数实现无损拼接

## 技术细节

### 合并命令
```bash
ffmpeg -f concat -safe 0 -i input_list.txt -c copy output.mp4
```

参数说明：
- `-f concat`：使用concat协议
- `-safe 0`：允许使用绝对路径
- `-i input_list.txt`：输入文件列表
- `-c copy`：直接复制流，不重新编码（更快，无损）
- `output.mp4`：输出文件

### 输入文件列表格式
```
file 'C:/path/to/video1.mp4'
file 'C:/path/to/video2.mp4'
...
```

## 相关资源

- FFmpeg官方网站：https://ffmpeg.org/
- FFmpeg文档：https://ffmpeg.org/documentation.html
- Windows构建版本：https://www.gyan.dev/ffmpeg/builds/
- FFmpeg教程：https://ffmpeg.org/ffmpeg.html

## 支持

如果在安装或使用FFmpeg时遇到问题，请：
1. 查看本文档的常见问题部分
2. 访问FFmpeg官方文档
3. 在项目中提交Issue
