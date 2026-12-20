import os

import openai
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

client = OpenAI(
    api_key=os.getenv("DEEPSEEK_API_KEY"),
    base_url=os.getenv("DEEPSEEK_BASE_URL"),
)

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

    messages.append({"role": "user", "content": user_input})

    try:
        stream = client.chat.completions.create(
            model="deepseek-flash",
            messages=messages,
            stream=True,
        )

        reply = ""
        print("\n助手：", end="")
        for chunk in stream:
            piece = chunk.choices[0].delta.content
            if piece:
                reply += piece
                print(piece, end="", flush=True)
        print()

        messages.append({"role": "assistant", "content": reply})
    except openai.AuthenticationError:
        print("\nAPI key is invalid.Please check your DEEPSEEK_API_KEY environment variable.")
        break
    except openai.RateLimitError:
        print("\n请求太频繁被限流了，请稍后重新输入")
        messages.pop()
    except openai.APIConnectionError:
        print("\n网络连接失败，检查网络后重新输入")
        messages.pop()
    except openai.APIError as e:
        print(f"\n请求出错: {e}")
        messages.pop()
