import importlib
import os

import qa_agent


def test_project_dotenv_file_loads_configuration(monkeypatch, tmp_path):
    (tmp_path / ".env").write_text(
        "ANTHROPIC_API_KEY=test-key\nCLAUDE_MODEL=test-model\n",
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("CLAUDE_MODEL", raising=False)

    importlib.reload(qa_agent)

    assert os.environ["ANTHROPIC_API_KEY"] == "test-key"
    assert os.environ["CLAUDE_MODEL"] == "test-model"
