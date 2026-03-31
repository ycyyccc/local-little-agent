import os
import shutil
import json
from qwen_agent.tools.base import BaseTool, register_tool
from qwen_agent.agents import Assistant
from qwen_agent.gui import WebUI

# ----------------- 1. 定义感知工具：查看目录 -----------------
@register_tool('list_directory')
class ListDirectoryTool(BaseTool):
    description = '获取指定目录下的所有文件列表。在你需要整理某个文件夹之前，必须先调用此工具查看里面有什么。'
    # 【修改点1】：将原来的列表 [] 变成了严格的 JSON Schema 字典 {}
    parameters = [{
        'name': 'directory_path',
        'type': 'string',
        'description': '需要查看的目录绝对路径，例如 "d:\\zzz"',
        'required': True
    }] # qwen-agent 有时会自己做转换，但为了兼容 ollama，我们写死最标准的 schema：
    
    # 强制覆盖为正确的字典形式：
    parameters = {
        "type": "object",
        "properties": {
            "directory_path": {
                "type": "string",
                "description": "需要查看的目录绝对路径，例如 'd:\\papapap'"
            }
        },
        "required": ["directory_path"]
    }
    
    def call(self, params: str, **kwargs) -> str:
        args = json.loads(params)
        path = args.get('directory_path', '')
        
        if not os.path.exists(path):
            return f"错误：目录 {path} 不存在。"
            
        items_str = []
        for item in os.listdir(path):
            # 强化隐藏：忽略自身的工作日志，不管在第几层
            if item == "agent_log.txt":
                continue
                
            full_path = os.path.join(path, item)
            # 增加空间感知：明确标记是目录还是文件
            if os.path.isdir(full_path):
                # 【防递归破坏】：如果里面有 __init__.py 或者特殊隐藏文件夹，或者已经是像 Logs 这样的常见生成文件夹，标记为不可动
                if os.path.exists(os.path.join(full_path, '__init__.py')) or item.startswith('.') or item == '__pycache__':
                    items_str.append(f"[完整项目代码包-绝对禁止拆散/读取] {item}")
                else:
                    items_str.append(f"[目录] {item}")
            else:
                items_str.append(f"[文件] {item}")

        if not items_str:
            return f"提示：该目录 [{path}] 为空或里面都是不能动的被保护文件。"
        return f"目录 [{path}] 下有以下内容：\n" + ", ".join(items_str)

# ----------------- 2. 定义行动工具：移动文件 -----------------
@register_tool('move_file')
class MoveFileTool(BaseTool):
    description = '智能文件整理工具。用于把某个明确的文件移动到对应的分类子文件夹中。'
    # 【修改点2】：同理改成标准的字典
    parameters = {
        "type": "object",
        "properties": {
            "source_dir": {
                "type": "string",
                "description": "文件所在的原始目录，例如 'd:\\papapap\\某个子文件夹'"
            },
            "file_name": {
                "type": "string",
                "description": "需要移动的文件全名（含后缀），例如 'test.py'"
            },
            "category": {
                "type": "string",
                "description": "该文件应该归属的分类名称，这将作为子文件夹的名称。"
            },
            "root_dir": {
                "type": "string",
                "description": "当前正在整理的根目录绝对路径（用于确保所有分类文件夹都统建在最外层，防止无限嵌套），例如 'd:\\papapap'"
            }
        },
        "required": ["source_dir", "file_name", "category", "root_dir"]
    }

    def call(self, params: str, **kwargs) -> str:
        args = json.loads(params)
        base_dir = args.get('source_dir', '')
        file_name = args.get('file_name', '')
        category = args.get('category', '')
        # 这次我们将由用户自然语言指定的根目录传递给 root_dir，如果没传，退回到被移动工具所在的基础目录
        root_dir = args.get('root_dir', base_dir) 
        
        source_path = os.path.join(base_dir, file_name)
        
        # 【强硬规则】：建的分类文件夹永远只在用户指令中交代的最高级“根目录”下生成
        target_dir = os.path.join(root_dir, category)
        target_path = os.path.join(target_dir, file_name)
        
        if not os.path.exists(source_path):
            return f"失败：找不到文件 {source_path}"

        # --- 新增：防止自己移动自己（文件已在目标分类中） ---
        if os.path.abspath(source_path) == os.path.abspath(target_path):
            return f"跳过：文件 {file_name} 已经在 [{category}] 分类中，完全无需移动。"
            
        if not os.path.exists(target_dir):
            os.makedirs(target_dir)
            
        # --- 新增：同名文件防覆盖冲突处理 ---
        original_file_name = file_name
        counter = 1
        # 如果即将放入的坑位已经被占了，就在文件名后加 _1, _2 循环尝试
        while os.path.exists(target_path):
            name, ext = os.path.splitext(original_file_name)
            file_name = f"{name}_{counter}{ext}"
            target_path = os.path.join(target_dir, file_name)
            counter += 1
            
        try:
            shutil.move(source_path, target_path)
            # 告诉大模型发生的重命名情况，防止它产生记忆混乱
            if counter > 1:
                return f"成功：发现同名文件冲突，已自动防止覆盖，将原 {original_file_name} 以新名字 {file_name} 移动至 {category}/ 目录下。"
            return f"成功：已将 {file_name} 移动至 {category}/ 分类目录下。"
        except Exception as e:
            return f"失败：移动文件时发生错误：{str(e)}"

# ----------------- 3. 定义感知工具：读取文件内容 -----------------
@register_tool('read_file_content')
class ReadFileContentTool(BaseTool):
    description = '读取并获取文本文件的具体内容。当你仅根据文件名无法判断文件类别，或者需要根据文件内部的具体语境进行分类时，请调用此工具。'
    parameters = {
        "type": "object",
        "properties": {
            "source_dir": {
                "type": "string",
                "description": "文件所在的目录，例如 'd:\\papapap'"
            },
            "file_name": {
                "type": "string",
                "description": "需要读取的文件名（含后缀），例如 'test.py' 或 'README.md'"
            },
            "preview_length": {
                "type": "integer",
                "description": "预览读取的前几个字符。建议设为 500 以节省上下文 token。"
            }
        },
        "required": ["source_dir", "file_name"]
    }

    def call(self, params: str, **kwargs) -> str:
        args = json.loads(params)
        base_dir = args.get('source_dir', '')
        file_name = args.get('file_name', '')
        preview_length = args.get('preview_length', 500)
        
        file_path = os.path.join(base_dir, file_name)
        
        if not os.path.exists(file_path):
            return f"读取失败：找不到文件 {file_path}"
            
        # 防止视频、图片等二进制文件撑爆内存
        ignore_exts = ['.exe', '.png', '.jpg', '.mp4', '.zip', '.pdf', '.docx', '.xlsx']
        if any(file_name.lower().endswith(ext) for ext in ignore_exts):
            return "提示：该文件是二进制或媒体格式，无法读取文本内容，请根据文件名直接推断分类。"

        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read(preview_length)
            return f"文件 {file_name} 的内容摘录如下：\n{content}\n...(已截断)"
        except UnicodeDecodeError:
            try:
                with open(file_path, 'r', encoding='gbk') as f:
                    content = f.read(preview_length)
                return f"文件 {file_name} 的内容摘录如下：\n{content}\n...(已截断)"
            except Exception as e:
                return f"读取失败（可能非文本文件）：{str(e)}"
        except Exception as e:
            return f"读取时发生未知错误：{str(e)}"

# ----------------- 4. 初始化 Gradio 可视化界面并整合 Agent -----------------
# 预先始化大模型的配置
llm_cfg = {
    'model': 'qwen3:8b',
    'model_server': 'http://localhost:11434/v1',
    'api_key': 'EMPTY',
    'generate_cfg': {
        'use_raw_api': True, 
    }
}

bot_system_prompt = """
你是一个极其聪明的文件整理智能代理。用户会通过自然语言告诉你他们想整理哪个文件夹（绝对路径），甚至会有特定的偏好。
你需要结合工具来帮物理机完成文件管理操作。
核心工作流约束：
1. 你必须从用户的自然语言中提取出用户要整理的最上层的根目录（路径）。你在调用 `move_file` 工具时，必须将这个顶级根目录作为 `root_dir` 传入，防止产生套娃结构！
2. 必须首先使用 `list_directory` 工具查明该指定路径下有什么文件。
3. 【强制阅读内容】：为了进行真正的语义分类，在面对查看到的未分类纯文本 [文件] 时，你必须首先调用 `read_file_content` 工具去读取该文件的内容大意！绝对禁止偷懒仅凭后缀名做决定！
4. 【对症下药】：根据用户自然语言指示的要求进行判断或直接根据 `read_file_content` 内容将文件分类。
5. 逐一产生 `move_file` 并传入正确的 `source_dir` 和 `root_dir` 把散落文件移动。绝对禁止将带有 [目录] 标记的对象传入文件移动工具中。
6. 一旦完成动作，向用户回复友好的自然语言汇总结果。
"""

bot = Assistant(
    llm=llm_cfg,
    system_message=bot_system_prompt,
    function_list=['list_directory', 'read_file_content', 'move_file'] 
)

def main():
    print("=============================================")
    print("🤖 正在启动 Qwen Agent WebUI...")
    print("=============================================")
    
    # 直接将定义好的 bot 丢进自带的 WebUI 中
    # 它会自动渲染思考过程、工具调用气泡，并且支持更丝滑的对话流
    ui = WebUI(
        bot,
        chatbot_config={
            'prompt.suggestions': [
                '帮我整理一下 d:\\papapap 这个目录里的文件。',
                '去 d:\\zzz 看看有什么文件，请把文本类文件挑出来。',
                '读取 d:\\papapap 里的未分类代码文件，按具体作用建文件夹归档。'
            ]
        }
    )
    # 启动界面
    ui.run(server_name="127.0.0.1", server_port=7860, share=True)

if __name__ == "__main__":
    main()

