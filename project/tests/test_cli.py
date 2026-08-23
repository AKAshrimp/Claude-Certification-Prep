import importlib


def test_module_entrypoint_delegates_to_cli_app(monkeypatch):
    cli = importlib.import_module("qa_agent.cli")
    entrypoint = importlib.import_module("qa_agent.__main__")

    assert entrypoint.app is cli.app
