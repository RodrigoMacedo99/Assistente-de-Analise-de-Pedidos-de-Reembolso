"""Agente Gemini via LangChain: proposta do modelo com saída estruturada (M5).

A skill vai no prompt de sistema (ADR-T09). A chave da API vem do arquivo .env,
que não vai para o Git. O modelo nunca decide sozinho: AgenteReembolso compara a
proposta com o motor antes de registrar.
"""

import os
from collections.abc import Mapping
from pathlib import Path
from typing import Any, Literal, Protocol

from dotenv import load_dotenv
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.runnables import Runnable
from langchain_google_genai import ChatGoogleGenerativeAI
from pydantic import BaseModel, ValidationError

from ml_skills_reembolso.agente.skill import carregar_skill
from ml_skills_reembolso.dominio.entidades import Decisao, Motivo, Pedido, Resultado
from ml_skills_reembolso.dominio.erros import ConfiguracaoAusente, ErroModelo

PROJECT_ROOT = Path(__file__).resolve().parents[3]
CHAVE_ENV = "GOOGLE_API_KEY"
MODELO_ENV = "GEMINI_MODEL"
MODELO_PADRAO = "gemini-3.5-flash-lite"
TEMPO_LIMITE_MODELO = 10.0  # segundos por chamada
TENTATIVAS_MODELO = 1


class SaidaModelo(BaseModel):
    """Formato que o modelo deve devolver. Valores fora daqui são recusados."""

    resultado: Literal["aprovado", "recusado", "revisao_humana"]
    motivos: list[
        Literal[
            "prazo",
            "categoria",
            "valor",
            "duplicado",
            "acima_teto_aprovacao_automatica",
        ]
    ]
    justificativa: str


class ModeloEstruturado(Protocol):
    """Trecho de BaseChatModel que o agente usa. Facilita o fake nos testes."""

    def with_structured_output(
        self, schema: type[BaseModel], **kwargs: Any
    ) -> Runnable[Any, Any]: ...


def _descrever(pedido: Pedido) -> str:
    return (
        f"Pedido {pedido.id}\n"
        f"- categoria: {pedido.categoria}\n"
        f"- valor: {pedido.valor:.2f}\n"
        f"- data de entrega: {pedido.data_entrega.isoformat()}\n"
        f"- data da solicitação: {pedido.data_solicitacao.isoformat()}\n"
        f"- status: {pedido.status}\n"
        "Decida conforme a skill e responda no formato pedido."
    )


class AgenteGemini:
    def __init__(
        self, chat: ModeloEstruturado, skill: str, versao_politica: str
    ) -> None:
        self._estruturado = chat.with_structured_output(SaidaModelo)
        self._skill = skill
        self._versao_politica = versao_politica

    def propor(self, pedido: Pedido) -> Decisao:
        mensagens = [
            SystemMessage(content=self._skill),
            HumanMessage(content=_descrever(pedido)),
        ]
        try:
            bruta = self._estruturado.invoke(mensagens)
            saida = SaidaModelo.model_validate(bruta)
        except ValidationError as exc:
            raise ErroModelo(f"pedido {pedido.id}: saída fora do formato") from exc
        except Exception as exc:
            # Qualquer falha do cliente (cota, rede, bloqueio) vira erro do domínio.
            raise ErroModelo(f"pedido {pedido.id}: falha do modelo: {exc}") from exc

        return Decisao(
            pedido_id=pedido.id,
            resultado=Resultado(saida.resultado),
            valor=pedido.valor,
            motivos=tuple(Motivo(m) for m in saida.motivos),
            versao_politica=self._versao_politica,
            justificativa=saida.justificativa,
        )


def obter_chave_api(ambiente: Mapping[str, str]) -> str:
    chave = ambiente.get(CHAVE_ENV, "").strip()
    if not chave:
        raise ConfiguracaoAusente(
            f"{CHAVE_ENV} não definida. Crie o arquivo .env a partir de .env.example."
        )
    return chave


def criar_agente_gemini(
    versao_politica: str, ambiente: Mapping[str, str] | None = None
) -> AgenteGemini:
    if ambiente is None:
        load_dotenv(PROJECT_ROOT / ".env", override=False)
        ambiente = os.environ
    chave = obter_chave_api(ambiente)
    nome_modelo = ambiente.get(MODELO_ENV, "").strip() or MODELO_PADRAO
    # Limite de tempo e poucas tentativas: sem isso, um 503 deixa a análise travada.
    chat = ChatGoogleGenerativeAI(
        model=nome_modelo,
        api_key=chave,
        temperature=0,
        timeout=TEMPO_LIMITE_MODELO,
        max_retries=TENTATIVAS_MODELO,
    )
    return AgenteGemini(chat, skill=carregar_skill(), versao_politica=versao_politica)
