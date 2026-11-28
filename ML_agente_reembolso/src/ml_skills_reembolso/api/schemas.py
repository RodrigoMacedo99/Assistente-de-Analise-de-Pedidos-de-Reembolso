"""Contrato da API mock (ADR-T03): modelos Pydantic na borda.

Valores monetários trafegam como texto decimal com duas casas, nunca como float.
"""

from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, StringConstraints

DinheiroTexto = Annotated[str, StringConstraints(pattern=r"^\d+\.\d{2}$")]
ResultadoTexto = Literal["aprovado", "recusado", "revisao_humana"]
MotivoTexto = Literal[
    "prazo",
    "categoria",
    "valor",
    "duplicado",
    "acima_teto_aprovacao_automatica",
]


class _Contrato(BaseModel):
    model_config = ConfigDict(extra="forbid")


class PedidoOut(_Contrato):
    id: str
    data_entrega: date
    categoria: str
    valor: DinheiroTexto
    status: str
    data_solicitacao: date


class ReembolsoIn(_Contrato):
    pedido_id: str
    resultado: ResultadoTexto
    valor: DinheiroTexto
    motivos: list[MotivoTexto]
    versao_politica: Annotated[str, StringConstraints(min_length=1)]


class ReembolsoOut(ReembolsoIn):
    """Reembolso registrado (RF10)."""
