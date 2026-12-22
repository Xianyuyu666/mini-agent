import ast
import os
import json

import openai
from dotenv import load_dotenv
from openai import OpenAI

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
            },
        },
    },
]

def get_weather(city):
    return f"{city}:晴，15℃，微风"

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

HANDLERS = {
    "get_weather": get_weather,
    "calculator": calculator,
}

messages = [
    {"role": "system", "content": "你是一个简洁、友好的中文助手。"},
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
        while True:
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
                args = json.loads(tool_call.function.arguments)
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
