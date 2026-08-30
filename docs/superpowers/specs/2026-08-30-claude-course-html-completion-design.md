# Claude Course HTML Completion Design

## Goal

Complete the interactive CCDV-F study experience for lessons 01–03 and 06–11 using the existing `exam-guide.html`, `lessons/04-token-optimization.html`, and `lessons/05-agent-architecture.html` visual language, with the supplied lesson folders and PDF as the content sources.

## Scope

- Keep the existing dark Exam Studio visual system and bilingual English-first presentation.
- Preserve the current 04 and 05 pages and existing user edits.
- Create standalone lesson pages for 01, 02, 03, 06, 07, 08, 09, 10, and 11.
- Add links from the lesson cards in `exam-guide.html` to each standalone page.
- Use a consistent learning structure on every new page: mental model, visual process or comparison, practical code/example, exam traps, and a short interactive checkpoint.
- Ground lesson claims in the matching numbered study guide and the supplied PDF. Lesson 11 should link to both included practice exams rather than duplicating their full question banks.

## Architecture

Each lesson is a self-contained static HTML document with inline CSS and JavaScript, matching the existing pages so it works when opened directly from disk. The overview page remains the navigation hub; its existing lesson data gains page metadata only. No framework, build step, external dependency, or backend is introduced.

Content is divided among independent lesson pages so learners can study one concept at a time. Shared visual conventions are copied from the existing pages instead of introducing a new design system. Interactive checkpoints are local to each page and provide immediate feedback without storing sensitive data.

## Content Mapping

| Lesson | Main concepts to explain | Practical anchor |
|---|---|---|
| 01 | Messages API, roles, request shape, streaming, tool-use loop | Request/response anatomy |
| 02 | Files API, uploads, batch requests, asynchronous polling, application patterns | Document-to-batch pipeline |
| 03 | Opus/Sonnet/Haiku capability, cost, latency, routing | Task router decision tree |
| 06 | Workflow vs agent, LangGraph-style nodes/edges, multi-agent patterns, approvals | Deterministic QA pipeline |
| 07 | Prompt structure, XML boundaries, few-shot examples, structured output | Validated test-case prompt |
| 08 | Tool schemas, tool results, validation, MCP client/server boundaries | Narrow safe HTTP tool |
| 09 | Prompt injection, SSRF, secret handling, least privilege, defense in depth | Request security boundary |
| 10 | Claude Code, eval design, golden sets, regression, observability, debugging | Failing test trace |
| 11 | Exam format, timing, elimination strategy, practice-test workflow | Two practice-test links and checklist |

## Validation

- Verify every new HTML file has valid basic document structure and links back to `exam-guide.html`.
- Verify overview links point to existing files and all 11 lesson cards render.
- Run the existing Python test suite and the lesson-page tests.
- Inspect the final Git diff to ensure only the intended documentation and HTML files changed; retain pre-existing `lessons/04-token-optimization.html` and PDF changes.

