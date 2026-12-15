# ADR-003: AI assistant with allow-listed, read-only tools

**Status:** Accepted · **Date:** 2026-12-14

## Context
Managers should be able to ask plain-English questions and get answers backed by data. The risks: the model inventing numbers, running harmful or expensive queries, or exposing data it shouldn't.

## Decision
- Use the Claude **Messages API** with **user-defined tools**, and run the tool loop in our own Python code so every call can be validated, logged and capped.
- Tools are **fixed, parameterised queries** over `mart` and `ml` views. The model chooses a tool and its parameters, but never writes SQL that gets executed.
- Tools connect through a **read-only database role** (`autoinsight_assistant`), with a statement timeout and row limits.
- Default model is `claude-opus-5-5`, set through configuration. Changing to a cheaper model is a measured decision in Module 6.
- Every interaction is written to `app.assistant_audit_log`.

## Alternatives considered
- **Text-to-SQL (the model writes SQL):** more flexible, but much harder to secure and verify. It could be added later as a restricted "analyst mode" with a SELECT-only parser, if there's a clear need.
- **Claude Managed Agents** (Anthropic hosts the agent loop): less code to write, but our database would have to be reachable from Anthropic's sandbox, it adds per-session runtime cost, it's a beta feature, and building the loop ourselves is a learning goal of Module 6.
- **No tools (paste data into the prompt):** simple, but costly on tokens, has limited coverage, and makes answers hard to trace.

## Consequences
- The assistant can only answer questions the tools cover. `list_available_metrics` tells it what those are.
- Answers are traceable and reproducible, and the UI shows the data used.
- New questions mean adding a new tested tool, which is deliberate friction.
