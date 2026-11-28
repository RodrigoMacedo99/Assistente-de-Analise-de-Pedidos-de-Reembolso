"""Armazenamento em memória: pedidos fixos e reembolsos registrados (RF13)."""

import json
from pathlib import Path

from ml_skills_reembolso.api.schemas import PedidoOut, ReembolsoIn, ReembolsoOut

PEDIDOS_PATH = Path(__file__).resolve().parents[1] / "dados" / "pedidos.json"
STATUS_REEMBOLSADO = "reembolsado"


class PedidoInexistente(LookupError):
    """Nenhum pedido com o identificador informado (RF02)."""


class ReembolsoDuplicado(ValueError):
    """O pedido já foi reembolsado, antes ou nesta execução (RF03)."""


class Armazenamento:
    def __init__(self, pedidos: list[PedidoOut]) -> None:
        self._pedidos: dict[str, PedidoOut] = {p.id: p for p in pedidos}
        self._reembolsos: dict[str, ReembolsoOut] = {}

    @classmethod
    def carregar(cls, caminho: Path = PEDIDOS_PATH) -> "Armazenamento":
        dados: dict[str, list[dict[str, object]]] = json.loads(
            caminho.read_text(encoding="utf-8")
        )
        return cls([PedidoOut.model_validate(p) for p in dados["pedidos"]])

    def buscar(self, pedido_id: str) -> PedidoOut | None:
        return self._pedidos.get(pedido_id)

    def registrar(self, dto: ReembolsoIn) -> ReembolsoOut:
        pedido = self._pedidos.get(dto.pedido_id)
        if pedido is None:
            raise PedidoInexistente(dto.pedido_id)
        if pedido.status == STATUS_REEMBOLSADO or dto.pedido_id in self._reembolsos:
            raise ReembolsoDuplicado(dto.pedido_id)

        registro = ReembolsoOut.model_validate(dto.model_dump())
        self._reembolsos[dto.pedido_id] = registro
        return registro
