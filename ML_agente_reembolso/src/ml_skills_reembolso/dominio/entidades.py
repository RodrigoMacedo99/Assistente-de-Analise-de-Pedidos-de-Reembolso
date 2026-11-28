"""Entidades do domínio: valores imutáveis, sem bibliotecas externas (ADR-T03)."""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import StrEnum

STATUS_REEMBOLSADO = "reembolsado"


class Resultado(StrEnum):
    APROVADO = "aprovado"
    RECUSADO = "recusado"
    REVISAO_HUMANA = "revisao_humana"


class Motivo(StrEnum):
    PRAZO = "prazo"
    CATEGORIA = "categoria"
    VALOR = "valor"
    DUPLICADO = "duplicado"
    ACIMA_TETO_APROVACAO_AUTOMATICA = "acima_teto_aprovacao_automatica"


@dataclass(frozen=True)
class Pedido:
    id: str
    data_entrega: date
    data_solicitacao: date
    categoria: str
    valor: Decimal
    status: str


@dataclass(frozen=True)
class Politica:
    versao: str
    prazo_dias: int
    categorias: Mapping[str, Decimal]  # categoria elegível -> teto de aprovação
    valor_maximo_reembolsavel: Decimal


@dataclass(frozen=True)
class Decisao:
    pedido_id: str
    resultado: Resultado
    valor: Decimal
    motivos: tuple[Motivo, ...]
    versao_politica: str
    justificativa: str
