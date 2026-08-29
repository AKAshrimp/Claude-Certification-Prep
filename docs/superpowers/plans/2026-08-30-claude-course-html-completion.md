# Claude Course HTML Completion Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add understandable standalone HTML study pages for lessons 01–03 and 06–11, connect them from the overview, and validate the static site.

**Architecture:** Keep the existing self-contained dark-theme HTML pattern. Each lesson page owns its content, visual explanation, examples, and small quiz; `exam-guide.html` remains the index and only gains page links. Source content comes from each lesson Study Guide plus the supplied PDF.

**Tech Stack:** Static HTML, inline CSS, vanilla JavaScript, existing Python/pytest checks.

---

### Task 1: Create lesson pages 01–03

**Files:**
- Create: `1 - Claude API Mechanics Messages, Streaming, and Tool Use/lesson-01.html`
- Create: `2 - Files API, Batch Processing, and Application Design Patterns/lesson-02.html`
- Create: `3 - Model Selection Opus, Sonnet, Haiku Tradeoffs and Routing/lesson-03.html`

- [ ] Extract the lesson's exam-critical concepts from its Study Guide and PDF.
- [ ] Build each page with the existing header, hero, cards, flow/comparison, code/example, exam traps, bilingual explanations, and a 3-question local quiz.
- [ ] Add a back link to `../../exam-guide.html` and ensure each page opens directly from disk.
- [ ] Check HTML structure and quiz behavior in a browser or static inspection.

### Task 2: Create lesson pages 06–08

**Files:**
- Create: `6 - Workflows vs Agents and Multi-Agent Design/lesson-06.html`
- Create: `7 - Prompt Engineering XML Structure, Few-Shot, and Structured Output/lesson-07.html`
- Create: `8 - Tool Design and Model Context Protocol (MCP)/lesson-08.html`

- [ ] Extract source-grounded concepts and practical examples.
- [ ] Build consistent standalone pages with diagrams/comparisons, safe code snippets, Chinese support text, exam traps, and local quizzes.
- [ ] Link each page back to `../../exam-guide.html` and validate relative paths.

### Task 3: Create lesson pages 09–11

**Files:**
- Create: `9 - Security, Safety, and Guardrails/lesson-09.html`
- Create: `10 - Claude Code, Eval Design, and Debugging/lesson-10.html`
- Create: `11 - Full Exam Simulation and Test-Taking Strategy/lesson-11.html`

- [ ] Cover defense-in-depth security boundaries, evaluation/debugging workflow, and exam strategy without reproducing the full practice-test files.
- [ ] Link lesson 11 to both existing practice-test HTML files and back to the overview.
- [ ] Add the same local quiz/checkpoint pattern and validate the new pages.

### Task 4: Connect the overview

**Files:**
- Modify: `exam-guide.html` lesson `pages` map and any lesson-card metadata needed for links.

- [ ] Add entries for 01, 02, 03, 06, 07, 08, 09, 10, and 11.
- [ ] Confirm cards render links and existing 04/05 links remain unchanged.
- [ ] Preserve the user's existing `cache.html` modification.

### Task 5: Validate and review

**Files:**
- Test: all new lesson pages and `exam-guide.html`.

- [ ] Parse/check every new page for `<!doctype html>`, title, overview back-link, quiz script, and balanced basic tags.
- [ ] Run `python -m pytest -q` from `project`.
- [ ] Review `git diff --stat` and `git status` to confirm the PDF and existing local HTML edit remain untouched.
