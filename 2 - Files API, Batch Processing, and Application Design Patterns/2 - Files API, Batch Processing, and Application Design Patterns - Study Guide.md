# Files API, Batch Processing, and Application Design Patterns

## Course purpose

This study guide covers Course 2 of the CCDV-F preparation series:

- Files API for document context
- Message Batches API for high-volume asynchronous work
- Choosing between batch and real-time requests
- Claude product surfaces and their roles
- Project instructions, model pinning, prompts, and tool lifecycle management
- Translating business requirements into API designs

> **Course-specific note:** This guide records the exam rules taught in the video. Always confirm current API behavior, supported formats, pricing, and retention limits in the official documentation before building a production application.

---

## 1. Files API

The Files API uploads documents and returns a **file ID**. You then refer to that file ID in a later message request.

Typical document examples:

- PDFs
- Plain-text files
- CSVs
- Common office documents

### Basic idea

```text
Local document
    ↓ upload
Files API
    ↓
file_id
    ↓ reference in a message
Claude reads extracted content
    ↓
Answer or summary
```

### Upload a file

The course emphasizes using the `user_messages` purpose:

```python
uploaded_file = client.beta.files.upload(
    file=open("report.pdf", "rb"),
    purpose="user_messages",
)

print(uploaded_file.id)
```

Save the returned file ID:

```python
file_id = uploaded_file.id
```

The ID is the reference used in your Messages API request. It is not the document text itself.

### Referencing the file in a message

Place a document content block before the instruction text block:

```python
response = client.messages.create(
    model="claude-sonnet-4-20250514",
    max_tokens=1024,
    messages=[
        {
            "role": "user",
            "content": [
                {
                    "type": "document",
                    "source": {
                        "type": "file",
                        "file_id": file_id,
                    },
                },
                {
                    "type": "text",
                    "text": "Summarize this document in five bullet points.",
                },
            ],
        }
    ],
)
```

### Why does block order matter?

The course expects:

```text
1. Document block
2. Text instruction block
```

This represents the intended flow:

```text
Claude reads the document → Claude follows your instruction about it
```

### Files are context, not cloud storage

Files are read-only context:

- Claude can extract and analyze content.
- Claude does not modify the uploaded file.
- A file ID can be reused in multiple conversations while it is valid.
- The course teaches that file IDs generally expire after approximately 24 hours.

Do **not** treat Files API as permanent document storage. Store important source files in your own database or object storage, then upload again when needed.

### Files API versus inline text

| Situation | Recommended approach |
|---|---|
| Small plain-text document, roughly under 100 KB | Send it directly as an inline text block |
| Large document | Files API |
| Multi-page PDF | Files API |
| Spreadsheet / CSV needing extraction | Files API |
| Technical manual or long report | Files API |
| Image analysis | Vision/image content blocks, not Files API |
| Video upload | Not the Files API use case taught in this course |

### PDF extraction limitation

Claude extracts PDFs primarily as text. This can reduce accuracy when meaning depends on visual layout:

- Complex tables
- Column alignment
- Charts
- Embedded images containing important information

For a financial table where columns matter, validate the extracted results. If required, preprocess the PDF into structured data, such as CSV or JSON, before asking the model to analyze it.

### 中文笔记：Files API

Files API 可以理解为：

> 先上传文件，取得 `file_id`，再把这个 ID 当作对话上下文引用给 Claude。

它不是永久的云端硬盘。

```text
PDF 文件 → 上传 → file_id → 在 messages 里引用 → Claude 阅读/总结
```

重点：

- 小型纯文字可以直接放入 `content`。
- 大型 PDF、CSV、长文件使用 Files API。
- 文件要先放，问题文字放后面。
- PDF 的复杂表格、排版和图片可能在文本提取后失真。
- 按本课程考试规则，文件 ID 约 24 小时后失效，需要重新上传。

---

## 2. Message Batches API

The Message Batches API submits many independent Messages API requests for asynchronous processing.

### Core facts from the course

| Item | Course rule |
|---|---|
| Maximum requests per batch | 10,000 |
| Processing time | Up to 24 hours |
| Cost | 50% lower than real-time Messages API |
| Best for | Predictable, high-volume, delay-tolerant work |

The request parameters inside a batch are similar to a normal Messages API request:

- Model
- `max_tokens`
- Messages
- System prompt, if needed
- Tools, if needed

### Submit a batch

Each request needs a `custom_id`. You choose this ID so that you can map each result back to its input record.

```python
batch = client.messages.batches.create(
    requests=[
        {
            "custom_id": "ticket-001",
            "params": {
                "model": "claude-sonnet-4-20250514",
                "max_tokens": 500,
                "messages": [
                    {
                        "role": "user",
                        "content": "Summarize this customer-feedback record.",
                    }
                ],
            },
        },
        {
            "custom_id": "ticket-002",
            "params": {
                "model": "claude-sonnet-4-20250514",
                "max_tokens": 500,
                "messages": [
                    {
                        "role": "user",
                        "content": "Summarize this customer-feedback record.",
                    }
                ],
            },
        },
    ]
)
```

### Why `custom_id` matters

Batch results may not be returned in the same order as your source data. Use your own stable identifiers:

```text
Input record: ticket-001
    ↓
custom_id: ticket-001
    ↓
Batch result: ticket-001
    ↓
Store result with the correct customer ticket
```

### Batch status

The course highlights these processing states:

| Status | Meaning |
|---|---|
| `ended` | Processing completed successfully |
| `canceled` | The batch was canceled |
| `expired` | Results were not retrieved during the retention period |

When processing is complete, retrieve the results promptly. In the course, result retention is described as approximately 24 hours after completion.

### Cost calculation

Batch processing is taught as a 50% cost reduction for both input and output tokens.

```text
Batch cost = real-time cost × 0.5
Savings = real-time cost − batch cost
Savings percentage = 50%
```

Example:

```text
Real-time processing cost: $200
Batch processing cost:     $100
Savings:                   $100 (50%)
```

### Batch requests are parallel, not sequential

Requests inside one batch are processed independently and in parallel.

Do not use one batch when request B must wait for the output of request A.

For dependencies such as:

```text
Process Chapter 1 → then process Chapter 2
```

use:

- Multiple batches, submitted in sequence, or
- Real-time API requests with explicit sequencing logic.

### Split large workloads

The batch limit is 10,000 requests.

For 25,000 requests:

```text
Batch 1: 10,000
Batch 2: 10,000
Batch 3:  5,000
```

Each batch is independent.

### Batch versus real-time decision table

| Need | Use batch | Use real-time |
|---|---:|---:|
| User needs an answer in seconds | No | Yes |
| Overnight processing is acceptable | Yes | No |
| High and predictable volume | Yes | Usually no |
| Cost reduction is important | Yes | No |
| Interactive chatbot | No | Yes |
| User-driven, unpredictable requests | No | Yes |
| Scheduled reports | Yes | No |
| Latency affects customer experience | No | Yes |

### 中文笔记：Batch API

Batch API 是一次提交很多个独立请求，让系统在较长时间内处理。

```text
实时 API：快，适合聊天机器人，但成本较高
Batch API：慢（最多约 24 小时），但成本低 50%
```

适用情况：

```text
每天晚上总结 10,000 个 PDF → Batch API
客户正在聊天，必须马上回答 → 实时 Messages API
```

`custom_id` 是你自己设定的订单编号：

```python
"custom_id": "customer-123"
```

它让你知道每一个 batch 结果属于哪一个输入。

---

## 3. Business scenarios and API design

The exam tests your ability to translate a business requirement into API choices.

### Scenario: overnight insurance-claim summaries

Requirement:

```text
10,000 insurance claims
PDF documents
Need summaries by morning
Cost matters
```

Correct design:

```text
Files API       → upload and extract PDFs
Message Batches → submit 10,000 summaries
Scheduled job   → start the workflow overnight
```

Why:

- 10,000 fits the batch limit.
- Overnight processing tolerates the batch delay.
- Batch pricing reduces cost by 50%.

### Scenario: real-time customer service

Requirement:

```text
Interactive customer chatbot
Users are waiting
Requests arrive unpredictably throughout the day
```

Correct design:

```text
Real-time Messages API
```

Why:

- Customer experience needs seconds, not hours.
- User-driven traffic is unpredictable.
- Batch latency breaks the chat experience.

### Scenario: resume-to-job matching

Requirement:

```text
Upload resumes and job descriptions
Match candidates to roles
Email top five matches every day
```

Design:

| Requirement | Design decision |
|---|---|
| Resumes are PDFs | Files API |
| Daily scheduled workload | Message Batches API |
| Return candidate ID and score | Tool calling or structured JSON output |
| Same matching behavior across all requests | Shared system prompt/project instructions |
| Regular daily run | Scheduler or cron job |

### Scenario: product translation

Requirement:

```text
500 product descriptions
10 languages each
5,000 total requests
Brand tone must stay consistent
```

Design:

- Use Message Batches API, because 5,000 is under the 10,000-request limit.
- Put brand tone requirements in a system prompt shared by every request.
- Use structured output or tool calling only if a reliable key-value output format is required.

Avoid overengineering. If the goal is simply to summarize 100 articles, ordinary batch prompts may be enough. Do not add complex tools or schemas unless the requirement truly needs them.

---

## 4. Claude product surfaces

The course distinguishes several Claude surfaces. They solve different problems.

| Surface | Best for | Key characteristics |
|---|---|---|
| Claude.ai web | End-user browser chat | Projects, custom instructions, artifacts |
| Claude Desktop | Local interactive app | Local files with permission, MCP integrations |
| Claude Code / IDE integration | Programming assistance | Context-aware code help in supported IDEs |
| Raw API / SDK | Building applications | Programmatic control, model and parameter selection |

### Claude.ai web

Claude.ai is a browser-based chat interface for end users.

Course features:

- Interactive chat
- Projects and custom instructions
- Artifacts, including inline-rendered interactive content
- Free and paid subscription plans

It is not the raw API. You cannot assume Claude.ai interface features automatically appear in API responses.

### Artifacts are not raw API responses

The course's exam trap:

```text
Claude.ai can render an artifact or chart inline.
Therefore, the raw API returns the same rendered chart.
```

This is false.

The raw API returns data/content. If your own application needs a browser chart:

1. Ask the model for structured chart data, often JSON.
2. Use your front-end code to render it, for example with a charting library.

```text
Model → structured JSON → your front end → rendered chart
```

### Claude Desktop

Claude Desktop is a local desktop application for macOS and Windows.

Course characteristics:

- Can access permitted local files and folders.
- Supports tool integration through MCP.
- Uses a settings JSON configuration.
- Stores conversation history locally.

Use it when people want an interactive desktop experience with local resources. Do not select it for a large, automated, API-driven production workflow.

### Claude Code / IDE integration

Claude Code is for development workflows, such as:

- Context-aware code help
- Awareness of open files and editor context
- Suggestions and completions
- IDE integration and configuration

If the question asks for Anthropic-powered, context-aware coding help inside an IDE, choose the Claude Code/IDE integration concept, not a web chat interface or raw API.

### Raw API / SDK

Use the raw API when you are building your own application:

- Mobile app
- Web app
- Automated pipeline
- Backend service
- Custom chatbot

It gives programmatic control over:

- Model choice
- Prompting
- Parameters
- Tools
- Inputs and outputs
- API-key authentication
- Rate-limit and cost management

It does not provide a UI, automatic artifact rendering, or a built-in application front end.

### 中文笔记：选择 Claude 的使用界面

```text
用户直接聊天、想用网页功能/Artifacts → Claude.ai
用户在电脑上聊天，还要读本地文件 → Claude Desktop
开发时想要 IDE 内代码协助 → Claude Code / IDE integration
你要做自己的 App、网站或自动化程序 → Raw API / SDK
```

特别注意：

> Claude.ai 有的 UI 功能，不代表 Raw API 自动有。

例如：API 可以返回图表资料 JSON，但浏览器里的图表要由你的前端程序自己画出来。

---

## 5. Project instructions and configuration

The course describes a `CLAUDE.md`-style project-instruction pattern. It is a convention for keeping stable project context and rules.

Include:

### Project behavior

Explain what the project is and how Claude should behave.

```markdown
# Project instructions

This is a customer-support application.
Use a professional and concise tone.
Never invent account details.
Ask for clarification if the ticket lacks an order ID.
```

### Tool definitions

List available tools and when Claude should use them.

```markdown
## Tools

- `search_orders`: Use only when the user provides an order ID.
- `issue_refund`: Never use without explicit customer confirmation.
```

### Constraints

State actions Claude must not take.

```markdown
## Constraints

- Do not expose internal customer data.
- Do not promise a refund before order verification.
```

### Examples

For difficult or subtle behavior, add a small number of examples.

The course favors explicit, clear instructions over overly short or ambiguous rules.

### Important exam point

The course treats `CLAUDE.md` as a useful convention, not a mandatory API feature. Its goal is durable project-level context and instructions.

---

## 6. Model version pinning

Model identifiers can include a version date:

```python
model="claude-sonnet-4-20250514"
```

Pinning means selecting a specific dated model version instead of a moving `latest` alias.

### Pin a model version when

- You are in production.
- Output stability matters.
- You validated a specific version.
- Compliance or auditability requires version tracking.
- A regression from a model update would be expensive or unsafe.

### Use a latest model alias when

- You are rapidly prototyping.
- You want improvements automatically.
- You are in development/testing.
- The benefit of newer capabilities is greater than stability risk.

### Compliance scenario

Requirement:

```text
A financial-services system processes loan documents.
Auditors must know exactly which model produced each output.
```

Correct choice:

```text
Pin a specific dated model version.
```

### Pinning is not absolute reproducibility

Pinning controls the model version, but output can still be affected by other factors, such as:

- System prompt changes
- Tool-definition changes
- Input differences
- Sampling parameters
- Platform-level behavior

For stronger repeatability, control all relevant inputs and use a low or zero temperature when supported and appropriate.

---

## 7. Prompt and tool lifecycle management

Prompts and tools are production assets. Version them, test them, and keep rollback options.

### Prompt versioning

Store prompts in version control and use explicit versions.

Example layout:

```text
prompts/
├── summarization/
│   ├── v1.0.0.md
│   └── v1.1.0.md
└── translation/
    └── v2.0.0.md
```

Reference the desired version explicitly in application configuration:

```python
PROMPT_VERSION = "summarization/v1.1.0"
```

If quality drops after deployment, roll back by switching to the prior known-good prompt version.

Without prompt versioning, a rollback might require code edits and a new deployment, which is slower and riskier.

### Tool schema versioning and compatibility

Version tool definitions too, especially when modifying inputs.

Safe change:

```json
{
  "properties": {
    "query": {"type": "string"},
    "filter": {"type": "string"}
  },
  "required": ["query"]
}
```

Here, `filter` is optional. Old callers that send only `query` continue to work.

Breaking change:

```json
{
  "required": ["query", "filter"]
}
```

Old code that does not provide `filter` now fails validation.

For a breaking change:

- Keep a separately versioned tool definition, or
- Make new parameters optional first, and
- Test both old and new input shapes.

This is backward compatibility.

### Testing before production

#### Regression testing

1. Keep representative prior input/output pairs.
2. Run the new prompt, tool, or model against the same inputs.
3. Compare important outputs and quality measures.
4. Do not deploy if critical behavior unexpectedly changes.

#### A/B testing

After initial regression testing, route a small percentage of traffic to the new version and monitor:

- Output quality
- User feedback
- Task success rate
- Latency
- Error rate

If metrics decline, roll back.

#### Dry runs for batches

Before submitting a 10,000-request production batch:

1. Submit a small test batch using the new prompt/tool configuration.
2. Inspect results.
3. Submit the full production batch only after validation.

### Safe model upgrade sequence

```text
1. Pin the current production model.
2. Run the candidate model on representative production samples.
3. Compare output quality with regression tests.
4. If acceptable, optionally run a small A/B test.
5. Monitor metrics.
6. Roll back if quality falls.
```

Do not immediately route 50% of users to a new model before any regression validation.

---

## 8. Exam-style questions

### Question 1: overnight PDF processing

A company must summarize and categorize 10,000 PDF feedback forms overnight at the lowest possible cost.

**Answer:** Use the Files API for the PDFs and the Message Batches API for the 10,000 requests.

Why:

- PDFs are document inputs.
- 10,000 fits one batch.
- Overnight timing allows batch latency.
- Batch processing reduces cost by 50%.

### Question 2: browser chart rendering

A developer is building a chatbot that must display interactive browser charts for users.

**Answer:** Use the raw API to return structured chart data, then render the chart in the application front end.

Why:

- Artifact rendering is a Claude.ai web feature.
- Raw API output is not automatically rendered as a browser artifact.

### Question 3: adopting a newer model

A production system uses a pinned model. A newer model is available, but quality cannot regress.

**Answer:** Run regression tests that compare old and new model outputs on representative production inputs before deployment.

### Question 4: reusing a file ID over three days

A developer wants to use one uploaded file ID in many conversations for three days.

**Answer:** Under the course rule, the file expires after roughly 24 hours, so it must be re-uploaded once the ID expires.

---

## 9. High-value exam checklist

Know these points without notes:

- Files API returns a temporary file ID, it is not permanent storage.
- Put a document block before the instruction text block.
- Use inline text for small plain-text inputs, Files API for large documents and PDFs.
- Validate extracted content when PDF layout or tables matter.
- A Message Batch supports up to 10,000 requests.
- Batches cost 50% less but can take up to 24 hours.
- Use `custom_id` to map results to inputs.
- Batch requests run independently, not sequentially.
- Use batches for scheduled, predictable, high-volume work.
- Use real-time API for chat, immediate answers, and latency-sensitive requests.
- Claude.ai artifacts do not become raw API rendering features.
- Use raw API/SDK for applications and automation.
- Use Claude Desktop for interactive local-file and MCP workflows.
- Pin model versions in stable, audited production workflows.
- Version prompts and tools, test changes, and preserve rollback capability.
- Make added tool parameters optional when backward compatibility is required.

---

## One-page memory summary

```text
Files API:
  Upload document → file_id → reference in message
  Context, not permanent storage
  Large PDFs/docs: Files API
  Small text: inline content

Message Batches:
  Up to 10,000 requests
  Up to 24-hour processing
  50% lower cost
  Use custom_id for result mapping
  Parallel/independent requests

Choose:
  Overnight + high volume + cost matters → Batch API
  User waits now / chatbot → Real-time Messages API

Surfaces:
  Claude.ai → web chat and artifacts
  Desktop → local files and MCP
  Claude Code → IDE assistance
  Raw API → build your own application

Production:
  Pin model versions when stability/auditability matters
  Version prompts and tools
  Regression test, then limited rollout
  Keep rollback capability
```
