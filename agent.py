import json
import os

import openai
from dotenv import load_dotenv
from openai import OpenAI

from config import MAX_STEPS, MODEL
from tools import HANDLERS, TOOLS

load_dotenv()

client = OpenAI(
    api_key=os.getenv("DEEPSEEK_API_KEY"),
    base_url=os.getenv("DEEPSEEK_BASE_URL"),
)

def run_turn(messages, user_input):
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
                model=MODEL,
                messages=messages,
                tools=TOOLS,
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
