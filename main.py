import ast
import os
import json

import openai
from dotenv import load_dotenv
from openai import OpenAI
from pathlib import Path


load_dotenv()

client = OpenAI(
    api_key=os.getenv("DEEPSEEK_API_KEY"),
    base_url=os.getenv("DEEPSEEK_BASE_URL"),
)

tools = [
    {
        "type":"function",
        "function":{
            "name":"get_weather",
            "description":"查询指定城市的天气",
            "parameters":{
                "type":"object",
                "properties":{
                    "city":{
                        "type":"string",
                        "description":"城市名，例如：厦门"
                    }
                },
                "required":["city"]
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name":"calculator",
            "description":"计算数学表达式，使用 Python 语法：支持 + - * / **（乘方）% （取余）和括号",
            "parameters": {
                "type": "object",
                "properties": {
                    "expression":{
                        "type": "string",
                        "description":"数学表达式，例如:(12+8)*3、2**10、100%7",
                    }
                },
                "required": ["expression"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name":"todo",
            "description":"管理待办清单：添加待办、查看待办列表、把某条待办标记为已完成",
            "parameters":{
                "type":"object",
                "properties":{
                    "action":{
                        "type":"string",
                        "enum":["add","list","done"],
                        "description":"操作类型：add 添加 / list 列出全部 / done 标记完成",
                    },
                    "task":{
                        "type":"string",
                        "description":"待办内容,仅action=add的时候填写",
                    },
                    "index":{
                        "type":"integer",
                        "description": "待办序号，从 1 开始，仅 action=done 时填写，先 list 看序号",
                    }
                },
                "required":["action"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "load_skill",
            "description": "加载指定技能的完整操作说明。当用户需求匹配技能目录中的某项时，先调用本工具，再按说明执行。",
            "parameters": {
                "type": "object",
                "properties": {
                    "name": {
                        "type": "string",
                        "description": "技能名称，例如 weekly-report",
                    }
                },
                "required": ["name"],
            },
        },
    },
]

# 查询天气工具函数
def get_weather(city):
    return f"{city}:晴，15℃，微风"

# 计算器工具函数
def calculator(expression):
    tree = ast.parse(expression, mode="eval")
    return str(_calc(tree.body))

def _calc(node):
    if isinstance(node,ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node,ast.BinOp):
        left = _calc(node.left)
        right = _calc(node.right)
        if isinstance(node.op, ast.Add):
            return left + right
        if isinstance(node.op, ast.Sub):
            return left - right
        if isinstance(node.op, ast.Mult):
            return left * right
        if isinstance(node.op, ast.Div):
            return left / right
        if isinstance(node.op, ast.Pow):
            return left ** right
        if isinstance(node.op, ast.Mod):
            return left % right
    if isinstance(node,ast.UnaryOp) and isinstance(node.op,ast.USub):
        return -_calc(node.operand)
    raise ValueError("不支持的表达式")

BASE_DIR = Path(__file__).resolve().parent
TODO_FILE = BASE_DIR / "todo.json"
SKILL_DIR = BASE_DIR / "skills"

# 解析 SKILL.md，返回 (name, description, body)；格式不对返回 None
def _parse_skill_file(path):
    lines = path.read_text(encoding="utf-8").splitlines()
    if not lines or lines[0].strip() != "---":
        return None

    meta = {}
    end = None
    for i in range(1,len(lines)):
        if lines[i].strip() == "---":
            end = i
            break
        if ":" in lines[i]:
            key,value = lines[i].split(":",1)
            meta[key.strip()] = value.strip()

    if end is None or "name" not in meta or "description" not in meta:
        return None

    body = "\n".join(lines[end + 1:]).strip()
    return meta["name"],meta["description"],body

# 扫描并返回技能字典
def load_skills():
    if not SKILL_DIR.exists():
        return {}
    skills = {}
    for path in SKILL_DIR.glob("*/SKILL.md"):
        result = _parse_skill_file(path)
        if result is not None:
            skills[result[0]] = {"description":result[1],"body":result[2]}
        else:
            print(f"[警告] 技能文件格式不正确，已跳过: {path}")
            continue
    return skills

def build_skill_catalog(skills):
    if not skills:
        return ""
    lines = ["","可用技能（当任务匹配时，先调用 load_skill 获取完整操作说明）："]
    for name,info in skills.items():
        lines.append(f"- {name}: {info['description']}")
    return "\n".join(lines)

# 读取待办文件
def _load_todos():
    if not os.path.exists(TODO_FILE):
        return []
    with open(TODO_FILE,"r",encoding="utf-8") as f:
        return json.load(f)

# 保存待办文件
def _save_todos(todos):
    with open(TODO_FILE,"w",encoding="utf-8") as f:
        json.dump(todos,f,ensure_ascii=False,indent=2)

def todo(action,task = "",index = 0):
    todos =_load_todos()

    if action == "add":
        if not task:
            return "失败: task 不能为空"
        todos.append({"task":task,"done":False})
        _save_todos(todos)
        return f"已添加待办：{task}"

    if action == "list":
        if not todos:
            return "当前没有待办事项"
        lines = []
        for i,item in enumerate(todos,start = 1):
            mark = "✓" if item["done"] else " "
            lines.append(f"{i}. [{mark}] {item['task']}")
        return "\n".join(lines) # 列表内容用"\n"连起来

    if action == "done":
        if index < 1 or index > len(todos):
            return f"失败，没有第{index}条待办"
        todos[index - 1]["done"] = True
        _save_todos(todos)
        return f"已完成: {todos[index - 1]['task']}"

    return f"失败：未知的 action:{action}"

def load_skill(name):
    skill = SKILLS.get(name)
    if skill is None:
        return f"没有名为{name} 的技能，可用技能: {'、'.join(SKILLS) or '无'}"
    return skill["body"]

HANDLERS = {
    "get_weather": get_weather,
    "calculator": calculator,
    "todo": todo,
    "load_skill": load_skill,
}

# 最大内循环轮次
MAX_STEPS = 8
SKILLS = load_skills()
SYSTEM_PROMPT = "你是一个简洁、友好的中文助手。" + build_skill_catalog(SKILLS)

messages = [
    {"role": "system", "content": SYSTEM_PROMPT},
]

while True:
    user_input = input("\n你：").strip()

    if user_input in ("exit", "quit"):
        print("再见！")
        break

    if not user_input:
        continue

    turn_start = len(messages)
    messages.append({"role": "user", "content": user_input})

    try:
        steps = 0
        while True:
            if steps >= MAX_STEPS:
                print(f"\n[已达到最大步数 {MAX_STEPS}，强制结束本轮]")
                messages.append({
                    "role": "assistant",
                    "content": f"（本轮工具调用超过 {MAX_STEPS} 步，已终止）",
                })
                break

            steps += 1
            response = client.chat.completions.create(
                model="deepseek-flash",
                messages=messages,
                tools=tools,
            )

            msg = response.choices[0].message
            messages.append(msg)

            # 没有工具调用直接输出内容
            if not msg.tool_calls:
                print(f"\n助手：{msg.content}")
                break

            # 模型需要调用的工具函数
            for tool_call in msg.tool_calls:
                name = tool_call.function.name

                try:
                    args = json.loads(tool_call.function.arguments or "{}")
                except json.JSONDecodeError as e:
                    result = f"工具参数不是合法JSON:{e}"
                    print(f"[调用工具] {name} 参数解析失败: {e}")
                else:
                    print(f"[调用工具] {name} {args}")
                    func = HANDLERS.get(name)

                    if func is None:
                        result = f"没有名为{name}的工具"
                    else:
                        try:
                            result = func(**args)
                        except Exception as e:
                            result = f"工具执行失败: {e}"

                print(f"[工具结果] {result}")

                messages.append({
                    "role":"tool",
                    "tool_call_id":tool_call.id,
                    "content":result,
                })
    except openai.AuthenticationError:
        print("\nAPI key 无效，请检查 .env 里的 DEEPSEEK_API_KEY。")
        raise SystemExit
    except openai.APIError as e:
        print(f"\n请求出错：{e}")
        del messages[turn_start:]
