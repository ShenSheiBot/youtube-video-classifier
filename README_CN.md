# YouTube 视频智能分析工具 🎬

## 📖 简介

这是一个使用 Google Gemini AI 自动分析 YouTube 游戏视频的工具。它可以根据学术研究框架对视频进行分类，识别视频类型、内容焦点和价值目的。

### 主要功能
- 🤖 使用 Gemini-2.5-Flash AI 模型自动分析
- 💰 成本优化：自动使用低分辨率，视频超过1小时只分析前1小时
- 🔄 断点续传：程序中断后可继续，不会重复分析
- 📊 自动生成统计报告和 Excel 文件
- ⚡ 并行处理多个视频，速度更快

### 费用说明
- 10分钟视频：约 $0.02 美元
- 30分钟视频：约 $0.06 美元  
- 1小时视频：约 $0.11 美元
- 超过1小时的视频：最多 $0.11 美元（只分析前1小时）

## 🚀 快速开始（适合 Python 新手）

### 第一步：安装 Python

1. **检查是否已安装 Python**
   打开终端（Mac）或命令提示符（Windows），输入：
   ```bash
   python3 --version
   ```
   如果显示版本号（如 Python 3.10.0），说明已安装，可跳到第二步。

2. **如果未安装 Python，请下载安装**
   - 访问 https://www.python.org/downloads/
   - 下载 Python 3.10 或更高版本
   - 安装时勾选 "Add Python to PATH"（重要！）

### 第二步：获取 Google AI API 密钥

1. 访问 https://aistudio.google.com/apikey
2. 点击 "Create API Key"
3. 复制生成的密钥（类似：AIzaSy...）
4. 保存好这个密钥，稍后需要使用

### 第三步：下载本工具

1. 下载这两个文件到同一个文件夹：
   - `video_analyzer_complete.py`（主程序）
   - `requirements.txt`（依赖列表）

2. 在终端/命令提示符中，进入该文件夹：
   ```bash
   cd /你的/文件夹/路径
   ```
   
   Windows 示例：
   ```bash
   cd C:\Users\你的用户名\Downloads\Youtube
   ```
   
   Mac 示例：
   ```bash
   cd ~/Downloads/Youtube
   ```

### 第四步：安装依赖

在文件夹中运行：
```bash
pip3 install -r requirements.txt
```

如果提示 pip3 未找到，试试：
```bash
python3 -m pip install -r requirements.txt
```

### 第五步：设置 API 密钥

**方法 1：直接修改文件（最简单）**
1. 用文本编辑器打开 `video_analyzer_complete.py`
2. 找到第 22 行：
   ```python
   API_KEY = ""
   ```
3. 替换为你的密钥：
   ```python
   API_KEY = "你的密钥"
   ```
4. 保存文件

**方法 2：使用环境变量（更安全）**
```bash
export GOOGLE_API_KEY="你的密钥"  # Mac/Linux
set GOOGLE_API_KEY=你的密钥      # Windows
```

## 💻 使用方法

### 基础用法

分析单个视频：
```bash
python3 video_analyzer_complete.py --videos "https://www.youtube.com/watch?v=视频ID"
```

分析多个视频：
```bash
python3 video_analyzer_complete.py --videos \
  "https://www.youtube.com/watch?v=视频ID1" \
  "https://www.youtube.com/watch?v=视频ID2" \
  "https://www.youtube.com/watch?v=视频ID3"
```

### 常用命令示例

1. **分析默认的8个示例视频**
   ```bash
   python3 video_analyzer_complete.py
   ```

2. **查看缓存的视频（避免重复分析）**
   ```bash
   python3 video_analyzer_complete.py --show-cache
   ```

3. **清空缓存重新开始**
   ```bash
   python3 video_analyzer_complete.py --clear-cache
   ```

4. **使用高分辨率（费用增加3倍，质量更好）**
   ```bash
   python3 video_analyzer_complete.py --high-res --videos "URL"
   ```

5. **指定输出文件名**
   ```bash
   python3 video_analyzer_complete.py --output my_results.json --videos "URL"
   ```

### 高级选项

```bash
选项说明：
  --videos URL1 URL2    要分析的YouTube视频链接
  --max-workers N       并行线程数（默认3）
  --retry N             失败重试次数（默认2）
  --output FILE         输出文件名（默认 video_analysis_parallel_results.json）
  --high-res            使用高分辨率（费用更高）
  --no-checkpoint       不使用缓存功能
  --clear-cache         清空所有缓存
  --show-cache          显示缓存信息
```

## 📂 输出文件说明

运行后会生成以下文件：

1. **video_analysis_parallel_results.json**
   - 完整的分析结果（JSON格式）
   - 包含所有分类信息

2. **video_analysis_parallel_results_report.xlsx**
   - Excel报告，包含多个工作表：
     - Results：所有视频的分析结果
     - Main Source Stats：主要视频源统计
     - Content Type Stats：内容类型统计
     - Purpose Stats：目的统计
     - Summary：总体统计摘要

3. **video_analysis_parallel_results.csv**
   - CSV格式的结果，方便导入其他工具

4. **.video_analyzer_checkpoints/**
   - 缓存文件夹（隐藏文件夹）
   - 保存已处理的视频，避免重复分析

## 🔧 常见问题解决

### 1. "pip3: command not found"
```bash
python3 -m pip install -r requirements.txt
```

### 2. "ModuleNotFoundError: No module named 'google'"
重新安装依赖：
```bash
pip3 install --upgrade google-genai
```

### 3. API 密钥错误
- 确认密钥正确复制（没有多余空格）
- 确认在 https://aistudio.google.com 启用了 API

### 4. 网络连接错误
- 检查网络连接
- 某些地区可能需要代理

### 5. 分析失败但不想重试
程序会自动跳过失败的视频，不会添加到结果中。

## 📊 分析结果解释

### 1. FORMAL ANALYSIS（形式分析）
- **main_source**：主要视频源
  - `Game`：游戏画面
  - `Live-action`：真人拍摄
  - `Animation`：动画
  - `Mixed`：混合

### 2. CONTENT ANALYSIS（内容分析）
- **content_type**：内容类型
  - `Walkthrough`：游戏攻略
  - `Tournament`：比赛
  - `Opinion/Review`：评论评测
  - `Tutorial`：教程
  
- **content_focus**：内容焦点
  - `Character`：角色
  - `PvP`：玩家对战
  - `Gameplay`：游戏玩法

### 3. VALUES（价值评估）
- **purposes**：视频目的
  - `Entertainment`：娱乐
  - `Informative`：信息传递
  - `Promotional`：推广宣传
  - `Comedic`：搞笑

## 💡 使用技巧

1. **批量处理**：一次分析多个视频更高效
2. **使用缓存**：程序会记住已分析的视频，中断后可继续
3. **成本控制**：默认设置已优化成本（低分辨率+1小时限制）
4. **查看进度**：程序会显示进度条和预计费用

## 🆘 需要帮助？

如果遇到问题：
1. 确保 Python 版本 ≥ 3.10
2. 确保所有依赖都已安装
3. 检查 API 密钥是否正确
4. 查看错误信息，通常会提示解决方法

## 📝 注意事项

- 只能分析公开的 YouTube 视频
- 超过1小时的视频只分析前1小时（节省成本）
- 分析结果基于 AI 理解，可能有误差
- 请遵守 YouTube 服务条款

## 🎯 适用场景

- 游戏视频内容研究
- YouTube 频道分析
- 视频分类整理
- 内容策略分析
- 学术研究

---

**版本**: 1.0  
**模型**: Gemini-2.5-Flash  
**作者**: ShenSheiBot
**许可**: MIT License