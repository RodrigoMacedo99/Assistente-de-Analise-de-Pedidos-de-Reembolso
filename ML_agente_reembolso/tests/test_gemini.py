"""Testes do AgenteGemini com um modelo fake: nenhuma chamada de rede (M5).

O modelo real do LangChain é substituído por um fake que implementa só
with_structured_output, então estes testes rodam na CI sem chave e sem cota.
"""

from collections.abc import Mapping
from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from langchain_core.runnables import Runnable, RunnableLambda

from ml_skills_reembolso.agente.gemini import AgenteGemini, obter_chave_api
from ml_skills_reembolso.dominio.entidades import Motivo, Pedido, Resultado
from ml_skills_reembolso.dominio.erros import ConfiguracaoAusente, ErroModelo

SKILL = "SKILL DE TESTE"


class ChatFake:
    """Imita só o trecho de BaseChatModel que o AgenteGemini usa."""

    def __init__(self, resposta: object = None, erro: Exception | None = None) -> None:
        self._resposta = resposta
        self._erro = erro
        self.entradas: list[Any] = []

    def with_structured_output(
        self, schema: object, **kwargs: Any
    ) -> Runnable[Any, Any]:
        return RunnableLambda(self._responder)

    def _responder(self, entrada: Any) -> Any:
        self.entradas.append(entrada)
        if self._erro is not None:
            raise self._erro
        return self._resposta


def _pedido() -> Pedido:
    return Pedido(
        id="PED-1",
        data_entrega=date(2026, 1, 10),
        data_solicitacao=date(2026, 1, 15),
        categoria="eletronicos",
        valor=Decimal("1000.00"),
        status="entregue",
    )


def _resposta(
    resultado: str = "recusado", motivos: list[str] | None = None
) -> dict[str, object]:
    return {
        "resultado": resultado,
        "motivos": motivos if motivos is not None else ["prazo"],
        "justificativa": "Solicitado fora do prazo.",
    }


def test_envia_a_skill_como_prompt_de_sistema() -> None:
    chat = ChatFake(resposta=_resposta())
    agente = AgenteGemini(chat, skill=SKILL, versao_politica="0.1.0")

    agente.propor(_pedido())

    mensagens = chat.entradas[0]
    assert mensagens[0].type == "system"
    assert mensagens[0].content == SKILL


def test_envia_os_dados_do_pedido_ao_modelo() -> None:
    chat = ChatFake(resposta=_resposta())
    agente = AgenteGemini(chat, skill=SKILL, versao_politica="0.1.0")

    agente.propor(_pedido())

    humana = chat.entradas[0][1].content
    assert "PED-1" in humana
    assert "eletronicos" in humana
    assert "1000.00" in humana


def test_converte_saida_estruturada_em_decisao_de_dominio() -> None:
    agente = AgenteGemini(
        ChatFake(resposta=_resposta("recusado", ["prazo"])),
        skill=SKILL,
        versao_politica="0.1.0",
    )

    decisao = agente.propor(_pedido())

    assert decisao.pedido_id == "PED-1"
    assert decisao.resultado is Resultado.RECUSADO
    assert decisao.motivos == (Motivo.PRAZO,)
    assert decisao.valor == Decimal("1000.00")
    assert decisao.versao_politica == "0.1.0"
    assert decisao.justificativa == "Solicitado fora do prazo."


def test_aprovacao_sem_motivos() -> None:
    agente = AgenteGemini(
        ChatFake(resposta=_resposta("aprovado", [])),
        skill=SKILL,
        versao_politica="0.1.0",
    )

    decisao = agente.propor(_pedido())

    assert decisao.resultado is Resultado.APROVADO
    assert decisao.motivos == ()


def test_resposta_com_resultado_invalido_levanta_erro_de_modelo() -> None:
    agente = AgenteGemini(
        ChatFake(resposta=_resposta("talvez")), skill=SKILL, versao_politica="0.1.0"
    )

    with pytest.raises(ErroModelo):
        agente.propor(_pedido())


def test_resposta_com_motivo_invalido_levanta_erro_de_modelo() -> None:
    agente = AgenteGemini(
        ChatFake(resposta=_resposta("recusado", ["inventado"])),
        skill=SKILL,
        versao_politica="0.1.0",
    )

    with pytest.raises(ErroModelo):
        agente.propor(_pedido())


def test_falha_do_modelo_vira_erro_de_modelo() -> None:
    agente = AgenteGemini(
        ChatFake(erro=RuntimeError("cota esgotada")),
        skill=SKILL,
        versao_politica="0.1.0",
    )

    with pytest.raises(ErroModelo):
        agente.propor(_pedido())


def test_obter_chave_api_falha_quando_ausente_ou_vazia() -> None:
    casos: list[Mapping[str, str]] = [
        {},
        {"GOOGLE_API_KEY": ""},
        {"GOOGLE_API_KEY": "  "},
    ]

    for ambiente in casos:
        with pytest.raises(ConfiguracaoAusente):
            obter_chave_api(ambiente)


def test_obter_chave_api_devolve_a_chave_sem_espacos() -> None:
    assert obter_chave_api({"GOOGLE_API_KEY": " abc123 "}) == "abc123"


def test_criar_agente_gemini_exige_a_chave() -> None:
    from ml_skills_reembolso.agente.gemini import criar_agente_gemini

    with pytest.raises(ConfiguracaoAusente):
        criar_agente_gemini("0.1.0", ambiente={})


def test_criar_agente_gemini_com_chave_devolve_agente() -> None:
    from ml_skills_reembolso.agente.gemini import criar_agente_gemini

    agente = criar_agente_gemini("0.1.0", ambiente={"GOOGLE_API_KEY": "chave-falsa"})

    assert isinstance(agente, AgenteGemini)
