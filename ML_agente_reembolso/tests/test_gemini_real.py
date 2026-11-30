"""Teste contra o Gemini real (M5). Só roda com chave e com RUN_LIVE_GEMINI=1.

Não roda na CI nem no pré-commit por padrão, para não gastar cota. Para rodar:
    RUN_LIVE_GEMINI=1 uv run pytest tests/test_gemini_real.py
"""

import os
from datetime import date
from decimal import Decimal

import pytest

from ml_skills_reembolso.agente.gemini import criar_agente_gemini
from ml_skills_reembolso.dominio.entidades import Pedido, Resultado

RODAR = os.getenv("RUN_LIVE_GEMINI") == "1"


@pytest.mark.skipif(not RODAR, reason="defina RUN_LIVE_GEMINI=1 para chamar o Gemini")
def test_gemini_real_devolve_decisao_valida() -> None:
    agente = criar_agente_gemini(versao_politica="0.1.0")
    pedido = Pedido(
        id="PED-LIVE",
        data_entrega=date(2026, 1, 10),
        data_solicitacao=date(2026, 1, 15),
        categoria="eletronicos",
        valor=Decimal("1000.00"),
        status="entregue",
    )

    decisao = agente.propor(pedido)

    assert decisao.resultado in set(Resultado)
    assert decisao.pedido_id == "PED-LIVE"
