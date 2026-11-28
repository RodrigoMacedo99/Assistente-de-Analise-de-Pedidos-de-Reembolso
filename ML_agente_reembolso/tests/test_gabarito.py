"""Valida os arquivos de exemplo (M1): cada pedido tem decisão esperada documentada.

Estes testes não avaliam as regras (isso é do motor, M2). Eles garantem que o
gabarito cobre os 10 cenários do Quadro 1 e que referencia pedidos existentes.
"""

import json
from pathlib import Path
from typing import Any

FIXTURES = Path(__file__).resolve().parent / "fixtures"
PEDIDOS_PATH = (
    Path(__file__).resolve().parents[1]
    / "src"
    / "ml_skills_reembolso"
    / "dados"
    / "pedidos.json"
)

RESULTADOS_VALIDOS = {"aprovado", "recusado", "revisao_humana", "erro"}
MOTIVOS_VALIDOS = {
    "prazo",
    "categoria",
    "valor",
    "duplicado",
    "acima_teto_aprovacao_automatica",
    "pedido_inexistente",
}
CENARIOS_QUADRO_1 = {f"Q1-{i:02d}" for i in range(1, 11)}


def _carregar(nome: str) -> dict[str, Any]:
    dados: dict[str, Any] = json.loads((FIXTURES / nome).read_text(encoding="utf-8"))
    return dados


def _casos() -> list[dict[str, Any]]:
    casos: list[dict[str, Any]] = _carregar("gabarito.json")["casos"]
    return casos


def _pedidos_por_id() -> dict[str, dict[str, Any]]:
    dados: dict[str, Any] = json.loads(PEDIDOS_PATH.read_text(encoding="utf-8"))
    pedidos: list[dict[str, Any]] = dados["pedidos"]
    return {pedido["id"]: pedido for pedido in pedidos}


def test_gabarito_cobre_os_dez_cenarios_do_quadro_1() -> None:
    cenarios = {caso["cenario_id"] for caso in _casos()}

    assert cenarios == CENARIOS_QUADRO_1


def test_cada_caso_tem_resultado_e_motivos_validos() -> None:
    for caso in _casos():
        assert caso["resultado_esperado"] in RESULTADOS_VALIDOS, caso["cenario_id"]
        assert set(caso["motivos_esperados"]) <= MOTIVOS_VALIDOS, caso["cenario_id"]


def test_pedidos_do_gabarito_existem_nos_exemplos() -> None:
    pedidos = _pedidos_por_id()

    for caso in _casos():
        if caso["resultado_esperado"] == "erro":
            assert caso["pedido_id"] not in pedidos, caso["cenario_id"]
        else:
            assert caso["pedido_id"] in pedidos, caso["cenario_id"]


def test_todo_pedido_de_exemplo_tem_decisao_documentada() -> None:
    ids_no_gabarito = {caso["pedido_id"] for caso in _casos()}

    assert set(_pedidos_por_id()) <= ids_no_gabarito


def test_pedido_inexistente_nao_registra_decisao() -> None:
    inexistentes = [c for c in _casos() if c["resultado_esperado"] == "erro"]

    assert inexistentes
    assert all(c["deve_registrar_decisao"] is False for c in inexistentes)
    assert all(c["motivos_esperados"] == ["pedido_inexistente"] for c in inexistentes)


def test_decisao_com_registro_tem_motivo_coerente_com_resultado() -> None:
    for caso in _casos():
        motivos = caso["motivos_esperados"]
        resultado = caso["resultado_esperado"]

        if resultado == "aprovado":
            assert motivos == [], caso["cenario_id"]
        elif resultado == "revisao_humana":
            assert motivos == ["acima_teto_aprovacao_automatica"], caso["cenario_id"]
        elif resultado == "recusado":
            assert motivos, caso["cenario_id"]
