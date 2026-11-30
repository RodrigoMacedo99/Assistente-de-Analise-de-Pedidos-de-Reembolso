# Roteiro de uso e verificação

Este roteiro leva do zero até uma decisão de reembolso registrada, passando pela API
mock, pelo motor e pelo agente. Os comandos são para o PowerShell, a partir de
`ML_agente_reembolso/`.

## 1. Preparar o ambiente

```powershell
uv sync
uv run pytest
uv run pre-commit run --all-files   # a partir da raiz do repositório
```

Os testes não chamam o Gemini. Para usar o modelo de verdade, crie o `.env`:

```powershell
copy .env.example .env
```

Preencha `GOOGLE_API_KEY`. Sem ela, o agente Gemini não é criado e o erro indica o
arquivo a preencher.

## 2. Validar a política

```powershell
uv run ml-skills-reembolso
```

Deve mostrar `Política válida` e a versão `0.1.0`.

## 3. Subir a API mock

Em um terminal separado, deixe rodando:

```powershell
uv run reembolso-api
```

A API fica em `http://127.0.0.1:8000`. A documentação interativa está em
`http://127.0.0.1:8000/docs`.

Consulte um pedido fixo:

```powershell
curl http://127.0.0.1:8000/pedidos/PED-Q1-01
```

Os registros de reembolso ficam só em memória. Reiniciar a API limpa todos eles.

## 4. Rodar o agente determinístico

Com a API no ar, em outro terminal, salve o trecho abaixo como `exemplo_agente.py`
na raiz de `ML_agente_reembolso/` e rode:

```python
from pathlib import Path

from ml_skills_reembolso.agente.agente import AgenteReembolso
from ml_skills_reembolso.dados.cliente_http import ClienteApiHttp
from ml_skills_reembolso.policy import load_policy, to_politica

politica = to_politica(load_policy(Path("politica.yaml")))
cliente = ClienteApiHttp("http://127.0.0.1:8000")
agente = AgenteReembolso(cliente, politica)

decisao = agente.processar("PED-Q1-01")
print(decisao.resultado.value, [m.value for m in decisao.motivos])
print(decisao.justificativa)
```

```powershell
uv run python exemplo_agente.py
```

Saída esperada: `aprovado []` e a justificativa de aprovação.

Rodar de novo o mesmo pedido levanta `ReembolsoDuplicado`: a API já registrou o
reembolso. Para repetir, reinicie a API.

## 5. Conferir o gabarito

O arquivo `tests/fixtures/gabarito.json` lista a decisão esperada de cada cenário do
Quadro 1. Os testes `test_motor.py` e `test_integracao_agente.py` checam essas decisões:

```powershell
uv run pytest tests/test_motor.py tests/test_integracao_agente.py -v
```

| Cenário | Pedido | Resultado esperado | Motivos |
|---|---|---|---|
| Q1-01 | PED-Q1-01 | aprovado | — |
| Q1-02 | PED-Q1-02 | recusado | prazo |
| Q1-03 | PED-Q1-03 | recusado | categoria |
| Q1-04 | PED-Q1-04 | recusado | valor |
| Q1-05 | PED-Q1-05 | recusado | prazo, categoria |
| Q1-06 | PED-Q1-06 | aprovado | — |
| Q1-07 | PED-Q1-07 | aprovado | — |
| Q1-08 | PED-Q1-08 | revisao_humana | acima_teto_aprovacao_automatica |
| Q1-09 | PED-Q1-09 | recusado | duplicado (ver pendência abaixo) |
| Q1-10 | PED-Q1-10-INEXISTENTE | erro: pedido inexistente | — |

## 6. Usar o Gemini como segunda opinião

Com `.env` preenchido, o agente pode receber um modelo. Ele propõe uma decisão, e o
motor decide o que é registrado. Se os dois divergem, a exceção `DivergenciaModelo`
é levantada e nada é gravado.

Para rodar o teste real contra o Gemini (gasta cota):

```powershell
$env:RUN_LIVE_GEMINI="1"; uv run pytest tests/test_gemini_real.py
```

## Pendências conhecidas

- **Q1-09 (pedido já reembolsado)**: o gabarito pede decisão `recusado/duplicado` com
  registro. A API responde 409 ao registrar pedido já reembolsado, e o agente levanta
  `ReembolsoDuplicado`. Falta decidir o comportamento. Até lá, o teste
  `test_pedido_ja_reembolsado` documenta o caso atual.
- **Data de hoje**: o motor conta o prazo pela data da solicitação do pedido. Não há
  parâmetro de data atual.
