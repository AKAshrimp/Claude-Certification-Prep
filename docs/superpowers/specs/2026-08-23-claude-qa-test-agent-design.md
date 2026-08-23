# Claude QA Test Agent 設計規格

## 1. 目標

建立一個 Python 3.11 的 REST API 測試代理人，使用 Anthropic Claude SDK 進行測試案例生成與失敗分析，使用 LangGraph 編排固定 QA workflow、條件分支、bounded retry 與人工核准。

第一版必須同時支援：

- 預設使用本地 FastAPI mock API。
- 透過 `BASE_URL` 切換到真實測試環境。
- CLI 執行模式。
- FastAPI service 模式。
- JSON 與 Markdown 測試報告。

系統不可讓模型直接發送 HTTP 或執行任意程式碼；所有外部動作都必須經過 allow-listed Python tool。

## 2. 非目標

- 不在第一版加入任意 URL 存取。
- 不把生產環境作為預設目標。
- 不建立完整的 MCP server；只保留未來接入只讀 OpenAPI／測試知識庫的 extension boundary。
- 不把所有步驟交給自主 agent；固定流程由程式控制，只有案例生成與失敗分析使用模型推理。

## 3. 架構

```text
需求 / API 測試描述
        |
        v
validate_request
        |
        v
generate_test_cases  -- Claude + Pydantic output
        |
        v
select_next_case
        |
        +--> request_approval_if_needed -- pause/resume checkpoint
        |
        v
execute_api_test -- allow-listed tool
        |
        v
verify_result -- transport / protocol / business assertion
        |
        +--> retry transient error, at most 2 times
        +--> analyze_failure for assertion or repeated failure
        +--> select_next_case
        |
        v
finalize_report -- JSON + Markdown
```

### 3.1 模組

```text
qa_agent/
├── app/
│   ├── graph.py
│   ├── state.py
│   ├── claude_client.py
│   ├── prompts.py
│   ├── schemas.py
│   ├── tools.py
│   ├── guards.py
│   └── report.py
├── mock_api/
│   └── main.py
├── tests/
├── main.py
├── api.py
├── pyproject.toml
└── .env.example
```

### 3.2 Graph state

Graph state 使用 TypedDict 或 Pydantic model，保存：

- `requirement`
- `test_cases`
- `current_index`
- `results`
- `retry_count`
- `approval_required`
- `status`
- `errors`
- `token_usage`

Worker 或分析步驟只接收其所需的最小資料，不複製不必要的完整對話歷史。

## 4. Claude SDK 設計

### 4.1 Messages API

Anthropic client 使用環境變數取得 API key 與 model。每次 request 明確設定 `model`、`max_tokens` 與 `messages`。system prompt 使用獨立的 `system` 參數，不放入 messages。

```python
# [第 1 課：Claude API Mechanics]
# 內容：Messages API 的必要欄位與 system prompt 邊界。
# 重點：max_tokens 必須明確提供；system 不應放成 messages role。
```

生成案例與失敗分析使用不同 model tier：簡單分類可使用 Haiku，較複雜的失敗推理可使用 Sonnet。這個 routing 必須由 application policy 控制，而不是讓模型任意切換。

### 4.2 Streaming 與 usage

CLI 對最終報告或分析文字使用 streaming，降低使用者感受到的延遲。服務端可提供非 streaming JSON response。記錄 `input_tokens` 與 `output_tokens`，但不記錄完整 prompt、response 或 secret。

### 4.3 Structured output

Claude 的案例輸出必須解析並驗證成 `TestCase` schema。schema 禁止未知欄位，HTTP method、risk 與 assertion kind 使用 enum。解析失敗只能在 bounded 次數內重新要求模型修正，超過上限就標記為 `model_output_error`。

## 5. Tool 設計

核心工具為 `execute_api_request`：

- `method`: `GET`, `POST`, `PUT`, `PATCH`, `DELETE`
- `path`: 只允許配置的 API path
- `headers`: 經過敏感 header 過濾
- `query`: 受 schema 限制的字串字典
- `body`: 可選 JSON object
- `expected_status`: 有範圍限制的整數

工具必須：

- 將 host 固定為 `BASE_URL`。
- 設定 connection、read 與 total timeout。
- 限制 response body 大小。
- 限制每次 run 的 request 數量。
- 對 state-changing method 執行人工核准檢查。
- 回傳最小必要的 status、headers 摘要、body 摘要與 timing。

每個 Claude `tool_use` block 都必須產生對應的 `tool_result`，並保留相同的 `tool_use_id`。多個彼此獨立的 tool call 可以並行；依賴前一個結果的呼叫必須依序執行。

```python
# [第 8 課：Tool Design and MCP]
# 內容：工具 schema 與完整 tool-use loop。
# 重點：每個 tool_use 都要回傳 matching tool_result，不能只處理第一個。
```

## 6. 安全與人工核准

### 6.1 輸入與輸出防護

API 呼叫前：

- 驗證需求長度與格式。
- 拒絕明顯 prompt injection、任意 code execution 與任意 URL 指令。
- 檢查速率限制與 run budget。
- 將使用者需求與外部文件標為不可信資料。

API 呼叫後：

- 驗證輸出 schema。
- 過濾 secret、Authorization、可能的 PII 與過大的 response。
- 不讓未驗證的模型輸出直接執行。

### 6.2 Least privilege

測試工具只具備對配置 target 的 HTTP 存取能力，不具備 filesystem delete、shell execution 或任意網路連線能力。真實環境的 credential 從 environment 或 secret manager 取得，永不寫入 source code、版本控制或一般 log。

### 6.3 Approval checkpoint

`POST`、`PUT`、`PATCH`、`DELETE` 或其他可能改變狀態的案例預設需要核准。CLI 顯示待核准狀態；FastAPI 回傳 `202 Accepted` 與可恢復的 run identifier。核准結果寫入 checkpoint 後，graph 才能 resume。

```python
# [第 6 課與第 9 課：Human-in-the-loop / Guardrails]
# 內容：有副作用的 API 測試在執行前暫停。
# 重點：人工核准是安全邊界，不應以較強模型或 prompt 取代。
```

## 7. 驗證、retry 與錯誤分類

每個結果依序驗證：

1. Transport：timeout、DNS、connection failure。
2. Protocol：status code、content type、response size。
3. Business assertion：JSONPath、欄位型別、值域與案例預期。

錯誤分類：

- `product_bug`
- `test_defect`
- `environment_error`
- `blocked_by_policy`

retry 規則：

- 每個案例最多 2 次 retry。
- 只 retry timeout、connection reset 與暫時性 5xx。
- assertion failure 不盲目 retry，交給 failure-analysis node。
- 達到上限後轉為分析或人工升級。

```python
# [第 5 課：Agent Architecture]
# 內容：bounded agent loop 與結果驗證。
# 重點：每輪都要 verify，且必須有明確的 max retry / termination 條件。
```

## 8. CLI 與 FastAPI 介面

CLI 提供：

```text
python -m qa_agent run --requirement requirement.txt
python -m qa_agent resume --run-id <id> --approval approve
```

FastAPI 提供：

```text
POST /runs
GET  /runs/{run_id}
POST /runs/{run_id}/approval
GET  /runs/{run_id}/report
```

服務 API 不回傳 API key、Authorization header 或完整敏感 payload。

## 9. 測試策略

必須提供：

- schema unit tests
- URL、method、header 與 tool permission tests
- mock FastAPI integration tests
- graph routing tests
- prompt injection rejection tests
- response DLP／redaction tests
- retry upper-bound tests
- approval pause/resume tests
- deterministic evaluation fixtures

mock API 至少包含：

- 成功的 `GET /users`
- 預期失敗的 validation endpoint
- 暫時性 503 endpoint
- 需要核准的 state-changing endpoint
- malformed JSON 或 schema mismatch 的 endpoint

## 10. 課程對應表

| 課程 | 實作位置 | 重點 |
|---|---|---|
| 第 1 課 | `claude_client.py` | Messages、streaming、stop reason、usage |
| 第 3 課 | model routing | Haiku / Sonnet trade-off |
| 第 4 課 | state、budgets、retry | context 與成本控制 |
| 第 5 課 | `graph.py` | agent loop、verification、checkpoint |
| 第 6 課 | workflow、conditional edges | 固定流程與局部 agent 的取捨 |
| 第 7 課 | `prompts.py`、`schemas.py` | XML、few-shot、structured output |
| 第 8 課 | `tools.py` | schema、tool-use loop、MCP boundary |
| 第 9 課 | `guards.py` | injection、least privilege、rate limit、safe logging |
| 第 10 課 | `tests/` | pytest、evaluation、debugging |
| 第 11 課 | README / examples | 整合 trade-off 與考試題型 |

## 11. 驗收條件

完成時，使用者可以：

1. 不設定外部 API，啟動 mock API 並執行完整 CLI run。
2. 看到 Claude 生成且經 schema 驗證的 test cases。
3. 看到每個 API case 的 request summary、verification 結果與錯誤分類。
4. 驗證 retry 不會超過上限。
5. 驗證 state-changing case 會暫停等待核准。
6. 透過 `BASE_URL` 切換測試環境。
7. 透過 FastAPI 建立、查詢、核准與取得測試報告。
8. 執行完整 pytest suite。
