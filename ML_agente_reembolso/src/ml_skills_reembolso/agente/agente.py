"""Fachada do fluxo do agente: consulta, avalia e registra (M4).

Qualquer erro na consulta ou na avaliação interrompe o fluxo antes do registro
(RNF07). Os erros não são capturados aqui: quem chama decide o que fazer.
"""

from ml_skills_reembolso.agente.portas import PedidoRepositorio
from ml_skills_reembolso.dominio.entidades import Decisao, Politica
from ml_skills_reembolso.dominio.motor import avaliar


class AgenteReembolso:
    def __init__(self, repositorio: PedidoRepositorio, politica: Politica) -> None:
        self._repositorio = repositorio
        self._politica = politica

    def processar(self, pedido_id: str) -> Decisao:
        pedido = self._repositorio.buscar(pedido_id)
        decisao = avaliar(pedido, self._politica)
        self._repositorio.registrar(decisao)
        return decisao
