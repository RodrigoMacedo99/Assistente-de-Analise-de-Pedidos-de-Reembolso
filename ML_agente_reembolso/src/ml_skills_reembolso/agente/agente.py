"""Fachada do fluxo do agente (M4, com comparação do modelo no M5).

Fluxo: consulta, avalia com o motor, confere com o modelo (se houver) e registra.
O motor é a referência. Se o modelo propõe outra coisa, nada é registrado
(DivergenciaModelo). Qualquer erro interrompe o fluxo antes do registro (RNF07).
"""

from ml_skills_reembolso.agente.portas import PedidoRepositorio, PropostaModelo
from ml_skills_reembolso.dominio.entidades import Decisao, Politica
from ml_skills_reembolso.dominio.erros import DivergenciaModelo
from ml_skills_reembolso.dominio.motor import avaliar


def _concordam(referencia: Decisao, proposta: Decisao) -> bool:
    # A justificativa é texto livre e não entra na comparação.
    return referencia.resultado == proposta.resultado and set(
        referencia.motivos
    ) == set(proposta.motivos)


class AgenteReembolso:
    def __init__(
        self,
        repositorio: PedidoRepositorio,
        politica: Politica,
        modelo: PropostaModelo | None = None,
    ) -> None:
        self._repositorio = repositorio
        self._politica = politica
        self._modelo = modelo

    def processar(self, pedido_id: str) -> Decisao:
        pedido = self._repositorio.buscar(pedido_id)
        referencia = avaliar(pedido, self._politica)

        if self._modelo is not None:
            proposta = self._modelo.propor(pedido)
            if not _concordam(referencia, proposta):
                raise DivergenciaModelo(referencia, proposta)

        self._repositorio.registrar(referencia)
        return referencia
