"""Testes do motor determinístico (M2), alimentados pelo gabarito (issue #24)."""

import json
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from ml_skills_reembolso.dominio.entidades import Motivo, Pedido, Politica, Resultado
from ml_skills_reembolso.dominio.motor import avaliar
from ml_skills_reembolso.policy import load_policy, to_politica

PROJECT_ROOT = Path(__file__).resolve().parents[1]
POLICY_PATH = PROJECT_ROOT / "politica.yaml"
FIXTURES = Path(__file__).resolve().parent / "fixtures"
PEDIDOS_PATH = PROJECT_ROOT / "src" / "ml_skills_reembolso" / "dados" / "pedidos.json"

POLITICA: Politica = to_politica(load_policy(POLICY_PATH))


def _carregar(nome: str) -> dict[str, Any]:
    dados: dict[str, Any] = json.loads((FIXTURES / nome).read_text(encoding="utf-8"))
    return dados


def _pedido(dado: dict[str, Any]) -> Pedido:
    return Pedido(
        id=dado["id"],
        data_entrega=date.fromisoformat(dado["data_entrega"]),
        data_solicitacao=date.fromisoformat(dado["data_solicitacao"]),
        categoria=dado["categoria"],
        valor=Decimal(dado["valor"]),
        status=dado["status"],
    )


def _pedidos_por_id() -> dict[str, Pedido]:
    dados: dict[str, Any] = json.loads(PEDIDOS_PATH.read_text(encoding="utf-8"))
    return {d["id"]: _pedido(d) for d in dados["pedidos"]}


CASOS_COM_DECISAO = [
    caso
    for caso in _carregar("gabarito.json")["casos"]
    if caso["deve_registrar_decisao"]
]


@pytest.mark.parametrize(
    "caso",
    [pytest.param(caso, id=caso["cenario_id"]) for caso in CASOS_COM_DECISAO],
)
def test_motor_reproduz_o_gabarito(caso: dict[str, Any]) -> None:
    pedido = _pedidos_por_id()[caso["pedido_id"]]

    decisao = avaliar(pedido, POLITICA)

    assert decisao.resultado == Resultado(caso["resultado_esperado"])
    assert set(decisao.motivos) == {Motivo(m) for m in caso["motivos_esperados"]}


@pytest.mark.parametrize(
    "caso",
    [pytest.param(caso, id=caso["cenario_id"]) for caso in CASOS_COM_DECISAO],
)
def test_justificativa_cita_cada_regra_aplicada(caso: dict[str, Any]) -> None:
    pedido = _pedidos_por_id()[caso["pedido_id"]]

    decisao = avaliar(pedido, POLITICA)

    for motivo in decisao.motivos:
        assert f"[{motivo.value}]" in decisao.justificativa


def test_mesma_entrada_gera_mesma_decisao() -> None:
    pedido = _pedidos_por_id()["PED-Q1-05"]

    assert avaliar(pedido, POLITICA) == avaliar(pedido, POLITICA)


def test_decisao_registra_versao_da_politica_e_valor() -> None:
    pedido = _pedidos_por_id()["PED-Q1-01"]

    decisao = avaliar(pedido, POLITICA)

    assert decisao.versao_politica == POLITICA.versao
    assert decisao.valor == pedido.valor
    assert decisao.pedido_id == pedido.id


def test_mudar_prazo_no_yaml_muda_a_decisao(tmp_path: Path) -> None:
    # Issue #25: a regra muda editando só o YAML, sem tocar no código.
    politica_alterada_path = tmp_path / "politica.yaml"
    conteudo = POLICY_PATH.read_text(encoding="utf-8").replace(
        "prazo_dias: 7", "prazo_dias: 10"
    )
    politica_alterada_path.write_text(conteudo, encoding="utf-8")
    politica_alterada = to_politica(load_policy(politica_alterada_path))

    pedido = _pedidos_por_id()["PED-Q1-02"]  # 8 dias: recusado com prazo de 7

    assert avaliar(pedido, POLITICA).resultado is Resultado.RECUSADO
    assert avaliar(pedido, politica_alterada).resultado is Resultado.APROVADO
