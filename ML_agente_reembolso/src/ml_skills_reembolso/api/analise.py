"""Análise de um pedido para a API: motor como referência, modelo como segunda opinião.

Não grava nada. Quem registra é o cliente, em POST /reembolsos, depois de ler a
análise. Se o modelo não estiver disponível, a análise sai só com o motor.
"""

from ml_skills_reembolso.agente.portas import PropostaModelo
from ml_skills_reembolso.api.schemas import AnaliseOut, ModeloInfo
from ml_skills_reembolso.dominio.entidades import Decisao, Pedido, Politica
from ml_skills_reembolso.dominio.erros import ErroAssistente
from ml_skills_reembolso.dominio.motor import avaliar


def _concordam(referencia: Decisao, proposta: Decisao) -> bool:
    # Mesma regra do AgenteReembolso: a justificativa não entra na comparação.
    return referencia.resultado == proposta.resultado and set(
        referencia.motivos
    ) == set(proposta.motivos)


def _resumo(decisao: Decisao) -> str:
    motivos = ", ".join(m.value for m in decisao.motivos) or "nenhum"
    return f"{decisao.resultado.value} (motivos: {motivos})"


def _montar(referencia: Decisao, confirmacao: str, modelo: ModeloInfo) -> AnaliseOut:
    return AnaliseOut.model_validate(
        {
            "pedido_id": referencia.pedido_id,
            "resultado": referencia.resultado.value,
            "motivos": [m.value for m in referencia.motivos],
            "justificativa": referencia.justificativa,
            "versao_politica": referencia.versao_politica,
            "confirmacao": confirmacao,
            "modelo": modelo.model_dump(),
        }
    )


def analisar(
    pedido: Pedido,
    politica: Politica,
    modelo: PropostaModelo | None,
) -> AnaliseOut:
    referencia = avaliar(pedido, politica)

    if modelo is None:
        return _montar(
            referencia,
            "somente_motor",
            ModeloInfo(
                usado=False,
                concorda=None,
                proposta=None,
                detalhe="Modelo não configurado: decisão só do motor.",
            ),
        )

    try:
        proposta = modelo.propor(pedido)
    except ErroAssistente as exc:
        return _montar(
            referencia,
            "somente_motor",
            ModeloInfo(
                usado=False,
                concorda=None,
                proposta=None,
                detalhe=f"Modelo indisponível: {exc}",
            ),
        )

    concordam = _concordam(referencia, proposta)
    return _montar(
        referencia,
        "confirmada" if concordam else "divergente",
        ModeloInfo(
            usado=True,
            concorda=concordam,
            proposta=_resumo(proposta),
            detalhe=None,
        ),
    )
