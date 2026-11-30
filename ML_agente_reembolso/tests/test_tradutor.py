"""Testes do tradutor entre Pydantic e domínio (M4, ADR-T03)."""

from datetime import date
from decimal import Decimal

from ml_skills_reembolso.api.schemas import PedidoOut
from ml_skills_reembolso.dados.tradutor import para_dto, para_pedido
from ml_skills_reembolso.dominio.entidades import Decisao, Motivo, Resultado


def _pedido_out() -> PedidoOut:
    return PedidoOut(
        id="PED-1",
        data_entrega=date(2026, 1, 10),
        categoria="eletronicos",
        valor="1000.50",
        status="entregue",
        data_solicitacao=date(2026, 1, 15),
    )


def test_para_pedido_converte_valor_texto_em_decimal() -> None:
    pedido = para_pedido(_pedido_out())

    assert pedido.valor == Decimal("1000.50")
    assert isinstance(pedido.valor, Decimal)
    assert pedido.data_entrega == date(2026, 1, 10)
    assert pedido.status == "entregue"


def test_para_dto_formata_valor_com_duas_casas() -> None:
    decisao = Decisao(
        pedido_id="PED-1",
        resultado=Resultado.APROVADO,
        valor=Decimal("1000"),
        motivos=(),
        versao_politica="0.1.0",
        justificativa="Aprovado.",
    )

    dto = para_dto(decisao)

    assert dto.valor == "1000.00"
    assert dto.resultado == "aprovado"
    assert dto.motivos == []


def test_para_dto_mantem_motivos_na_ordem() -> None:
    decisao = Decisao(
        pedido_id="PED-1",
        resultado=Resultado.RECUSADO,
        valor=Decimal("2500.01"),
        motivos=(Motivo.PRAZO, Motivo.CATEGORIA),
        versao_politica="0.1.0",
        justificativa="Recusado.",
    )

    assert para_dto(decisao).motivos == ["prazo", "categoria"]
