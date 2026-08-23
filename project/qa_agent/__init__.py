"""Claude QA test agent package."""

from pathlib import Path

from dotenv import load_dotenv

load_dotenv(dotenv_path=Path.cwd() / ".env")

__version__ = "0.1.0"
