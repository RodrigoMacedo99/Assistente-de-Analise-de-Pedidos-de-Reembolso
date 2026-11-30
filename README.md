# Assistente de Análise de Pedidos de Reembolso

Assistente que analisa pedidos de reembolso. Um motor de regras decide, um agente com
Gemini opina e a API mock guarda os pedidos e os registros. Um frontend permite buscar
um pedido, ver a análise e registrar a decisão.

## Como rodar

Na pasta `ML_agente_reembolso/`:

```bash
uv sync
uv run reembolso-api          # API em http://127.0.0.1:8000 (documentação em /docs)
```

Para o frontend, em outro terminal (Linux):

```bash
cd ML_agente_reembolso/frontend
docker compose up --build     # interface em http://localhost:8080
```

Para a análise com o Gemini, crie o `.env` a partir de `.env.example` e preencha
`GOOGLE_API_KEY`. Sem a chave, a análise usa só o motor de regras.

Pedidos de exemplo: códigos `1` a `9`. O código `10` não existe e serve para testar o
erro de pedido inexistente.

## Documentação

- [`ML_agente_reembolso/README.md`](ML_agente_reembolso/README.md): ambiente, testes, fluxo da solicitação e configuração do Gemini.
- [`ML_agente_reembolso/docs/roteiro.md`](ML_agente_reembolso/docs/roteiro.md): roteiro passo a passo com os cenários do gabarito.
- [`ML_agente_reembolso/docs/arquitetura.md`](ML_agente_reembolso/docs/arquitetura.md): arquitetura e classes.
