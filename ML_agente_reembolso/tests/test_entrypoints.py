"""Pontos de entrada: servidor da API e `python -m ml_skills_reembolso` (M6).

A execução real do servidor fica fora dos testes: uvicorn.run é substituído.
"""

import runpy
from typing import Any

import pytest
import uvicorn

from ml_skills_reembolso.api import servidor


def test_servidor_sobe_a_api_local_na_porta_8000(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    chamadas: list[dict[str, Any]] = []

    def falso_run(app: object, **kwargs: Any) -> None:
        chamadas.append({"app": app, **kwargs})

    monkeypatch.setattr(uvicorn, "run", falso_run)

    servidor.main()

    assert len(chamadas) == 1
    assert chamadas[0]["host"] == "127.0.0.1"
    assert chamadas[0]["port"] == 8000


def test_modulo_executavel_valida_a_politica_padrao(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr("sys.argv", ["ml-skills-reembolso"])

    with pytest.raises(SystemExit) as info:
        runpy.run_module("ml_skills_reembolso", run_name="__main__")

    assert info.value.code == 0
    assert "Política válida" in capsys.readouterr().out
