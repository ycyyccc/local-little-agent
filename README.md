# Intelligent Local File Sorting Agent

这是一个基于本地大模型（Ollama + Qwen3:8b）和 `qwen-agent` 框架开发的智能文件整理工具。它能够通过自然语言交互，理解用户的整理分类意图，查阅目录结构，读取文件实际内容（语义感知），并将文件非常安全地移动到相应归档文件夹中。

## 🌟 核心特性 (Features)

1. **完全本地化与隐私保护**：采用本地部署的 Ollama 运行 qwen3:8b 模型，整理敏感个人文件时不经过云端，确保数据绝对隐私。
2. **语义感知分类 (Semantic Sorting)**：不单纯依赖文件后缀名，通过底层挂载的 `read_file_content` 工具，允许大模型读取文件大意，根据上下文语境分类。
3. **空间感知与防错误嵌套 (Root-Dir Boundary Lock)**：
   - 区分 `[目录]` 和 `[文件]`。
   - 引入 **Root-Dir 边界锁** 机制，强制分类文件夹仅在指定的根目录下创建，完美解决了大模型套娃式的“无限递归整理”幻觉（例如 `Logs/Logs/Logs`）。
   - 保护特殊目录结构（如 `__pycache__`, `__init__.py` 项目包）免受破坏。
4. **同名文件防覆盖递增算法 (Collision Avoidance)**：目标位置存在同名文件时，自动重命名（`_1`, `_2`），绝对防止文件覆盖丢失。
5. **开箱即用的可视化 Web 界面**：底层通过 `qwen_agent.gui.WebUI` 渲染，提供了美观大方的交互气泡和思考过程可视化（基于 Modelscope Studio）。

## 🛠️ 技术栈 (Tech Stack)

* **核心框架**: Python (os, shutil, json)
* **LLM 框架**: qwen-agent (Function Calling)
* **本地模型引擎**: Ollama (qwen3:8b)
* **UI 层**: WebUI / Gradio

## 🚀 快速启动 (Quick Start)

1. 确保已安装 Ollama，并已下载对应的 Qwen 模型：
   ```bash
   ollama run qwen3:8b
   ```
2. 安装环境依赖：
   ```bash
   pip install qwen-agent[gui] modelscope_studio
   ```
3. 运行主程序：
   ```bash
   python main.py
   ```
4. 终端会提示启动了端口 `7860` 的 Web 服务，打开游览器访问 `http://127.0.0.1:7860` 即可通过自然语言让代理帮你整理电脑文件。

## ⚠️ 注意事项

- **切勿随意将 `share=True` 用于公网暴露**：挂载了本地物理机 OS 级别 API 的 Agent 直接暴露在公网可能会导致极高的安全及 RCE 风险。请仅在本地或严格受信的网络环境下使用本工具。
