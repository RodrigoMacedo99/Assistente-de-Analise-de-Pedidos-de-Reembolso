"""Portas do agente: contratos que ele usa para falar com o mundo externo."""

from typing import Protocol

from ml_skills_reembolso.dominio.entidades import Decisao, Pedido


class PedidoRepositorio(Protocol):
    """Consulta pedidos e registra decisões. Pode ser a API HTTP ou um fake."""

    def buscar(self, pedido_id: str) -> Pedido: ...

    def registrar(self, decisao: Decisao) -> None: ...


class PropostaModelo(Protocol):
    """Proposta de decisão de um modelo. A referência continua sendo o motor."""

    def propor(self, pedido: Pedido) -> Decisao: ...
