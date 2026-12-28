# Análise para Contrato

Relatório de vendas por cliente e produto, no layout do antigo "Análise para
Contrato". Fica no GitHub Pages, com dados do SAP Datasphere.

## Como funciona

```
SAP Datasphere --(1)--> GitHub Actions --(2)--> arquivos .bin --(3)--> navegador
```

1. De segunda a sábado, às 07:17, o GitHub roda `scripts/gerar.py`, que busca as
   vendas até o dia anterior.
2. O script grava os arquivos da API em `site/api/v1/`, **criptografados**.
3. A tela pede a senha, abre os arquivos no navegador, filtra e soma.

O GitHub Pages só entrega arquivos prontos. Por isso a API é um conjunto de
arquivos, como no Incentivo-Q4, e o filtro acontece no navegador.

| Endereço da API | Conteúdo |
|---|---|
| `api/v1/index.json` | Data da atualização e dados para abrir o resto |
| `api/v1/catalogo.bin` | Clientes, produtos e dias carregados |
| `api/v1/vendas/AAAA-MM-DD/<gc>.bin` | Vendas de um dia numa gerência |

## Testar na sua máquina, com dados fictícios

Precisa do Python 3.11 ou mais novo (`py --version` no terminal mostra o seu).

1. Baixe o projeto (**Code > Download ZIP** no GitHub), descompacte e, no VS Code, use **Arquivo > Abrir Pasta**.
2. Em **Terminal > Novo Terminal**, uma vez só:
   ```
   py -m venv .venv
   .venv\Scripts\python -m pip install -r requirements.txt
   ```
3. Gere os dados fictícios e abra o site:
   ```
   .venv\Scripts\python -m scripts.gerar --simulado
   .venv\Scripts\python -m http.server 8000 --bind 127.0.0.1 --directory site-teste
   ```
4. No navegador: http://localhost:8000 (senha `teste`). Para desligar, Ctrl+C.

## Como usar os filtros

- Dentro de um filtro vale **qualquer um**: marca ALFA **ou** BETA.
- Entre filtros valem **todos**: key account X **e** marca ALFA.
- Em PV e Cód. produto dá para colar vários códigos de uma vez.
- Cada análise sai em folha própria: uma por key account ou uma por PV (campo
  "Uma folha por"). Quem busca por PV começa com uma por PV.
- Com filtro de produto, a folha mostra quais filtros foram aplicados.
- O que não teve venda (loja, marca, produto...) aparece numa mensagem junto dos
  filtros, fora da folha impressa.

## Ligar no Datasphere

Pelo GitHub, sem instalar nada: cadastre os Secrets e Variables (veja "Publicar no
GitHub") e rode **Actions > Descobrir colunas > Run workflow**.

Ou na sua máquina:

1. Copie `.env.example` para `.env` e preencha. Nunca cole o secret em chat.
2. Rode `.venv\Scripts\python -m scripts.descobrir_colunas`.
3. Se algum nome de coluna mudar no Datasphere, ajuste `gerador/mapeamento.py`.

## Publicar no GitHub

1. Deixe o repositório público (**Settings > General > Danger Zone > Change
   visibility**) ou use um plano pago: no gratuito, o Pages só aceita público.
2. **Settings > Pages > Source**: GitHub Actions.
3. **Settings > Secrets and variables > Actions**:
   - Secrets: `DATASPHERE_CLIENT_ID`, `DATASPHERE_CLIENT_SECRET`, `SENHA_RELATORIO`
   - Variables: `DATASPHERE_TENANT_URL`, `DATASPHERE_TOKEN_URL`, `DATASPHERE_SPACE`
4. As vendas são carregadas desde 01/06/2026 (`INICIO_DAS_VENDAS`, em
   `gerador/api.py`).
5. **Actions > Atualizar e publicar > Run workflow**. A primeira carga pode levar
   várias rodadas: cada uma para depois de 45 minutos e a seguinte continua.

## Sobre a senha

- Os arquivos são públicos, mas ilegíveis sem ela. Toda a proteção depende da
  senha: use uma frase longa e não a repita de outro sistema.
- É uma senha só para todos. Não dá para saber quem acessou.
- Ao trocar, mude o secret e rode o workflow com "recomecar". Quem tinha a senha
  antiga ainda abre as versões antigas, que ficam no histórico do repositório.

## Conferir antes de usar em contrato

Compare com o SAC, para os mesmos clientes, período e status:

1. **Total de cada medida.** Um múltiplo do valor do SAC indica duplicidade.
2. **Unidades = caixas x unidades por caixa** (o CX06 ou CX12 no nome).
3. **Rota, segmento e G.C.** são os da venda mais recente carregada.
4. **Notas antigas.** O status é consultado de novo só nos últimos 35 dias. Uma
   nota acertada ou cancelada depois disso exige rodar com "recomecar".

## Onde fica cada coisa

| Arquivo | Papel |
|---|---|
| `gerador/mapeamento.py` | Nome de cada coluna no Datasphere |
| `gerador/datasphere.py` | Consultas |
| `gerador/simulado.py` | Dados fictícios |
| `gerador/cripto.py` | Criptografia |
| `gerador/api.py` | Montagem dos arquivos |
| `site/js/relatorio.js` | Filtros e somas |
| `site/js/tela.js` | Tela e layout |
| `odata/` | Login e consulta OData, copiado do Desempenho de Rotas |
