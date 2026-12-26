import asyncio
import sys

from mcp import Client, StdioServerParameters

from agent import mcp_tools_to_openai, run_turn
from config import BASE_DIR
from prompt import SYSTEM_PROMPT


async def main():
    # 告诉 MCP 客户端，怎么拉起你的 MCP 服务端程序
    params = StdioServerParameters(
        command=sys.executable,
        args=[str(BASE_DIR / "mcp_server.py")],
        # 相当于执行 python mcp_server.py
    )
    async with Client(params) as mcp_client:
        tool_result = await mcp_client.list_tools()
        tools = mcp_tools_to_openai(tool_result.tools)

        messages = [
            {"role":"system","content":SYSTEM_PROMPT},
        ]

        while True:
            user_input = input("\n你: ").strip()

            if user_input in ("exit","quit"):
                print("再见")
                break

            if not user_input:
                continue

            await run_turn(messages,user_input,mcp_client,tools)

if __name__ == "__main__":
    asyncio.run(main())
