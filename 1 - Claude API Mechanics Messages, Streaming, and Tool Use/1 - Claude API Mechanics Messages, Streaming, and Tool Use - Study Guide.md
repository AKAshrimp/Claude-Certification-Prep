# Claude API Mechanics: Messages, Streaming, and Tool Use

## Course purpose

This guide summarizes the first course in the CCDV-F exam preparation series. It focuses on the Anthropic Messages API, streaming responses, tool use, vision inputs, extended thinking, stop sequences, rate limits, and common exam traps.

---

## 1. Messages API fundamentals

### Required request fields

A basic Messages API request requires:

1. `model` - the Claude model to use.
2. `max_tokens` - the maximum number of output tokens.
3. `messages` - the conversation history.

Example:

```python
import anthropic

client = anthropic.Anthropic()

response = client.messages.create(
    model="claude-sonnet-4-20250514",
    max_tokens=1024,
    messages=[
        {"role": "user", "content": "Explain recursion simply."}
    ],
)
```

Important: `max_tokens` is required. Omitting it causes a `400` client error.

### Optional top-level parameters

Common optional parameters include:

- `system` - system instructions.
- `temperature` - controls sampling randomness.
- `stream` - enables streaming.
- `stop_sequences` - strings that stop generation.
- `tools` - functions Claude may call.
- `thinking` - enables extended thinking.

### Message roles

Messages use these roles:

- `user`
- `assistant`

System instructions do **not** go in the `messages` array. They belong in the separate, top-level `system` parameter.

```python
response = client.messages.create(
    model="claude-sonnet-4-20250514",
    max_tokens=1024,
    system="You are a concise technical tutor.",
    messages=[
        {"role": "user", "content": "What is an API?"}
    ],
)
```

Conversation history is represented by alternating user and assistant messages:

```python
messages = [
    {"role": "user", "content": "What is Python?"},
    {"role": "assistant", "content": "Python is a programming language."},
    {"role": "user", "content": "What is it used for?"},
]
```

### 中文笔记：`user` 和 `assistant` 角色

#### 问题一：为什么必须设置 `role: "user"`？

```python
{"role": "user", "content": "Explain recursion simply."}
```

`role` 用来告诉 Claude 这条消息是谁发送的，以及应该如何理解它。

设置为 `user` 表示：

- 这是用户提出的新问题或指令。
- Claude 应该根据这条消息生成回答。
- 这条消息属于当前对话中的用户一方。

API 要求每条 `messages` 都必须有合法的 `role`。如果省略 `role`，API 无法正确判断消息的来源和用途，通常会返回 `400` 请求错误。

#### 问题二：除了 `user`，还有什么角色？

Messages API 中最主要的两个消息角色是：

| 角色 | 含义 | 用途 |
|---|---|---|
| `user` | 用户消息 | 提问、提供资料，或发送工具执行结果 |
| `assistant` | Claude 消息 | 保存 Claude 之前的回答，作为对话历史 |

示例：

```python
messages = [
    {"role": "user", "content": "什么是 Python？"},
    {"role": "assistant", "content": "Python 是一种编程语言。"},
    {"role": "user", "content": "它可以用来做什么？"},
]
```

这里第三条消息仍然是 `user`，因为它是用户的新问题。第二条使用 `assistant`，因为它代表 Claude 之前已经生成的回答。

**考试重点：**

- `messages` 中使用 `user` 和 `assistant`。
- 系统提示词使用顶层的 `system` 参数，不要放入 `messages`。
- 不要在 `messages` 中使用独立的 `tool` 角色；工具结果通常放在 `user` 消息的 `tool_result` 内容块中。

### Exam traps

- Do not put `{"role": "system", ...}` in `messages`.
- Do not use a `tool` role for tool results.
- Do not assume `max_tokens` has a default.

---

## 2. Reading the response

The response `content` field is an array of content blocks, even when the answer is plain text.

```python
text = response.content[0].text
print(text)
```

Do not treat `response.content` as a string:

```python
# Incorrect
print(response.content.upper())
```

Each content block has a `type`, such as:

- `text`
- `tool_use`
- `thinking`

When Claude returns multiple blocks, inspect them all:

```python
for block in response.content:
    if block.type == "text":
        print(block.text)
    elif block.type == "tool_use":
        print("Tool requested:", block.name)
```

### `stop_reason`

The `stop_reason` field explains why generation ended:

| Value | Meaning |
|---|---|
| `end_turn` | Claude finished naturally |
| `max_tokens` | The output reached `max_tokens` |
| `stop_sequence` | A configured stop sequence was generated |
| `tool_use` | Claude wants the application to execute a tool |

If the response ends mid-sentence, check whether:

```python
response.stop_reason == "max_tokens"
```

The fix is usually to increase `max_tokens`.

### Usage and billing

The usage object reports token consumption:

- `input_tokens` - system prompt plus message history and other input.
- `output_tokens` - Claude's generated response.

Both input and output tokens contribute to usage and billing.

---

## 3. Streaming responses

Streaming sends response data incrementally rather than waiting for the complete response.

```python
with client.messages.stream(
    model="claude-sonnet-4-20250514",
    max_tokens=1024,
    messages=[
        {"role": "user", "content": "Write a long explanation of HTTP."}
    ],
) as stream:
    for text in stream.text_stream:
        print(text, end="", flush=True)
```

Streaming is useful because it:

- Reduces perceived latency.
- Displays partial results immediately.
- Creates a responsive typewriter-style chat experience.

Under the hood, streaming uses server-sent events (SSE).

### Important stream event types

When handling raw streaming events, know these event categories:

| Event | Purpose |
|---|---|
| `message_start` | Message ID and initial metadata |
| `content_block_start` | Starts a text, tool-use, or other content block |
| `content_block_delta` | Delivers partial text or partial tool-input JSON |
| `content_block_stop` | Ends the current content block |
| `message_delta` | Provides stop reason and final usage information |
| `message_stop` | Marks the end of the complete message |

### Streaming with tools

Tool input may arrive across multiple `content_block_delta` events. Do not assume the complete JSON arrives in one event.

During tool use, preserve:

- The message ID from `message_start`.
- The tool-use ID from the `content_block_start` or tool-use block.
- All partial input deltas until the tool input is complete.

A common bug is handling only text deltas and ignoring tool-use blocks.

---

## 4. Tool use

Tool use allows Claude to request that your application call a function. Your application, not Claude, performs the actual function call.

### Tool definition

Each tool definition contains:

1. `name`
2. `description`
3. `input_schema`

```python
tools = [
    {
        "name": "calculate",
        "description": "Perform a basic arithmetic calculation.",
        "input_schema": {
            "type": "object",
            "properties": {
                "expression": {
                    "type": "string",
                    "description": "An arithmetic expression such as 12 * 4",
                }
            },
            "required": ["expression"],
        },
    }
]
```

`input_schema` is a standard JSON Schema object. It describes the parameters Claude is allowed to provide.

### Detecting a tool request

Claude may return both text and a `tool_use` block. Always inspect every content block.

```python
tool_use = None

for block in response.content:
    if block.type == "tool_use":
        tool_use = block
        break

if response.stop_reason == "tool_use" and tool_use:
    print(tool_use.name)
    print(tool_use.input)
```

The tool-use block includes an ID. Save it because the matching ID is required when returning the result.

### Returning a tool result

Tool results go inside a `user` message. There is no separate `tool` role in the Messages API pattern covered here.

```python
tool_result_message = {
    "role": "user",
    "content": [
        {
            "type": "tool_result",
            "tool_use_id": tool_use.id,
            "content": "48",
        }
    ],
}
```

Then send the conversation history and tool result back to Claude:

```python
follow_up = client.messages.create(
    model="claude-sonnet-4-20250514",
    max_tokens=1024,
    tools=tools,
    messages=[
        {"role": "user", "content": "Calculate 12 * 4."},
        {"role": "assistant", "content": response.content},
        tool_result_message,
    ],
)
```

The complete tool-use loop is:

1. Send the user request and tool definitions.
2. Check whether `stop_reason` is `tool_use`.
3. Find the `tool_use` block.
4. Execute the corresponding local function.
5. Return a `tool_result` block in a `user` message.
6. Send the updated conversation to Claude.
7. Read Claude's final answer.

### Tool-use exam traps

- A response can contain text blocks before the `tool_use` block.
- Match `tool_result.tool_use_id` to the original tool-use block ID.
- Tool results use the `user` role.
- The application must validate tool input and execute the function.
- Streaming tool input may be split across multiple events.

---

## 5. Vision and image inputs

Claude vision requests use content blocks. The image source must be Base64 encoded in the API format covered by this course.

```python
import base64

with open("diagram.png", "rb") as image_file:
    image_data = base64.b64encode(image_file.read()).decode("utf-8")

response = client.messages.create(
    model="claude-sonnet-4-20250514",
    max_tokens=1024,
    messages=[
        {
            "role": "user",
            "content": [
                {
                    "type": "image",
                    "source": {
                        "type": "base64",
                        "media_type": "image/png",
                        "data": image_data,
                    },
                },
                {
                    "type": "text",
                    "text": "Describe this diagram.",
                },
            ],
        }
    ],
)
```

Required image source fields:

- `type: "base64"`
- `media_type`, such as `image/jpeg`, `image/png`, or `image/gif`
- `data`, containing the raw Base64 string

Do not include a `data:image/png;base64,` prefix in the `data` field.

Images count toward the token budget. Large images leave fewer tokens available for the response.

Exam reminders:

- Multiple text and image blocks can be mixed.
- Use a vision-capable Claude model.
- A raw image URL is not the Base64 image structure expected in this course.

---

## 6. Extended thinking

Extended thinking gives Claude a dedicated thinking budget before the final response.

Use it for:

- Complex reasoning.
- Mathematics.
- Code debugging.
- Multi-step analysis.

Avoid it for simple factual questions where the additional latency and token cost are unnecessary.

The response may include a `thinking` block before the final text. The thinking budget is separate from the final response's `max_tokens` budget, but the overall request still has practical token and cost implications.

---

## 7. Stop sequences

Use `stop_sequences` to stop generation when Claude produces a specific string.

```python
response = client.messages.create(
    model="claude-sonnet-4-20250514",
    max_tokens=1024,
    stop_sequences=["END"],
    messages=[
        {"role": "user", "content": "Return the answer, then write END."}
    ],
)
```

When a stop sequence is encountered:

- Generation stops immediately.
- `stop_reason` is `stop_sequence`.
- The stop sequence itself is not included in the returned response.

Stop sequences are useful for delimiter-based or structured output.

---

## 8. Rate limits and retries

Anthropic rate limits commonly involve:

- RPM: requests per minute.
- TPM: tokens per minute.

Exceeding a rate limit generally produces HTTP `429`.

### Recommended retry behavior

Use exponential backoff for temporary rate-limit, server, and network failures:

```python
import time

for attempt in range(5):
    try:
        response = client.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=1024,
            messages=[{"role": "user", "content": "Hello"}],
        )
        break
    except anthropic.RateLimitError:
        delay = 2 ** attempt
        time.sleep(delay)
```

The progression should multiply, for example:

```text
1, 2, 4, 8, 16
```

Do not confuse exponential backoff with linear backoff:

```text
1, 2, 3, 4   # linear, not exponential
```

### Status-code handling

| Status | Meaning | Retry? |
|---|---|---|
| `400` | Invalid request or parameters | No; fix the request |
| `401` | Authentication failure | No; check the API key |
| `429` | Rate limit exceeded | Yes, with backoff |
| `500`-`599` | Server-side failure | Usually retry with backoff |
| Timeout/network error | Temporary connectivity issue | Usually retry with backoff |

Never retry malformed requests indefinitely. Repeatedly retrying a `400` error wastes quota and cannot fix the underlying request.

---

## 9. High-value exam checklist

Before taking the exam, make sure you can answer these without notes:

- Which request fields are required?
- Where does the system prompt go?
- What roles are valid in `messages`?
- Why is `response.content[0]` not a string?
- What does each `stop_reason` mean?
- How do you detect and return a tool result?
- Why must the tool-use ID be preserved?
- Which stream event contains the message ID?
- Why can tool input require multiple deltas?
- What image encoding and fields are required?
- How do images affect token usage?
- When is extended thinking appropriate?
- How do `429`, `400`, and `401` differ?
- What makes a retry strategy exponential?

---

## 10. Practice questions

### Question 1

An otherwise valid Messages API request returns `400` because it does not include `max_tokens`. What is the problem?

**Answer:** `max_tokens` is required for the request.

### Question 2

An application handles text stream deltas but crashes when Claude uses a tool. What is the likely issue?

**Answer:** It is ignoring tool-use content blocks and/or failing to preserve the message ID and tool-use ID needed for the follow-up request.

### Question 3

A request sends an image URL using an image content block and receives `400`. What is the course's expected fix?

**Answer:** Send the image using the required Base64 source structure, including `type`, `media_type`, and `data`.

### Question 4

A retry delay increases as `2`, `4`, `6`, `8`. Is this exponential backoff?

**Answer:** No. It is linear. Exponential backoff multiplies the delay, such as `2`, `4`, `8`, `16`.

---

## One-page memory summary

```text
Request:  model + max_tokens + messages
System:   top-level system parameter
Roles:    user and assistant
Content:  always an array of blocks
Streaming: SSE, handle message_start and deltas
Tools:    name + description + input_schema
Tool loop: tool_use -> execute -> user/tool_result -> follow-up
Vision:   base64 + media_type + raw data
Thinking: complex reasoning, not simple facts
429:      exponential backoff
400/401:  fix the request or credentials, do not retry blindly
```
