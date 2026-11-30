"""Testes de ponta a ponta da API mock com o cliente de testes do FastAPI (M3)."""

import json
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from ml_skills_reembolso.api.app import create_app
from ml_skills_reembolso.api.armazenamento import PEDIDOS_PATH, Armazenamento


def _cliente() -> TestClient:
    # Cada teste recebe um armazenamento novo, para não vazar estado entre eles.
    return TestClient(create_app(Armazenamento.carregar()))


def _pedidos_fixos() -> dict[str, dict[str, Any]]:
    dados: dict[str, Any] = json.loads(Path(PEDIDOS_PATH).read_text(encoding="utf-8"))
    pedidos: dict[str, dict[str, Any]] = {p["id"]: p for p in dados["pedidos"]}
    return pedidos


def _reembolso(pedido_id: str) -> dict[str, Any]:
    return {
        "pedido_id": pedido_id,
        "resultado": "aprovado",
        "valor": "1000.00",
        "motivos": [],
        "versao_politica": "0.1.0",
    }


def test_consulta_pedido_existente_devolve_os_dados() -> None:
    client = _cliente()
    esperado = _pedidos_fixos()["PED-Q1-01"]

    resposta = client.get("/pedidos/PED-Q1-01")

    assert resposta.status_code == 200
    assert resposta.json() == esperado


def test_consulta_pedido_inexistente_devolve_404_claro() -> None:
    resposta = _cliente().get("/pedidos/PED-NAO-EXISTE")

    assert resposta.status_code == 404
    assert "PED-NAO-EXISTE" in resposta.json()["detail"]


def test_registra_reembolso_e_devolve_201() -> None:
    payload = _reembolso("PED-Q1-01")

    resposta = _cliente().post("/reembolsos", json=payload)

    assert resposta.status_code == 201
    assert resposta.json() == payload


def test_reembolso_de_pedido_ja_reembolsado_devolve_409() -> None:
    # PED-Q1-09 tem status "reembolsado" nos dados fixos.
    resposta = _cliente().post("/reembolsos", json=_reembolso("PED-Q1-09"))

    assert resposta.status_code == 409
    assert "já foi reembolsado" in resposta.json()["detail"]


def test_segundo_reembolso_do_mesmo_pedido_devolve_409() -> None:
    client = _cliente()
    assert client.post("/reembolsos", json=_reembolso("PED-Q1-01")).status_code == 201

    resposta = client.post("/reembolsos", json=_reembolso("PED-Q1-01"))

    assert resposta.status_code == 409


def test_reembolso_de_pedido_inexistente_devolve_404() -> None:
    resposta = _cliente().post("/reembolsos", json=_reembolso("PED-NAO-EXISTE"))

    assert resposta.status_code == 404


def test_payload_invalido_devolve_422() -> None:
    client = _cliente()
    casos_invalidos: list[dict[str, Any]] = [
        {**_reembolso("PED-Q1-01"), "resultado": "talvez"},
        {**_reembolso("PED-Q1-01"), "valor": 1000.0},
        {**_reembolso("PED-Q1-01"), "valor": "10.5"},
        {**_reembolso("PED-Q1-01"), "motivos": ["motivo_inventado"]},
        {**_reembolso("PED-Q1-01"), "campo_extra": True},
    ]

    for payload in casos_invalidos:
        assert client.post("/reembolsos", json=payload).status_code == 422, payload


def test_documentacao_interativa_expoe_o_contrato() -> None:
    client = _cliente()

    assert client.get("/docs").status_code == 200

    esquema = client.get("/openapi.json").json()
    assert "/pedidos/{pedido_id}" in esquema["paths"]
    assert "/reembolsos" in esquema["paths"]
    assert {"PedidoOut", "ReembolsoIn", "ReembolsoOut"} <= set(
        esquema["components"]["schemas"]
    )
