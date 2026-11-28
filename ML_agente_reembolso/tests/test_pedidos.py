"""Valida a estrutura dos pedidos de exemplo (M1, issue #12).

Os exemplos são dados fixos e fictícios (RNF08). Um campo malformado aqui
passaria despercebido até a API mock (M3), então o formato é conferido já na M1.
"""

import json
import re
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

PEDIDOS_PATH = (
    Path(__file__).resolve().parents[1]
    / "src"
    / "ml_skills_reembolso"
    / "dados"
    / "pedidos.json"
)

CAMPOS_OBRIGATORIOS = {
    "id",
    "data_entrega",
    "categoria",
    "valor",
    "status",
    "data_solicitacao",
}
STATUS_VALIDOS = {"entregue", "reembolsado"}
VALOR_REGEX = re.compile(r"^\d+\.\d{2}$")


def _pedidos() -> list[dict[str, Any]]:
    dados: dict[str, Any] = json.loads(PEDIDOS_PATH.read_text(encoding="utf-8"))
    pedidos: list[dict[str, Any]] = dados["pedidos"]
    return pedidos


def test_todo_pedido_tem_exatamente_os_campos_esperados() -> None:
    for pedido in _pedidos():
        assert set(pedido) == CAMPOS_OBRIGATORIOS, pedido.get("id")


def test_ids_sao_unicos() -> None:
    ids = [pedido["id"] for pedido in _pedidos()]

    assert len(ids) == len(set(ids))


def test_datas_estao_no_formato_iso() -> None:
    for pedido in _pedidos():
        for campo in ("data_entrega", "data_solicitacao"):
            date.fromisoformat(pedido[campo])


def test_solicitacao_nao_e_anterior_a_entrega() -> None:
    for pedido in _pedidos():
        entrega = date.fromisoformat(pedido["data_entrega"])
        solicitacao = date.fromisoformat(pedido["data_solicitacao"])

        assert solicitacao >= entrega, pedido["id"]


def test_valor_e_texto_decimal_com_duas_casas() -> None:
    for pedido in _pedidos():
        assert isinstance(pedido["valor"], str), pedido["id"]
        assert VALOR_REGEX.match(pedido["valor"]), pedido["id"]
        assert Decimal(pedido["valor"]) > 0, pedido["id"]


def test_status_e_categoria_sao_validos() -> None:
    for pedido in _pedidos():
        assert pedido["status"] in STATUS_VALIDOS, pedido["id"]
        assert isinstance(pedido["categoria"], str), pedido["id"]
        assert pedido["categoria"].strip(), pedido["id"]
