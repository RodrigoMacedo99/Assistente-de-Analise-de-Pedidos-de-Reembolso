"""Tradução entre o contrato Pydantic da API e as entidades do domínio (ADR-T03).

Pydantic fica na borda; dentro do domínio só existem dataclasses e Decimal.
"""

from decimal import Decimal

from ml_skills_reembolso.api.schemas import PedidoOut, ReembolsoIn
from ml_skills_reembolso.dominio.entidades import Decisao, Pedido


def para_pedido(dto: PedidoOut) -> Pedido:
    return Pedido(
        id=dto.id,
        data_entrega=dto.data_entrega,
        data_solicitacao=dto.data_solicitacao,
        categoria=dto.categoria,
        valor=Decimal(dto.valor),
        status=dto.status,
    )


def para_dto(decisao: Decisao) -> ReembolsoIn:
    # model_validate em vez do construtor: o contrato usa Literal, e o valor
    # vindo de StrEnum é str para o mypy. A validação garante o formato.
    return ReembolsoIn.model_validate(
        {
            "pedido_id": decisao.pedido_id,
            "resultado": decisao.resultado.value,
            "valor": f"{decisao.valor:.2f}",
            "motivos": [motivo.value for motivo in decisao.motivos],
            "versao_politica": decisao.versao_politica,
        }
    )
