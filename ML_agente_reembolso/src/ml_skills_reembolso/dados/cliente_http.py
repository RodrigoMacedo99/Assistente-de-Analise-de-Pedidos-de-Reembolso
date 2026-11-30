"""Cliente HTTP da API de reembolsos (ADR-T04).

Implementa a porta PedidoRepositorio. Trocar a API é trocar a URL base.
Toda falha de transporte, de status ou de contrato vira uma exceção do domínio.
"""

import httpx
from pydantic import ValidationError

from ml_skills_reembolso.api.schemas import PedidoOut, ReembolsoOut
from ml_skills_reembolso.dados.tradutor import para_dto, para_pedido
from ml_skills_reembolso.dominio.entidades import Decisao, Pedido
from ml_skills_reembolso.dominio.erros import (
    ApiIndisponivel,
    PedidoInexistente,
    ReembolsoDuplicado,
    RespostaInvalida,
)

TIMEOUT_PADRAO = 5.0


class ClienteApiHttp:
    def __init__(
        self,
        base_url: str,
        timeout: float = TIMEOUT_PADRAO,
        cliente: httpx.Client | None = None,
    ) -> None:
        # O parâmetro `cliente` permite injetar um httpx.Client já configurado
        # (por exemplo, o cliente de testes do FastAPI).
        self._cliente = (
            cliente
            if cliente is not None
            else httpx.Client(base_url=base_url, timeout=timeout)
        )

    def buscar(self, pedido_id: str) -> Pedido:
        resposta = self._requisitar("GET", f"/pedidos/{pedido_id}")

        if resposta.status_code == 404:
            raise PedidoInexistente(pedido_id)
        self._checar_status(resposta, esperado=200)

        try:
            dto = PedidoOut.model_validate(resposta.json())
        except (ValueError, ValidationError) as exc:
            raise RespostaInvalida(
                f"pedido {pedido_id}: resposta fora do contrato"
            ) from exc
        return para_pedido(dto)

    def registrar(self, decisao: Decisao) -> None:
        payload = para_dto(decisao).model_dump()
        resposta = self._requisitar("POST", "/reembolsos", json=payload)

        if resposta.status_code == 404:
            raise PedidoInexistente(decisao.pedido_id)
        if resposta.status_code == 409:
            raise ReembolsoDuplicado(decisao.pedido_id)
        self._checar_status(resposta, esperado=201)

        try:
            ReembolsoOut.model_validate(resposta.json())
        except (ValueError, ValidationError) as exc:
            raise RespostaInvalida(
                f"reembolso {decisao.pedido_id}: resposta fora do contrato"
            ) from exc

    def fechar(self) -> None:
        self._cliente.close()

    def _requisitar(
        self, metodo: str, caminho: str, **kwargs: object
    ) -> httpx.Response:
        try:
            return self._cliente.request(metodo, caminho, **kwargs)  # type: ignore[arg-type]
        except httpx.HTTPError as exc:
            # Inclui tempo limite e conexão recusada (ambos são HTTPError).
            raise ApiIndisponivel(f"{metodo} {caminho}: {exc}") from exc

    @staticmethod
    def _checar_status(resposta: httpx.Response, esperado: int) -> None:
        if resposta.status_code >= 500:
            raise ApiIndisponivel(
                f"{resposta.request.url}: status {resposta.status_code}"
            )
        if resposta.status_code != esperado:
            raise RespostaInvalida(
                f"{resposta.request.url}: status inesperado {resposta.status_code}"
            )
