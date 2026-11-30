"""Hierarquia de exceções do projeto (RNF07).

Cada falha tem nome próprio. O agente nunca decide com dado parcial: se uma
dessas exceções é lançada, nada é registrado.
"""

from ml_skills_reembolso.dominio.entidades import Decisao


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


class ConfiguracaoAusente(ErroAssistente):
    """Uma configuração obrigatória não existe, como a chave da API do Gemini."""


class ErroModelo(ErroAssistente):
    """O modelo falhou, ou devolveu algo fora da saída estruturada esperada."""


class DivergenciaModelo(ErroAssistente):
    """O modelo propôs decisão diferente da referência do motor. Nada é registrado."""

    def __init__(self, referencia: Decisao, proposta: Decisao) -> None:
        self.referencia = referencia
        self.proposta = proposta
        super().__init__(
            f"Pedido {referencia.pedido_id}: motor decidiu "
            f"{referencia.resultado.value} {[m.value for m in referencia.motivos]}, "
            f"modelo propôs {proposta.resultado.value} "
            f"{[m.value for m in proposta.motivos]}"
        )
