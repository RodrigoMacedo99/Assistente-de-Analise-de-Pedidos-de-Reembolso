"""API mock de reembolsos em FastAPI (ADR-T02, ADR-T04).

Os erros são previsíveis: 404 para pedido inexistente e 409 para reembolso duplicado.
A análise (POST /pedidos/{id}/analise) roda o motor e, se houver modelo, pede a
opinião do Gemini. Ela não registra nada. A documentação interativa em /docs é o
contrato visível da API.
"""

from pathlib import Path

from fastapi import FastAPI, HTTPException

from ml_skills_reembolso.agente.gemini import criar_agente_gemini
from ml_skills_reembolso.agente.portas import PropostaModelo
from ml_skills_reembolso.api.analise import analisar
from ml_skills_reembolso.api.armazenamento import (
    Armazenamento,
    PedidoInexistente,
    ReembolsoDuplicado,
)
from ml_skills_reembolso.api.schemas import (
    AnaliseOut,
    PedidoOut,
    ReembolsoIn,
    ReembolsoOut,
)
from ml_skills_reembolso.dados.tradutor import para_pedido
from ml_skills_reembolso.dominio.entidades import Politica
from ml_skills_reembolso.dominio.erros import ConfiguracaoAusente
from ml_skills_reembolso.policy import load_policy, to_politica

POLITICA_PATH = Path(__file__).resolve().parents[3] / "politica.yaml"


def _modelo_padrao(versao: str) -> PropostaModelo | None:
    """Gemini, se houver GOOGLE_API_KEY no .env. Sem chave, a análise usa só o motor."""
    try:
        return criar_agente_gemini(versao)
    except ConfiguracaoAusente:
        return None


def create_app(
    armazenamento: Armazenamento | None = None,
    politica: Politica | None = None,
    modelo: PropostaModelo | None = None,
    usar_gemini: bool = False,
) -> FastAPI:
    store = armazenamento if armazenamento is not None else Armazenamento.carregar()
    regras = (
        politica if politica is not None else to_politica(load_policy(POLITICA_PATH))
    )
    if modelo is None and usar_gemini:
        modelo = _modelo_padrao(regras.versao)

    app = FastAPI(title="API mock de reembolsos", version="0.1.0")

    @app.get("/pedidos/{pedido_id}", response_model=PedidoOut)
    def consultar_pedido(pedido_id: str) -> PedidoOut:
        pedido = store.buscar(pedido_id)
        if pedido is None:
            raise HTTPException(
                status_code=404,
                detail=f"Pedido {pedido_id} não encontrado",
            )
        return pedido

    @app.post("/pedidos/{pedido_id}/analise", response_model=AnaliseOut)
    def analisar_pedido(pedido_id: str) -> AnaliseOut:
        dto = store.buscar(pedido_id)
        if dto is None:
            raise HTTPException(
                status_code=404,
                detail=f"Pedido {pedido_id} não encontrado",
            )
        return analisar(para_pedido(dto), regras, modelo)

    @app.post("/reembolsos", response_model=ReembolsoOut, status_code=201)
    def criar_reembolso(dto: ReembolsoIn) -> ReembolsoOut:
        try:
            return store.registrar(dto)
        except PedidoInexistente as exc:
            raise HTTPException(
                status_code=404,
                detail=f"Pedido {exc} não encontrado",
            ) from exc
        except ReembolsoDuplicado as exc:
            raise HTTPException(
                status_code=409,
                detail=f"Pedido {exc} já foi reembolsado",
            ) from exc

    return app


app = create_app(usar_gemini=True)
