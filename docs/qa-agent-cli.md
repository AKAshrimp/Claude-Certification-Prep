# QA Agent CLI

Run a requirement and resume an approval checkpoint in separate processes:

```text
python -m qa_agent run --requirement requirement.txt
python -m qa_agent resume --run-id <run-id> --approval approve
```

Lifecycle checkpoints are stored as redacted JSON files in `.qa_agent_runs` by
default. Set `QA_AGENT_RUNTIME_DIR` to choose another local runtime directory.
Request bodies, response previews, and credential-like values are not stored.
