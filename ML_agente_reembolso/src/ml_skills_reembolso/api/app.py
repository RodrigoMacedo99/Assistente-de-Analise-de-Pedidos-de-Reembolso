"""API mock de reembolsos em FastAPI (ADR-T02, ADR-T04).

Os erros são previsíveis: 404 para pedido inexistente e 409 para reembolso duplicado.
A documentação interativa em /docs é o contrato visível da API.
"""

from fastapi import FastAPI, HTTPException

from ml_skills_reembolso.api.armazenamento import (
    Armazenamento,
    PedidoInexistente,
    ReembolsoDuplicado,
)
from ml_skills_reembolso.api.schemas import PedidoOut, ReembolsoIn, ReembolsoOut


def create_app(armazenamento: Armazenamento | None = None) -> FastAPI:
    store = armazenamento if armazenamento is not None else Armazenamento.carregar()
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


app = create_app()
