import ast
import json
import os
from typing import Literal
from mcp.server.mcpserver.exceptions import ToolError
from mcp.server.mcpserver import MCPServer
from config import TODO_FILE
from skills import SKILLS

mcp = MCPServer("mini-agent-tools")

@mcp.tool()
def get_weather(city: str) -> str:
    """查询指定城市的天气"""
    return f"{city}:晴，15℃，微风"

@mcp.tool()
def calculator(expression: str) -> str:
    """计算数学表达式，使用 Python 语法：支持 + - * / **（乘方）% （取余）和括号"""
    try:
        tree = ast.parse(expression, mode="eval")
        return str(_calc(tree.body))
    except (SyntaxError, ValueError, ZeroDivisionError) as e:
        raise ToolError(f"工具执行失败: {e}")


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

@mcp.tool()
def todo(action: Literal["add", "list", "done"], task: str = "", index: int = 0) -> str:
    """管理待办清单。
    action=add 添加待办（需要 task）；
    action=list 列出全部待办；
    action=done 把第 index 条待办标记为已完成（index 从 1 开始，先 list 看序号）。
    """
    todos = _load_todos()

    if action == "add":
        if not task:
            return "失败: task 不能为空"
        todos.append({"task": task, "done": False})
        _save_todos(todos)
        return f"已添加待办：{task}"

    if action == "list":
        if not todos:
            return "当前没有待办事项"
        lines = []
        for i, item in enumerate(todos, start=1):
            mark = "✓" if item["done"] else " "
            lines.append(f"{i}. [{mark}] {item['task']}")
        return "\n".join(lines)

    if action == "done":
        if index < 1 or index > len(todos):
            return f"失败，没有第{index}条待办"
        todos[index - 1]["done"] = True
        _save_todos(todos)
        return f"已完成: {todos[index - 1]['task']}"

    return f"失败：未知的 action:{action}"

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


@mcp.tool()
def load_skill(name):
    """加载指定技能的完整操作说明。当用户需求匹配技能目录中的某项时，先调用本工具，再按说明执行。"""
    skill = SKILLS.get(name)
    if skill is None:
        return f"没有名为{name} 的技能，可用技能: {'、'.join(SKILLS) or '无'}"
    return skill["body"]

if __name__ == "__main__":
    mcp.run()
