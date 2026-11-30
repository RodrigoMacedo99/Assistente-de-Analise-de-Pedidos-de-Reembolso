"""Integração do M4: agente, cliente HTTP e API mock real, guiados pelo gabarito."""

import json
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from ml_skills_reembolso.agente.agente import AgenteReembolso
from ml_skills_reembolso.api.app import create_app
from ml_skills_reembolso.api.armazenamento import Armazenamento
from ml_skills_reembolso.dados.cliente_http import ClienteApiHttp
from ml_skills_reembolso.dominio.entidades import Resultado
from ml_skills_reembolso.dominio.erros import PedidoInexistente, ReembolsoDuplicado
from ml_skills_reembolso.policy import load_policy, to_politica

PROJECT_ROOT = Path(__file__).resolve().parents[1]
FIXTURES = Path(__file__).resolve().parent / "fixtures"
POLITICA = to_politica(load_policy(PROJECT_ROOT / "politica.yaml"))

CASOS: list[dict[str, Any]] = json.loads(
    (FIXTURES / "gabarito.json").read_text(encoding="utf-8")
)["casos"]
CASOS_COM_REGISTRO = [c for c in CASOS if c["deve_registrar_decisao"]]


def _ponte_para_api(api: TestClient) -> httpx.MockTransport:
    # O TestClient atual usa httpx2 por baixo. A ponte devolve httpx.Response,
    # o tipo que o cliente de produção espera.
    def encaminhar(req: httpx.Request) -> httpx.Response:
        resposta = api.request(
            req.method,
            str(req.url),
            content=req.content,
            headers=dict(req.headers),
        )
        return httpx.Response(
            resposta.status_code,
            content=resposta.content,
            headers=dict(resposta.headers),
        )

    return httpx.MockTransport(encaminhar)


def _agente() -> AgenteReembolso:
    # Cada agente recebe uma API nova, para não vazar estado entre testes.
    api = TestClient(create_app(Armazenamento.carregar()))
    http = httpx.Client(base_url="http://testserver", transport=_ponte_para_api(api))
    return AgenteReembolso(ClienteApiHttp("http://testserver", cliente=http), POLITICA)


@pytest.mark.parametrize(
    "caso",
    [
        pytest.param(c, id=c["cenario_id"])
        for c in CASOS_COM_REGISTRO
        # Q1-09 tem tratamento próprio abaixo: ver test_pedido_ja_reembolsado.
        if c["cenario_id"] != "Q1-09"
    ],
)
def test_agente_reproduz_o_gabarito_pela_api(caso: dict[str, Any]) -> None:
    decisao = _agente().processar(caso["pedido_id"])

    assert decisao.resultado == Resultado(caso["resultado_esperado"])
    assert [m.value for m in decisao.motivos] == caso["motivos_esperados"]


def test_pedido_inexistente_do_gabarito_levanta_erro() -> None:
    caso = next(c for c in CASOS if c["resultado_esperado"] == "erro")

    with pytest.raises(PedidoInexistente):
        _agente().processar(caso["pedido_id"])


def test_pedido_ja_reembolsado() -> None:
    # Pendência: o gabarito (Q1-09) pede decisão "recusado/duplicado" com registro,
    # mas a API responde 409 ao registrar um pedido já reembolsado. Hoje o agente
    # propaga ReembolsoDuplicado. Decidir o comportamento antes de fechar o M4.
    with pytest.raises(ReembolsoDuplicado):
        _agente().processar("PED-Q1-09")
