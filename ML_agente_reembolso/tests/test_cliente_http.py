"""Testes do ClienteApiHttp com transporte simulado (M4).

Cobrem cada falha possível da API: pedido inexistente, duplicidade, indisponibilidade,
tempo limite e resposta fora do contrato.
"""

from collections.abc import Callable
from datetime import date
from decimal import Decimal

import httpx
import pytest

from ml_skills_reembolso.dados.cliente_http import ClienteApiHttp
from ml_skills_reembolso.dominio.entidades import Decisao, Motivo, Resultado
from ml_skills_reembolso.dominio.erros import (
    ApiIndisponivel,
    PedidoInexistente,
    ReembolsoDuplicado,
    RespostaInvalida,
)

Handler = Callable[[httpx.Request], httpx.Response]

PEDIDO_JSON: dict[str, object] = {
    "id": "PED-1",
    "data_entrega": "2026-01-10",
    "categoria": "eletronicos",
    "valor": "1000.00",
    "status": "entregue",
    "data_solicitacao": "2026-01-15",
}


def _cliente(handler: Handler) -> ClienteApiHttp:
    transporte = httpx.MockTransport(handler)
    http = httpx.Client(base_url="http://api.teste", transport=transporte)
    return ClienteApiHttp("http://api.teste", cliente=http)


def _decisao() -> Decisao:
    return Decisao(
        pedido_id="PED-1",
        resultado=Resultado.RECUSADO,
        valor=Decimal("1000.00"),
        motivos=(Motivo.PRAZO,),
        versao_politica="0.1.0",
        justificativa="Recusado (política 0.1.0): [prazo] ...",
    )


def _reembolso_json() -> dict[str, object]:
    return {
        "pedido_id": "PED-1",
        "resultado": "recusado",
        "valor": "1000.00",
        "motivos": ["prazo"],
        "versao_politica": "0.1.0",
    }


def test_buscar_devolve_pedido_de_dominio() -> None:
    cliente = _cliente(lambda req: httpx.Response(200, json=PEDIDO_JSON))

    pedido = cliente.buscar("PED-1")

    assert pedido.id == "PED-1"
    assert pedido.valor == Decimal("1000.00")
    assert pedido.data_solicitacao == date(2026, 1, 15)


def test_buscar_pedido_inexistente_levanta_erro_de_dominio() -> None:
    cliente = _cliente(lambda req: httpx.Response(404, json={"detail": "x"}))

    with pytest.raises(PedidoInexistente):
        cliente.buscar("PED-X")


def test_buscar_com_erro_5xx_levanta_api_indisponivel() -> None:
    cliente = _cliente(lambda req: httpx.Response(503))

    with pytest.raises(ApiIndisponivel):
        cliente.buscar("PED-1")


def test_buscar_com_tempo_limite_levanta_api_indisponivel() -> None:
    def expirar(req: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("tempo esgotado", request=req)

    with pytest.raises(ApiIndisponivel):
        _cliente(expirar).buscar("PED-1")


def test_buscar_com_api_fora_do_ar_levanta_api_indisponivel() -> None:
    def recusar(req: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("conexão recusada", request=req)

    with pytest.raises(ApiIndisponivel):
        _cliente(recusar).buscar("PED-1")


def test_buscar_com_corpo_fora_do_contrato_levanta_resposta_invalida() -> None:
    cliente = _cliente(
        lambda req: httpx.Response(200, json={**PEDIDO_JSON, "valor": 1000.0})
    )

    with pytest.raises(RespostaInvalida):
        cliente.buscar("PED-1")


def test_buscar_com_corpo_nao_json_levanta_resposta_invalida() -> None:
    cliente = _cliente(lambda req: httpx.Response(200, text="<html>"))

    with pytest.raises(RespostaInvalida):
        cliente.buscar("PED-1")


def test_registrar_envia_payload_do_contrato() -> None:
    enviados: list[bytes] = []

    def capturar(req: httpx.Request) -> httpx.Response:
        enviados.append(req.content)
        assert req.url.path == "/reembolsos"
        return httpx.Response(201, json=_reembolso_json())

    _cliente(capturar).registrar(_decisao())

    assert len(enviados) == 1
    assert b'"valor":"1000.00"' in enviados[0].replace(b" ", b"")


def test_registrar_duplicado_levanta_reembolso_duplicado() -> None:
    cliente = _cliente(lambda req: httpx.Response(409, json={"detail": "x"}))

    with pytest.raises(ReembolsoDuplicado):
        cliente.registrar(_decisao())


def test_registrar_pedido_inexistente_levanta_erro_de_dominio() -> None:
    cliente = _cliente(lambda req: httpx.Response(404, json={"detail": "x"}))

    with pytest.raises(PedidoInexistente):
        cliente.registrar(_decisao())


def test_registrar_com_resposta_fora_do_contrato_levanta_resposta_invalida() -> None:
    cliente = _cliente(lambda req: httpx.Response(201, json={"ok": True}))

    with pytest.raises(RespostaInvalida):
        cliente.registrar(_decisao())


def test_buscar_com_status_inesperado_levanta_resposta_invalida() -> None:
    # 400 não é 404 (inexistente) nem 5xx (indisponível): é fora do contrato.
    cliente = _cliente(lambda req: httpx.Response(400, json={"detail": "x"}))

    with pytest.raises(RespostaInvalida):
        cliente.buscar("PED-1")


def test_fechar_encerra_o_cliente_http_injetado() -> None:
    http = httpx.Client(
        base_url="http://api.teste",
        transport=httpx.MockTransport(lambda req: httpx.Response(200)),
    )
    cliente = ClienteApiHttp("http://api.teste", cliente=http)

    cliente.fechar()

    assert http.is_closed
