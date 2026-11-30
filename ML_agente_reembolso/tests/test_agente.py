"""Testes do AgenteReembolso com repositório fake (M4).

O motor é real; só o repositório é substituído, sem mock de framework (RNF03).
"""

from datetime import date
from decimal import Decimal

import pytest

from ml_skills_reembolso.agente.agente import AgenteReembolso
from ml_skills_reembolso.dominio.entidades import Decisao, Pedido, Politica, Resultado
from ml_skills_reembolso.dominio.erros import (
    ApiIndisponivel,
    PedidoInexistente,
)

POLITICA = Politica(
    versao="0.1.0",
    prazo_dias=7,
    categorias={"eletronicos": Decimal("2500.00")},
    valor_maximo_reembolsavel=Decimal("15000.00"),
)


class RepositorioFake:
    def __init__(self, pedidos: list[Pedido], falha_ao_registrar: bool = False) -> None:
        self._pedidos = {p.id: p for p in pedidos}
        self._falha_ao_registrar = falha_ao_registrar
        self.registrados: list[Decisao] = []

    def buscar(self, pedido_id: str) -> Pedido:
        if pedido_id not in self._pedidos:
            raise PedidoInexistente(pedido_id)
        return self._pedidos[pedido_id]

    def registrar(self, decisao: Decisao) -> None:
        if self._falha_ao_registrar:
            raise ApiIndisponivel("falha simulada")
        self.registrados.append(decisao)


class RepositorioQueFalhaAoBuscar:
    def buscar(self, pedido_id: str) -> Pedido:
        raise ApiIndisponivel("tempo limite simulado")

    def registrar(self, decisao: Decisao) -> None:
        raise AssertionError("não deve registrar quando a consulta falha")


def _pedido(**campos: object) -> Pedido:
    base: dict[str, object] = {
        "id": "PED-1",
        "data_entrega": date(2026, 1, 10),
        "data_solicitacao": date(2026, 1, 15),
        "categoria": "eletronicos",
        "valor": Decimal("1000.00"),
        "status": "entregue",
    }
    base.update(campos)
    return Pedido(**base)  # type: ignore[arg-type]


def test_pedido_valido_e_aprovado_e_registrado() -> None:
    repo = RepositorioFake([_pedido()])

    decisao = AgenteReembolso(repo, POLITICA).processar("PED-1")

    assert decisao.resultado is Resultado.APROVADO
    assert repo.registrados == [decisao]


def test_decisao_recusada_tambem_e_registrada() -> None:
    repo = RepositorioFake([_pedido(data_solicitacao=date(2026, 2, 1))])

    decisao = AgenteReembolso(repo, POLITICA).processar("PED-1")

    assert decisao.resultado is Resultado.RECUSADO
    assert repo.registrados == [decisao]


def test_pedido_inexistente_propaga_erro_e_nao_registra() -> None:
    repo = RepositorioFake([])

    with pytest.raises(PedidoInexistente):
        AgenteReembolso(repo, POLITICA).processar("PED-NAO-EXISTE")

    assert repo.registrados == []


def test_falha_na_consulta_interrompe_o_fluxo() -> None:
    agente = AgenteReembolso(RepositorioQueFalhaAoBuscar(), POLITICA)

    with pytest.raises(ApiIndisponivel):
        agente.processar("PED-1")


def test_falha_no_registro_propaga_erro() -> None:
    repo = RepositorioFake([_pedido()], falha_ao_registrar=True)

    with pytest.raises(ApiIndisponivel):
        AgenteReembolso(repo, POLITICA).processar("PED-1")


def test_mesmo_pedido_gera_mesma_decisao() -> None:
    repo = RepositorioFake([_pedido(valor=Decimal("2500.01"))])
    agente = AgenteReembolso(repo, POLITICA)

    primeira = agente.processar("PED-1")
    segunda = agente.processar("PED-1")

    assert primeira == segunda
    assert primeira.resultado is Resultado.REVISAO_HUMANA
