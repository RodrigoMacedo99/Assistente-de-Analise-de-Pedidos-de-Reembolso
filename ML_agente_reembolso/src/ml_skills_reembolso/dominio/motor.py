"""Motor determinístico: a mesma entrada sempre gera a mesma decisão (RNF01).

Cada regra de recusa é uma função pura. Quando alguma falha, o motivo entra na
lista completa (RF09). O teto de aprovação automática só é conferido se o pedido
não foi recusado: recusa tem prioridade sobre revisão humana (gabarito Q1-04).
"""

from collections.abc import Callable
from decimal import Decimal

from ml_skills_reembolso.dominio.entidades import (
    STATUS_REEMBOLSADO,
    Decisao,
    Motivo,
    Pedido,
    Politica,
    Resultado,
)

RegraDeRecusa = Callable[[Pedido, Politica], bool]


def _fora_do_prazo(pedido: Pedido, politica: Politica) -> bool:
    dias = (pedido.data_solicitacao - pedido.data_entrega).days
    return dias > politica.prazo_dias


def _categoria_nao_elegivel(pedido: Pedido, politica: Politica) -> bool:
    return pedido.categoria not in politica.categorias


def _acima_do_maximo(pedido: Pedido, politica: Politica) -> bool:
    return pedido.valor > politica.valor_maximo_reembolsavel


def _ja_reembolsado(pedido: Pedido, politica: Politica) -> bool:
    return pedido.status == STATUS_REEMBOLSADO


# Ordem fixa: define a ordem dos motivos na decisão e na justificativa.
REGRAS_DE_RECUSA: tuple[tuple[Motivo, RegraDeRecusa], ...] = (
    (Motivo.PRAZO, _fora_do_prazo),
    (Motivo.CATEGORIA, _categoria_nao_elegivel),
    (Motivo.VALOR, _acima_do_maximo),
    (Motivo.DUPLICADO, _ja_reembolsado),
)


def _acima_do_teto(pedido: Pedido, politica: Politica) -> bool:
    teto: Decimal | None = politica.categorias.get(pedido.categoria)
    return teto is not None and pedido.valor > teto


def _explicar(motivo: Motivo, pedido: Pedido, politica: Politica) -> str:
    if motivo is Motivo.PRAZO:
        dias = (pedido.data_solicitacao - pedido.data_entrega).days
        detalhe = (
            f"solicitado {dias} dias após a entrega; "
            f"limite de {politica.prazo_dias} dias corridos"
        )
    elif motivo is Motivo.CATEGORIA:
        detalhe = f"categoria '{pedido.categoria}' não é elegível"
    elif motivo is Motivo.VALOR:
        detalhe = (
            f"R$ {pedido.valor:.2f} acima do máximo reembolsável de "
            f"R$ {politica.valor_maximo_reembolsavel:.2f}"
        )
    elif motivo is Motivo.DUPLICADO:
        detalhe = "o pedido já foi reembolsado"
    else:
        teto = politica.categorias[pedido.categoria]
        detalhe = (
            f"R$ {pedido.valor:.2f} acima do teto de aprovação automática de "
            f"R$ {teto:.2f} para a categoria '{pedido.categoria}'; "
            "vai para revisão humana"
        )
    return f"[{motivo.value}] {detalhe}"


def _justificar(
    resultado: Resultado,
    motivos: tuple[Motivo, ...],
    pedido: Pedido,
    politica: Politica,
) -> str:
    if not motivos:
        return (
            f"Aprovado: todas as regras foram atendidas (política {politica.versao})."
        )
    linhas = "; ".join(_explicar(m, pedido, politica) for m in motivos)
    rotulo = "Recusado" if resultado is Resultado.RECUSADO else "Revisão humana"
    return f"{rotulo} (política {politica.versao}): {linhas}."


def avaliar(pedido: Pedido, politica: Politica) -> Decisao:
    motivos: tuple[Motivo, ...] = tuple(
        motivo for motivo, falhou in REGRAS_DE_RECUSA if falhou(pedido, politica)
    )

    if motivos:
        resultado = Resultado.RECUSADO
    elif _acima_do_teto(pedido, politica):
        motivos = (Motivo.ACIMA_TETO_APROVACAO_AUTOMATICA,)
        resultado = Resultado.REVISAO_HUMANA
    else:
        resultado = Resultado.APROVADO

    return Decisao(
        pedido_id=pedido.id,
        resultado=resultado,
        valor=pedido.valor,
        motivos=motivos,
        versao_politica=politica.versao,
        justificativa=_justificar(resultado, motivos, pedido, politica),
    )
