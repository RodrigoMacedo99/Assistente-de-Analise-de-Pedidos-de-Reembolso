"""Comando para iniciar a API mock localmente (issue #26)."""

import uvicorn

from ml_skills_reembolso.api.app import app


def main() -> None:
    uvicorn.run(app, host="127.0.0.1", port=8000)
