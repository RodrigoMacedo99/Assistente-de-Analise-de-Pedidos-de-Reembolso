"""Testes do AgenteReembolso com modelo: comparação com o motor (M5).

O motor é a referência. Se o modelo propõe outra decisão, nada é registrado.
"""

from datetime import date
from decimal import Decimal

import pytest

from ml_skills_reembolso.agente.agente import AgenteReembolso
from ml_skills_reembolso.dominio.entidades import (
    Decisao,
    Motivo,
    Pedido,
    Politica,
    Resultado,
)
from ml_skills_reembolso.dominio.erros import (
    ApiIndisponivel,
    DivergenciaModelo,
    ErroModelo,
)

POLITICA = Politica(
    versao="0.1.0",
    prazo_dias=7,
    categorias={"eletronicos": Decimal("2500.00")},
    valor_maximo_reembolsavel=Decimal("15000.00"),
)


class RepositorioFake:
    def __init__(self, pedidos: list[Pedido]) -> None:
        self._pedidos = {p.id: p for p in pedidos}
        self.registrados: list[Decisao] = []

    def buscar(self, pedido_id: str) -> Pedido:
        return self._pedidos[pedido_id]

    def registrar(self, decisao: Decisao) -> None:
        self.registrados.append(decisao)


class ModeloFake:
    def __init__(
        self, proposta: Decisao | None = None, erro: Exception | None = None
    ) -> None:
        self._proposta = proposta
        self._erro = erro
        self.chamadas: list[Pedido] = []

    def propor(self, pedido: Pedido) -> Decisao:
        self.chamadas.append(pedido)
        if self._erro is not None:
            raise self._erro
        assert self._proposta is not None
        return self._proposta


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


def _proposta(
    resultado: Resultado,
    motivos: tuple[Motivo, ...] = (),
    justificativa: str = "proposta do modelo",
) -> Decisao:
    return Decisao(
        pedido_id="PED-1",
        resultado=resultado,
        valor=Decimal("1000.00"),
        motivos=motivos,
        versao_politica="0.1.0",
        justificativa=justificativa,
    )


def test_sem_modelo_registra_a_decisao_do_motor() -> None:
    repo = RepositorioFake([_pedido()])

    decisao = AgenteReembolso(repo, POLITICA).processar("PED-1")

    assert decisao.resultado is Resultado.APROVADO
    assert repo.registrados == [decisao]


def test_modelo_concorda_registra_e_devolve_decisao_do_motor() -> None:
    repo = RepositorioFake([_pedido()])
    modelo = ModeloFake(_proposta(Resultado.APROVADO))

    decisao = AgenteReembolso(repo, POLITICA, modelo).processar("PED-1")

    assert modelo.chamadas == [repo.buscar("PED-1")]
    assert repo.registrados == [decisao]


def test_justificativa_diferente_nao_conta_como_divergencia() -> None:
    repo = RepositorioFake([_pedido()])
    modelo = ModeloFake(_proposta(Resultado.APROVADO, justificativa="outra redação"))

    AgenteReembolso(repo, POLITICA, modelo).processar("PED-1")

    assert len(repo.registrados) == 1


def test_resultado_divergente_levanta_divergencia_e_nao_registra() -> None:
    repo = RepositorioFake([_pedido()])
    modelo = ModeloFake(_proposta(Resultado.RECUSADO, (Motivo.PRAZO,)))

    with pytest.raises(DivergenciaModelo) as info:
        AgenteReembolso(repo, POLITICA, modelo).processar("PED-1")

    assert repo.registrados == []
    assert info.value.referencia.resultado is Resultado.APROVADO
    assert info.value.proposta.resultado is Resultado.RECUSADO


def test_mesmo_resultado_com_motivos_diferentes_levanta_divergencia() -> None:
    repo = RepositorioFake([_pedido(data_solicitacao=date(2026, 2, 1))])
    modelo = ModeloFake(_proposta(Resultado.RECUSADO, (Motivo.CATEGORIA,)))

    with pytest.raises(DivergenciaModelo):
        AgenteReembolso(repo, POLITICA, modelo).processar("PED-1")

    assert repo.registrados == []


def test_falha_do_modelo_propaga_e_nao_registra() -> None:
    repo = RepositorioFake([_pedido()])
    modelo = ModeloFake(erro=ErroModelo("cota esgotada"))

    with pytest.raises(ErroModelo):
        AgenteReembolso(repo, POLITICA, modelo).processar("PED-1")

    assert repo.registrados == []


def test_falha_no_registro_depois_de_concordancia_propaga_erro() -> None:
    class RepositorioQueFalha(RepositorioFake):
        def registrar(self, decisao: Decisao) -> None:
            raise ApiIndisponivel("falha simulada")

    repo = RepositorioQueFalha([_pedido()])
    modelo = ModeloFake(_proposta(Resultado.APROVADO))

    with pytest.raises(ApiIndisponivel):
        AgenteReembolso(repo, POLITICA, modelo).processar("PED-1")
