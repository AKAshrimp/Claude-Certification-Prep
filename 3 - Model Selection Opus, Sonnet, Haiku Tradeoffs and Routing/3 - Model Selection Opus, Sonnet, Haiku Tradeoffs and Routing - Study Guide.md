# Model Selection: Opus, Sonnet, Haiku, Tradeoffs, and Routing

## Course purpose

This guide explains how to choose a Claude model based on:

1. Quality and reasoning difficulty
2. Latency requirements
3. Cost and request volume

> **Course-specific note:** The numeric prices, latency estimates, model IDs, and context limits below reflect the course transcript. Check current Anthropic documentation before using them in production.

---

## 1. The three model tiers

| Model tier | Strength | Speed | Cost | Best use |
|---|---|---|---|---|
| Opus | Highest-quality complex reasoning | Slowest | Highest | Legal, scientific, strategic, and high-stakes analysis |
| Sonnet | Balanced quality and speed | Medium | Medium | General production applications |
| Haiku | Fast and inexpensive | Fastest | Lowest | Classification, extraction, formatting, triage |

The course teaches that all three models support a 200K-token context window. The main difference is not how much they can read, but how deeply and reliably they reason over what they read.

### The key principle

> Choose the least expensive model that reliably satisfies the task's quality and latency requirements.

Avoid:

- Using Opus for simple tasks.
- Using Haiku for high-stakes multi-step reasoning.
- Choosing a model only because the input document is large.

Large input size and reasoning complexity are separate dimensions.

---

## 2. Model profiles

### Opus

Choose Opus when the task requires:

- Multi-step reasoning
- Nuanced language understanding
- Complex instruction following
- Creative or strategic work
- Combining information across many sections
- High accuracy in high-stakes domains

Examples:

- Analyze a long legal document and identify conflicting clauses.
- Compare multiple scientific studies and form a recommendation.
- Produce a detailed legal memo with citations.
- Solve a complex problem requiring several reasoning steps.

Tradeoffs:

- Highest cost
- Highest latency
- Overkill for simple extraction or classification

### Sonnet

Sonnet is the production workhorse and balanced choice.

Use it for:

- Customer support with conversation history
- Code generation from specifications
- Moderate document summarization
- General API-driven applications where quality matters
- Tasks that need more than keyword matching but not the deepest reasoning

Example:

```text
Understand a customer's issue, inspect account history, follow company policy,
and write a helpful response.
```

### Haiku

Use Haiku for tasks that are straightforward and well-defined:

- Classification
- Extraction
- Formatting
- Simple question answering
- Triage
- Routing requests to another model
- High-volume processing where speed and cost matter

Haiku can still read a large context if its context window supports it. The limitation is reasoning depth, not necessarily input size.

Example:

```text
Extract every date from a 150,000-token legal document.
```

This is a large input but a simple extraction task, so the course selects Haiku.

---

## 3. How to choose a model in an exam scenario

Use this order:

### Step 1: Check latency

If the user needs an immediate response, eliminate slow options first.

Course estimates:

| Model | Typical response estimate |
|---|---:|
| Haiku | 0.5–1 second |
| Sonnet | 2–4 seconds |
| Opus | 5–10+ seconds for complex requests |

For interactive or sub-second applications, Haiku is often the best choice. Sonnet may be acceptable when quality is more important and the latency budget allows it. Opus is usually unsuitable for immediate chat.

### Step 2: Check reasoning complexity

Ask:

- Is this extraction or classification?
- Does it require following several rules?
- Must it synthesize conflicting information?
- Are errors expensive or dangerous?

Simple task → Haiku  
Moderate task → Sonnet  
Complex/high-stakes reasoning → Opus

### Step 3: Check cost and volume

At high volume, a small per-request price difference becomes a large operating cost.

The course gives approximate relationships:

- Haiku is about 20 times cheaper than Opus.
- Sonnet is about 5 times cheaper than Opus.

Do not pay for Opus quality when a cheaper model is sufficient.

---

## 4. Routing patterns

Routing means choosing a model dynamically instead of sending every request to the same model.

### Pattern A: Cheap model first, escalate on failure

```text
Request
  ↓
Haiku
  ↓
Quality/confidence check
  ├─ Good enough → return answer
  └─ Not good enough → retry with Sonnet or Opus
```

Possible escalation signals:

- Explicit uncertainty markers
- Error indicators
- Output too short or incomplete
- Extracted data fails schema validation
- Response does not meet required quality checks

Example pseudocode:

```python
def answer_with_escalation(request):
    answer = call_model("haiku", request)

    if passes_quality_check(answer):
        return answer

    answer = call_model("sonnet", request)

    if passes_quality_check(answer):
        return answer

    return call_model("opus", request)
```

The quality check must be reliable. Escalating every request defeats the cost benefit.

### Pattern B: Cascading fallback

```text
Try Haiku
  ↓ error or low confidence
Try Sonnet
  ↓ error or low confidence
Try Opus
```

This works best when the cheaper model can reliably signal uncertainty or failure.

### Pattern C: Classification-based routing

Use a small Haiku call to classify the request before sending it to the main model:

```text
User request
  ↓
Haiku classifier: simple / moderate / complex
  ├─ simple   → Haiku
  ├─ moderate → Sonnet
  └─ complex  → Opus
```

The classifier adds one API call and a small amount of latency, but can reduce total cost across thousands of requests.

Example:

```python
category = classify_with_haiku(user_request)

model_by_category = {
    "simple": haiku,
    "moderate": sonnet,
    "complex": opus,
}

response = model_by_category[category].invoke(user_request)
```

### Pattern D: Rule-based routing

Route based on known signals:

- User subscription tier
- Request type
- Prompt length
- Business hours
- Whether a previous attempt failed
- Whether the request is time-sensitive

Example:

```python
if request.kind == "classification":
    model = haiku
elif request.is_high_stakes:
    model = opus
else:
    model = sonnet
```

---

## 5. Cost engineering

A common production distribution is:

```text
80% simple requests → Haiku
15% moderate requests → Sonnet
5% critical requests → Opus
```

This is not a universal rule. It is an example of matching each request to the cheapest suitable model.

### Why “Opus for everything” is wrong

Using the strongest model for every request:

- Increases cost.
- May increase latency.
- Does not improve simple classification proportionally.
- Wastes capacity that should be reserved for difficult tasks.

### Human review changes model selection

If a human reviews every output before publication, the model may only need to create a reasonable first draft.

Example:

```text
Generate product descriptions → human editor reviews and corrects them
```

The course selects Haiku when the task is straightforward and human review catches quality issues.

---

## 6. Model pinning versus latest aliases

### Pin a dated model version when

- Production stability matters.
- You need reproducible outputs.
- A regulated organization requires auditability.
- You have validated a specific version.
- Model behavior changes could create legal, safety, or business risk.

```python
model = "claude-sonnet-4-20250514"
```

### Use a latest alias when

- You are prototyping.
- You want automatic improvements.
- You are in development or experimentation.
- You have monitoring and can detect behavior changes.

### Tradeoff

| Choice | Benefit | Risk |
|---|---|---|
| Pinned version | Stable and reproducible | Does not automatically receive newer improvements |
| Latest alias | Automatic improvements | Behavior may change and break tests |

For scientific research over six months, use a pinned dated model. Otherwise, another researcher may use the same alias later but receive a different model snapshot.

### Pinning is not total determinism

Pinning controls the model version, but outputs can still change because of:

- Different prompts
- Different tool definitions
- Different input data
- Sampling settings
- Other platform changes

Control all relevant variables and use low temperature when supported and appropriate.

---

## 7. Exam scenarios

### Scenario 1: product descriptions with human review

**Requirement:** Generate product descriptions. Humans review them before publishing. Response time is not critical.

**Answer:** Haiku.

Reason: The task is simple, human review catches errors, and the cheaper model is sufficient.

### Scenario 2: legal research

**Requirement:** Analyze 100,000 tokens of court documents and produce a detailed memo with citations. Accuracy is critical.

**Answer:** Opus.

Reason: The task requires multi-step legal reasoning, synthesis, and citation accuracy. The large context size alone is not the reason.

### Scenario 3: customer-support triage

**Requirement:** Sub-second classification into FAQ-answerable or human-agent-required.

**Answer:** Haiku.

Reason: Classification is simple, latency is critical, and volume makes cost important.

### Scenario 4: mixed workload

**Requirement:** 1,000,000 requests: 70% simple, 25% moderate, 5% complex.

**Answer:**

```text
Simple   → Haiku
Moderate → Sonnet
Complex  → Opus
```

Reason: This preserves appropriate quality while minimizing cost.

### Scenario 5: reproducible research

**Requirement:** Compare model responses in a six-month scientific study.

**Answer:** Pin a dated model version, not a latest alias.

---

## 8. 中文笔记

### 三个模型的记忆方式

```text
Opus   = 最强推理，最贵、最慢
Sonnet = 平衡质量、速度、价格，生产主力
Haiku  = 最快、最便宜，适合明确的简单任务
```

### 选择顺序

```text
先看速度要求
再看任务复杂度
最后看成本和请求量
```

输入很长不代表一定要 Opus。  
如果只是从大型文件中提取日期，Haiku 也可能足够。

### 路由

```text
先用便宜模型
    ↓
质量合格？→ 是：返回
    ↓ 否
升级 Sonnet 或 Opus
```

收益是：

> 大部分请求用便宜模型，只有真正困难的请求才使用昂贵模型。

---

## One-page memory summary

```text
Model choice = quality + latency + cost

Opus:
  complex reasoning, high stakes, highest cost/latency

Sonnet:
  balanced production workhorse

Haiku:
  simple classification/extraction/triage, fastest and cheapest

All three:
  course teaches the same 200K context window

Routing:
  cheap-first escalation
  cascading fallback
  classification-based routing

Production:
  pin dated versions for stability/reproducibility
  use latest aliases for experimentation and automatic improvement
```
