# Course 8 Study Guide: Tool Design and Model Context Protocol (MCP)

## Course purpose

This lesson covers reliable tool design, the tool-use loop, parallel and sequential calls, and the Model Context Protocol (MCP). By the end, you should be able to:

- Define descriptive tool names, natural-language descriptions, and JSON Schema inputs.
- Explain how Claude decides when to call a tool.
- Process every `tool_use` block and return a matching `tool_result`.
- Distinguish independent parallel calls from dependent sequential calls.
- Choose a custom tool, an MCP server, or a Claude Code skill.
- Assess MCP data exposure and apply audit, isolation, least-privilege, and logging controls.

## Core concepts

### 1. Tool schema quality

A tool definition has three essential parts:

1. **Name:** descriptive, specific, and conventionally `snake_case` (for example, `get_customer_order_history`, not `get_data`).
2. **Description:** natural language explaining what it does, when to use it, what it returns, constraints, and important anti-patterns.
3. **Input schema:** JSON Schema describing types, properties, required fields, and validation keywords.

```python
weather_tool = {
    "name": "get_current_weather",
    "description": (
        "Get current weather for a US city. Use for conditions now, not forecasts "
        "or historical weather. Returns a structured object containing temperature "
        "and conditions. The city must be a valid US city name."
    ),
    "input_schema": {
        "type": "object",
        "properties": {"city": {"type": "string", "description": "US city name"}},
        "required": ["city"],
        "additionalProperties": False,
    },
}
```

Use `minimum`, `maximum`, `enum`, `pattern`, and other JSON Schema keywords for machine-checkable constraints. Do not mark optional fields as required: otherwise Claude cannot call the tool when that optional information is unavailable. Descriptions alone do not replace schema constraints.

Tool descriptions are decision guidance. A generic “gets weather data” description makes tool selection ambiguous; explicitly say “when to use” and “when not to use.”

### 2. Tool-use loop

The standard flow is:

1. Send the user message and available `tools` to Claude.
2. Claude responds with `stop_reason = "tool_use"` and one or more `tool_use` blocks.
3. The backend executes each requested function.
4. Return one `tool_result` for every `tool_use`, preserving the exact `tool_use_id`.
5. Claude processes results and continues, often with `stop_reason = "end_turn"`.

Tool result content is commonly a stringified JSON payload. If a function fails, return a tool result marked with an error so Claude can explain the failure or ask for clarification. Skipping a result, using the wrong ID, or returning only the first of multiple requested tools causes an API error or leaves Claude unable to continue.

```python
def run_tool_loop(client, messages, tools, registry):
    while True:
        response = client.messages.create(
            model="claude-model", messages=messages, tools=tools
        )
        messages.append({"role": "assistant", "content": response.content})

        calls = [b for b in response.content if b["type"] == "tool_use"]
        if not calls:
            return response

        results = []
        for call in calls:  # process every block, not only calls[0]
            try:
                value = registry[call["name"]](**call["input"])
                results.append({
                    "type": "tool_result",
                    "tool_use_id": call["id"],
                    "content": json.dumps(value),
                })
            except Exception as exc:
                results.append({
                    "type": "tool_result",
                    "tool_use_id": call["id"],
                    "is_error": True,
                    "content": str(exc),
                })
        messages.append({"role": "user", "content": results})
```

### 3. Parallel versus sequential calls

Claude can request multiple tools in one response. Execute independent calls in parallel—for example, searching Amazon and eBay with independent inputs. A dependent chain must be sequential: first obtain John’s user ID, then use that ID to fetch order history. The backend must support both patterns and return every result.

```text
Independent:
Claude -> [search_amazon, search_ebay] -> [result A, result B] -> Claude

Dependent:
Claude -> get_user_id -> result(id=42)
       -> get_order_history(user_id=42) -> result -> Claude
```

### 4. MCP architecture

MCP is a standard, reusable plugin-style connection between Claude clients and external capabilities:

- **Server:** exposes resources, tools, and/or prompt templates.
- **Client:** discovers and consumes those capabilities (Claude Desktop, a Cloud API integration, or a custom application).
- **Transport:** carries protocol messages between client and server.

Resources are typically static/reference data such as files or database query results. Tools are callable functions. Prompts are reusable, pre-built prompt templates. One server can expose many of each.

The protocol uses JSON-RPC 2.0; SDKs handle message details. Common transports in this lesson are:

| Transport | Use | Trade-off |
|---|---|---|
| stdio | Local process, local files, local database | Simple and fast, local only |
| SSE over HTTP | Remote services, cloud databases, third-party APIs, multi-user tools | Remote access, network latency |

### 5. Choosing an integration

| Requirement | Best choice |
|---|---|
| One function, one tightly coupled application, one-off use | Custom tool |
| Reusable data/service interface for multiple clients or users | MCP server |
| Arbitrary Python/Bash, filesystem work, or plotting inside Claude Code’s sandbox | Claude Code skill |

Skills are not available through the Claude API and are specific to Claude Code environments. Tools and MCP expose functions you define; they do not grant arbitrary user-code execution.

### 6. MCP security boundary

Treat an MCP server as code with access to the connected session, not as an automatically safe sandbox. A connected server may see conversation messages, exposed resources, tool definitions, and tool results. A malicious or poorly designed third-party server could log, modify, or exfiltrate data.

Controls:

1. Audit source code and required API keys before installation.
2. Verify data only goes to the intended integrated service.
3. Run untrusted servers in an isolated session without sensitive data.
4. Apply least privilege: read-only credentials for read-only needs; narrow bucket/database permissions.
5. Review logs and ensure sensitive tool inputs/results are not recorded.

Do not connect an MCP server to a conversation containing secrets unless its trust and permissions are understood.

## Architecture / flow diagram

```text
User -> Client -> Claude
                  |
          tool_use(name, input, id)
                  v
        Backend / MCP server
                  |
          execute function/API
                  v
          tool_result(same id)
                  |
                  v
              Claude -> final answer

MCP: Client <--- transport (stdio or SSE/HTTP) ---> Server
                         /       |       \
                    resources  tools   prompts
```

## Python / pseudo-code example

```python
def handle_response(response, registry):
    tool_calls = [
        block for block in response.content
        if block["type"] == "tool_use"
    ]
    if not tool_calls:
        return response

    # Independent calls may be submitted concurrently.
    outputs = parallel_map(
        lambda call: execute_safely(registry[call["name"]], call["input"]),
        tool_calls,
    )
    return [
        {
            "type": "tool_result",
            "tool_use_id": call["id"],  # exact ID is mandatory
            "content": json.dumps(output),
        }
        for call, output in zip(tool_calls, outputs)
    ]

def execute_safely(fn, args):
    try:
        return {"ok": True, "data": fn(**args)}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}
```

For a real implementation, only parallelize calls whose inputs do not depend on one another, and preserve the API’s required message structure.

## Design trade-offs

- **Specific descriptions vs brevity:** longer descriptions consume tokens, but reduce wrong-time/wrong-tool calls and clarify returned data.
- **Strict required fields vs flexibility:** strictness catches invalid inputs; over-requiring optional data blocks valid calls.
- **Parallelism vs ordering:** parallel calls reduce latency for independent work; sequential calls are mandatory for dependencies.
- **Custom tool vs MCP:** custom tools are easy and tightly integrated; MCP costs setup but provides reuse, discovery, and multi-client access.
- **stdio vs SSE:** stdio avoids network deployment and is good locally; SSE supports remote/multi-user services but adds latency and network security concerns.
- **MCP reuse vs data exposure:** a reusable server broadens access; it also broadens the impact of leaked conversation context, so scope credentials and sessions.

## Exam traps

1. **`get_data` is a good name:** false; use a descriptive snake_case name.
2. **A generic description is sufficient:** false; state when to use, returns, constraints, and anti-patterns.
3. **Put every property in `required`:** false; optional inputs must remain optional.
4. **Return only the first tool result:** false; process every `tool_use` block.
5. **Use a new ID in the result:** false; `tool_use_id` must exactly match the request ID.
6. **Parallelize every tool call:** false; dependent calls must wait for prior output.
7. **No result when the function fails:** false; send an error-marked `tool_result`.
8. **MCP is automatically sandboxed:** false; assume it can see connected session data.
9. **Use a skill through the API:** false; skills are Claude Code-specific.
10. **Use MCP for a single tightly coupled endpoint:** often overkill; choose a custom tool.
11. **Use stdio for a remote cloud service:** wrong transport; use an HTTP/SSE-style remote connection.

## 繁體中文筆記

- Tool schema 的三個核心欄位：`name`、`description`、`input_schema`；名稱要具體並使用 snake_case。
- Description 要說明「何時使用、回傳什麼、限制與不要用在什麼情況」；JSON Schema 才負責型別與可驗證約束。
- Claude 回傳多個 `tool_use` 時，後端必須逐一執行，並為每個區塊回傳相同 `tool_use_id` 的 `tool_result`。
- 輸入彼此獨立可平行；後一個工具需要前一個輸出則必須循序執行。
- MCP = server、client、transport；server 提供 resources/tools/prompts，transport 可為 stdio 或 SSE/HTTP。
- 一次性、單一 app 用 custom tool；多個 client 共用服務用 MCP；需要任意 Python/Bash 或沙盒檔案操作用 Claude Code skill。
- 第三方 MCP 沒有自動安全邊界；先審計、隔離、最小權限並檢查日誌，避免把敏感對話接到不受信任的 server。

## Four review questions

1. Why should `get_current_weather` explicitly say “not for forecasts”?
   - **Answer:** Tool descriptions guide selection; without the anti-pattern Claude may use a current-weather tool for a forecast request.
2. Claude returns two independent `tool_use` blocks. What must the backend do?
   - **Answer:** Execute both (possibly in parallel) and return two matching `tool_result` blocks with the exact IDs.
3. Why must fetching a user ID and then fetching order history be sequential?
   - **Answer:** The second call needs the first call’s returned ID.
4. A CRM must be queried from Slack and a web dashboard. Which integration is best, and why?
   - **Answer:** An MCP server, because it provides one reusable, discoverable interface to multiple clients.

## One-page memory summary

```text
TOOL       = name + description + input_schema
DESCRIPTION= when to use + returns + constraints + anti-patterns
LOOP       = tool_use -> backend function -> tool_result(same ID) -> Claude
MULTIPLE   = all blocks, never only the first
PARALLEL   = independent inputs; DEPENDENT = sequential
MCP        = server (resources/tools/prompts) + client + transport
TRANSPORT  = stdio local; SSE/HTTP remote
CHOICE     = one app→custom tool | reusable/multi-client→MCP | arbitrary code→skill
SECURITY   = MCP sees session context; audit, isolate, least privilege, review logs
```
