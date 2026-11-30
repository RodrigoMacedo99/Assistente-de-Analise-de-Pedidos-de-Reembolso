"""Hierarquia de exceções do projeto (RNF07).

Cada falha tem nome próprio. O agente nunca decide com dado parcial: se uma
dessas exceções é lançada, nada é registrado.
"""


class ErroAssistente(Exception):
    """Base de todas as falhas conhecidas do assistente."""


class PedidoInexistente(ErroAssistente):
    """Nenhum pedido com o identificador informado (RF02)."""


class ReembolsoDuplicado(ErroAssistente):
    """A API recusou o registro porque o pedido já foi reembolsado (RF03)."""


class ApiIndisponivel(ErroAssistente):
    """A API não respondeu: tempo limite, conexão recusada ou erro 5xx."""


class RespostaInvalida(ErroAssistente):
    """A API respondeu, mas fora do contrato esperado."""
