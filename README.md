# mini-agent

从零手写、不依赖 LangChain 等框架的命令行 AI Agent：基于 DeepSeek API（OpenAI 兼容接口）实现多轮对话、工具调用（tool calling）、Skill 按需加载与待办持久化；工具层已迁移到 **MCP（Model Context Protocol）**，由独立的本地 MCP Server 进程提供。

## 功能特性

- **多轮对话**：本地维护 `messages` 历史，每次请求把完整历史发给模型（模型本身无状态，“记忆”全靠客户端维护）
- **Agent 工具循环**：模型返回 `tool_calls` → 通过 MCP 客户端调用工具 → 以 `tool` 消息回填结果 → 再次请求，直到模型给出最终回答
- **MCP 架构（工具与 Agent 解耦）**：
  - `mcp_server.py` 用官方 SDK `mcp` 的 `MCPServer` 实现 4 个工具，默认走 stdio 传输，作为子进程运行
  - `main.py` 启动时用 `Client(StdioServerParameters(command=sys.executable, args=[mcp_server.py]))` 拉起服务端并保持其生命周期
  - 工具清单不写死在代码里：启动时 `await mcp_client.list_tools()` 动态获取，再由 `mcp_tools_to_openai()` 转成 OpenAI `tools` 格式
  - 执行工具不再查本地 `HANDLERS`，而是 `await mcp_client.call_tool(name, args)` 跨进程调用，结果取自 `CallToolResult.content` 的文本
- **内置工具**（均定义在 `mcp_server.py`）：

  | 工具 | 作用 | 参数 |
  |---|---|---|
  | `get_weather` | 查询指定城市天气（演示用假数据） | `city` |
  | `calculator` | 基于 `ast` 的安全数学表达式计算（+ - * / ** %、括号、负号） | `expression` |
  | `todo` | 待办清单：add / list / done，数据持久化到 `todo.json` | `action`、`task`、`index` |
  | `load_skill` | 按需加载 `skills/<name>/SKILL.md` 的完整操作说明 | `name` |

- **Skill 机制（渐进式披露）**：
  - 技能放在 `skills/<技能名>/SKILL.md`，开头 frontmatter 写 `name` 和 `description`，下面是给模型看的操作手册正文
  - 启动时只扫描 frontmatter，把技能目录（名字 + 描述）拼进 system prompt（`prompt.py`），平时不占正文的 token
  - 模型判断任务匹配时调用 `load_skill(name)` 读取正文，再按正文步骤调用其他工具（如 `weekly-report`：`load_skill` → `todo(list)` → `calculator` → 按模板输出周报）

- **健壮性**：
  - 工具预期内的错误（除以 0、不支持的表达式）在服务端用 `ToolError` 抛出 → 客户端收到 `is_error=True` 和错误文本（如 `Error executing tool calculator: 工具执行失败: division by zero`），回填给模型，程序不崩溃
  - 模型返回的 `arguments` 不是合法 JSON → `工具参数不是合法 JSON：…` 回填，程序不崩溃
  - API 异常（key 无效 / 网络 / 限流）→ 统一捕获并回滚本轮 `messages`
  - `MAX_STEPS = 8` 最大步数保护，防止模型反复调工具停不下来；超限时追加一条终止说明，保留本轮对话记录
- **评测**：17 条固定用例，MCP 版本回归通过 **17 / 17**（见 [eval_cases.md](eval_cases.md)）

## 工作流程

```mermaid
sequenceDiagram
    participant U as 用户
    participant M as main.py
    participant A as agent.py（run_turn 循环）
    participant L as DeepSeek API
    participant C as MCP Client
    participant S as mcp_server.py（子进程）

    M->>C: async with Client(StdioServerParameters) 启动服务端
    C->>S: initialize（stdio 上的 JSON-RPC）
    M->>C: await list_tools()
    C-->>M: ListToolsResult（4 个工具）
    M->>M: mcp_tools_to_openai → tools（OpenAI 格式）
    loop 每轮对话，最多 MAX_STEPS = 8 次
        U->>A: 输入问题
        A->>L: chat.completions.create(messages, tools)
        alt 返回 tool_calls
            L-->>A: tool_calls(name, arguments, id)
            A->>C: await call_tool(name, args)
            C->>S: tools/call（JSON-RPC）
            S-->>C: CallToolResult(content, is_error)
            C-->>A: CallToolResult
            A->>A: extract_text → 追加 assistant(tool_calls) + tool(结果)
        else 返回最终回答
            L-->>A: message.content
            A-->>U: 打印回答，本轮结束
        end
    end
    M->>C: 退出 async with，关闭服务端子进程
```

几个关键点：

- **为什么每轮都带完整 `messages`**：模型 API 无状态，历史得客户端自己带上
- **`tool` 消息必须带 `tool_call_id`**，和上一条 `assistant.tool_calls` 里的 `id` 一一配对，否则接口直接报错
- **`tool_calls` 的参数是 JSON 字符串**（`arguments`），本地要先 `json.loads` 成字典再传给 MCP
- **为什么 `run_turn` / `main` 是 `async`**：MCP 客户端的 `list_tools` / `call_tool` 都是异步方法，必须 `await`；`await` 等待子进程结果期间不阻塞事件循环，整套流程由 `asyncio.run(main())` 驱动
- **stdio 模式下服务端的 stdout 就是协议通道**：工具函数里不能 `print` 任何东西，否则会破坏 JSON-RPC 消息
- **服务端用 `sys.executable` + 绝对路径启动**：保证子进程用的是当前虚拟环境的 Python，且在任何工作目录下都能找到 `mcp_server.py`

## 快速开始

环境：Python 3.10+（开发使用 3.13）；需要一个 DeepSeek API key（[platform.deepseek.com](https://platform.deepseek.com)）

```bash
git clone https://github.com/Xianyuyu666/mini-agent.git
cd mini-agent

python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS / Linux
# source .venv/bin/activate

pip install -r requirements.txt
```

在项目根目录新建 `.env`：

```ini
DEEPSEEK_API_KEY=你的key
DEEPSEEK_BASE_URL=https://api.deepseek.com
```

运行：

```bash
python main.py
```

输入问题回车即可对话，输入 `exit` 或 `quit` 退出。

## 示例对话

```
你：厦门今天天气怎么样？顺便帮我算下 6*7
[调用工具] get_weather {'city': '厦门'}
[工具结果] 厦门:晴，15℃，微风
[调用工具] calculator {'expression': '6*7'}
[工具结果] 42

助手：厦门今天：晴，15℃，微风，体感舒适，早晚可带件薄外套。6 × 7 = 42。

你：帮我记一条待办：周五交实验报告
[调用工具] todo {'action': 'add', 'task': '周五交实验报告'}
[工具结果] 已添加待办：周五交实验报告

助手：已经记下了：「周五交实验报告」✅

你：exit
再见
```

## 项目结构

```
mini-agent/
├── main.py          # 入口：async main()，MCP Client 生命周期、list_tools、CLI 循环
├── agent.py         # 核心循环：async run_turn、mcp_tools_to_openai、extract_text、异常回滚
├── mcp_server.py    # MCP Server：get_weather / calculator / todo / load_skill（stdio）
├── prompt.py        # SYSTEM_PROMPT：基础人设 + Skill 目录
├── skills.py        # Skill 解析、加载、目录拼接（SKILLS / build_skill_catalog）
├── config.py        # 路径与常量：BASE_DIR / TODO_FILE / SKILL_DIR / MODEL / MAX_STEPS
├── skills/
│   └── weekly-report/
│       └── SKILL.md # 示例技能：把待办完成情况整理成周报
├── eval_cases.md    # 17 条评测用例与评测记录
├── requirements.txt # 依赖：openai、python-dotenv、mcp
├── .gitignore       # 忽略 .env / .venv / .idea / todo.json
├── .env             # 本地密钥（不入库，需自己创建）
└── todo.json        # 运行后生成的待办数据（不入库）
```

## 评测

`eval_cases.md` 里有 17 条固定用例，覆盖天气、计算、计算异常、待办、多工具、Skill、闲聊七类；每条写明输入和可判定的通过标准。MCP 版本回归结果 17 / 17。

## 已知限制

- `get_weather` 返回固定假数据，未接入真实天气 API
- 暂无流式输出
- 对话历史只保存在内存中，重启后不保留（`todo.json` 中的待办除外）
- MCP 目前只支持本地 stdio 子进程，暂未接入远程 / Streamable HTTP 服务端

## 开发记录

| 版本 | 内容 |
|---|---|
| v0.1 | 多轮对话 CLI（流式输出 + 异常处理） |
| v0.2 | 工具调用循环（get_weather） |
| v0.3 | 工具注册表 + calculator |
| v0.4 | todo 工具（JSON 文件持久化） |
| v0.4.1 | 最大步数保护 |
| v1.0 | 评测用例（15/15）+ README |
| v1.1 | Skill 机制：SKILL.md 目录注入 + `load_skill` 工具（渐进式披露），新增 2 条评测用例（17/17） |
| v1.1.1 | 工程化拆分：`main.py` 拆为 `config` / `skills` / `tools` / `agent` 模块（行为不变，冒烟测试通过） |
| v1.2 | MCP 化：工具迁移到 `mcp_server.py`（MCPServer，stdio）；`main.py` 改用异步 MCP `Client` 动态获取工具；`agent.py` 改 `async run_turn` + `call_tool`；移除本地 `tools.py` 与 `skills.py` 中的 `load_skill` 实现，新增 `prompt.py` |