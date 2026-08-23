import asyncio
import json
from pathlib import Path

import httpx
import typer

from .api import app as api_app


app = typer.Typer()

# [第 6 課] The CLI delegates lifecycle operations to the FastAPI boundary.

async def _post(path: str, payload: dict) -> dict:
    transport = httpx.ASGITransport(app=api_app)
    async with httpx.AsyncClient(transport=transport, base_url="http://qa-agent") as client:
        response = await client.post(path, json=payload)
        response.raise_for_status()
        return response.json()


@app.command()
def run(requirement: Path = typer.Option(..., "--requirement", exists=True, readable=True)) -> None:
    """Start a QA run from a requirement file."""
    print(json.dumps(asyncio.run(_post("/runs", {"requirement": requirement.read_text(encoding="utf-8")})),
                     ensure_ascii=False))


@app.command()
def resume(
    run_id: str = typer.Option(..., "--run-id"),
    approval: str = typer.Option(..., "--approval"),
) -> None:
    """Resume a paused run after an explicit approval decision."""
    print(json.dumps(asyncio.run(_post(f"/runs/{run_id}/approval", {"approval": approval})),
                     ensure_ascii=False))
