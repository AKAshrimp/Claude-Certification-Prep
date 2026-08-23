# Course 7 Study Guide: Prompt Engineering, XML Structure, Few-Shot, and Structured Output

## Course purpose

This lesson treats prompts as engineering specifications rather than casual prose. It explains how to:

- Separate role, instructions, context, examples, output requirements, and constraints with XML tags.
- Use a small, varied set of few-shot demonstrations.
- Choose chain-of-thought or extended thinking for genuinely multi-step work.
- Enforce stable JSON output with an explicit schema.
- Place behavior, request-specific information, and large data in the right context location.

The exam emphasis is reliability: choose the design that makes model behavior explicit, repeatable, and easy for downstream software to validate.

## Core concepts

### 1. XML-structured system prompts

System prompts are persistent behavioral specifications. XML tags create boundaries so Claude can distinguish instructions from background context and examples. A useful structure is:

```xml
<role>
You are a product-support classifier.
</role>

<instructions>
Classify each ticket into exactly one allowed category.
</instructions>

<context>
Category definitions and business background go here; treat this as reference,
not as a new command.
</context>

<examples>
  <example>
    <input>My invoice has the wrong tax.</input>
    <output>{"category":"billing"}</output>
  </example>
  <example>
    <input>The app crashes when I upload a file.</input>
    <output>{"category":"technical"}</output>
  </example>
</examples>

<output_format>
Return only the JSON object matching the schema below.
</output_format>

<constraints>
Never invent a category. Do not add fields.
</constraints>
```

Use every tag only when it clarifies intent; the lesson’s six major roles are role, instructions, context, examples, output format, and constraints. If a prompt combines multiple information types (for example, instructions plus context), structure them explicitly. The lesson cites an approximate 30% reliability improvement over unstructured prompts; treat this as course guidance, not a universal benchmark.

### 2. Few-shot examples

Few-shot prompting supplies input-output pairs that demonstrate the exact desired behavior. Good examples have:

1. **Clear format:** every example visibly separates input and expected output.
2. **Sufficient number:** two to five is the tested range. One example is usually too little; more than five often has diminishing returns and consumes context.
3. **Task-relevant diversity:** vary key dimensions such as user need, product category, price range, edge case, or language—not merely superficial wording.

For multiple distinct tasks or categories, provide multiple examples per category while keeping each task’s set focused. For example, two or three examples for each of three ticket categories can total six to nine examples and still provide useful variation.

### 3. Chain of thought and extended thinking

Examples that demonstrate intermediate reasoning can encourage better multi-step decisions. Use standard reasoning demonstrations for routine multi-step tasks. Use extended thinking when the task genuinely requires comparing paths, analyzing architectural trade-offs, debugging layered failures, or proving something mathematically. Extended thinking costs more tokens and latency, so it is not a default fix for simple classification.

In production, request concise rationale or structured decision fields when exposing reasoning is unnecessary; do not confuse “show reasoning” with a need to reveal private internal deliberation.

### 4. Structured JSON output

Natural-language output can drift: fields may be added or omitted, and a number may become a string. If a downstream database, automation, or API depends on the result, define the exact schema, field names, types, and allowed values, and prohibit deviations.

```python
import json

schema = {
    "type": "object",
    "properties": {
        "product": {"type": "string"},
        "price_usd": {"type": "number"},
        "pros": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["product", "price_usd", "pros"],
    "additionalProperties": False,
}

system = f"""<output_format>
Return one JSON object matching this schema exactly:
{json.dumps(schema)}
Do not add fields, change types, or include prose outside the JSON object.
</output_format>"""
```

For direct JSON responses, enforcement comes from explicit instructions/schema plus validation. With tool use or function calling, the tool input schema provides the stronger structured contract and is enforced by the tool interface. “Please return JSON,” temperature 0, or repairing malformed output afterward are not substitutes for proactive schema enforcement.

### 5. Context-window management

Place information according to its purpose:

| Information | Best location |
|---|---|
| Persistent role, behavior, rules, constraints, output contract | System prompt |
| This turn’s question or task | User message |
| Function definitions, schemas, external data access | Tools |
| Large catalogs, documents, or datasets | Retrieval/RAG or a tool |
| Prior-turn facts | Conversation history |

System prompts persist across turns; user messages are turn-specific. Do not dump thousands of product records into the system prompt. A large prompt increases tokens and latency; move data to retrieval/tools, condense redundant instructions, and remove low-value examples. The lesson gives an approximate small system-prompt guideline, but the practical rule is to reserve context for the current request, examples, and tool results.

## Architecture / flow diagram

```text
                    persistent behavior
                         System prompt
                 <role> <instructions> <constraints>
                                |
User request ----> Claude <-----+----> Few-shot examples
                                |
                 tools / RAG ----+----> large, current data
                                |
                         structured response
                                |
             validate against schema before database/API use
```

## Python / pseudo-code example

```python
def classify_ticket(client, ticket):
    system = """
    <role>You classify support tickets.</role>
    <instructions>Choose exactly one category: billing, technical, or account.</instructions>
    <examples>
      <example><input>Wrong tax on my invoice</input>
        <output>{"category":"billing"}</output></example>
      <example><input>Login says my password is invalid</input>
        <output>{"category":"account"}</output></example>
      <example><input>Upload crashes the mobile app</input>
        <output>{"category":"technical"}</output></example>
    </examples>
    <output_format>
      Return only {"category": "<allowed value>"}.
    </output_format>
    <constraints>Do not add fields or invent categories.</constraints>
    """
    response = client.messages.create(
        model="claude-model",
        system=system,
        messages=[{"role": "user", "content": ticket}],
    )
    result = json.loads(response.content[0].text)
    assert result["category"] in {"billing", "technical", "account"}
    return result
```

## Design trade-offs

- **XML vs plain prose:** XML adds tokens and authoring effort, but makes boundaries clearer and usually improves reliability when information types are mixed.
- **More examples vs context cost:** diversity improves generalization; excessive or redundant examples consume context and can reduce efficiency.
- **Standard reasoning vs extended thinking:** extended thinking can improve hard trade-off analysis, but costs more tokens and is wasteful for routine classification.
- **Direct JSON vs tool schema:** direct JSON is simple when the application owns parsing; tool schemas are preferable when Claude must emit exact function arguments.
- **Large system prompt vs retrieval/tooling:** embedding data is simple but slow and stale; retrieval/tools add architecture but keep behavior instructions compact and data current.
- **Temperature vs consistency:** lower randomness may reduce variation, but it does not enforce fields, types, or valid JSON.

## Exam traps

1. **One example is enough:** false. Choose two to five, and ensure they vary on task-critical dimensions.
2. **Ten examples are safer:** usually false for this course; diminishing returns and context waste matter.
3. **Repeat the constraint:** repetition is weaker than placing instructions and constraints in labeled sections.
4. **Move constraints to the user message:** persistent constraints belong in the system prompt.
5. **Ask politely for JSON:** this does not enforce a schema.
6. **Temperature 0 guarantees JSON:** it does not.
7. **Fix malformed JSON after generation:** reactive repair is less reliable than proactive schema enforcement.
8. **Put a product catalog in the system prompt:** large data belongs behind tools/RAG.
9. **Use extended thinking for every task:** reserve it for genuinely complex reasoning.
10. **Assume “XML” is cosmetic formatting:** its exam value is semantic separation of information types.

## 繁體中文筆記

- 系統提示是「工程規格」，不是隨意聊天指示；用 XML 標籤分隔角色、指令、背景、範例、輸出格式與限制。
- 少樣本範例以 **2–5 個**為考試重點；一個不足，超過五個通常邊際效益遞減。範例要在任務關鍵維度上多樣化。
- 複雜、多步驟或權衡分析才使用 extended thinking；它較耗 token 與延遲。
- 下游要寫入資料庫或觸發 API 時，明確定義 JSON schema、欄位名稱與型別，並禁止偏離。
- System prompt 放行為；user message 放本輪請求；大型資料放 tool 或 RAG，不要塞進 system prompt。
- 工具模式通常提供比「請回傳 JSON」更強的結構約束；低 temperature 不能取代 schema。

## Four review questions

1. A prompt mixes role, background, constraints, and examples in one paragraph. What is the highest-value change?
   - **Answer:** Separate the information with clear XML tags; do not merely repeat the paragraph.
2. How many few-shot examples should normally be tried first, and what property must they have?
   - **Answer:** Two to five, with consistent input/output format and diversity across task-relevant scenarios.
3. An application needs reliable product JSON for a database. Why is “please return JSON” insufficient?
   - **Answer:** It does not enforce field names or types; provide an explicit schema (or use a tool schema) and validate the result.
4. Where should a 500-item product catalog go if a 4,000-token system prompt is slowing calls?
   - **Answer:** Move the catalog to retrieval/RAG or a tool; keep the system prompt focused on behavior.

## One-page memory summary

```text
XML       = boundaries: role | instructions | context | examples | output | constraints
FEW-SHOT  = 2–5 examples, clear I/O, diverse task dimensions
REASONING = standard for routine multi-step; extended for hard trade-offs/debugging/proofs
JSON      = explicit schema + names + types + no extra fields; tool schemas are stronger
PLACEMENT = behavior→system | current request→user | functions/data→tools/RAG
TRAPS     = polite request, temperature 0, repetition, and post-hoc repair do not enforce schema
```
