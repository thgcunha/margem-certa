# Margem Certa

O Margem Certa ajuda pequenos negócios de alimentação a calcular o custo de cada receita, sugerir preços por canal de venda e acompanhar a margem dos preços praticados. A API em Python e FastAPI atende ao painel React e usa PostgreSQL. Para testar o sistema localmente, use os dados fictícios do seed.

[![CI](https://github.com/thgcunha/margem-certa/actions/workflows/ci.yml/badge.svg)](https://github.com/thgcunha/margem-certa/actions/workflows/ci.yml)

O projeto usa Python 3.12, FastAPI, Pydantic 2, SQLAlchemy 2, PostgreSQL 17, Alembic, React e TypeScript. O ambiente de desenvolvimento inclui `uv`, pytest, Ruff, mypy e GitHub Actions.

## Funcionalidades

- Fichas técnicas com conversão de unidades, rendimento, perdas e custo de ingredientes.
- Preço sugerido, margem praticada, simulação e ponto de equilíbrio por canal de venda.
- Autenticação JWT, perfis de administrador e operador e isolamento por estabelecimento.
- Importação CSV e XLSX, prévia e atualização de compras por NF-e, histórico de preços e alertas quando a margem cai abaixo da meta.
- Relatórios em PDF e Excel e comandos de terminal para importação e recálculo diário.
- Histórico de versões das fichas técnicas, comparação de custos, auditoria de alterações e restauração de versões anteriores.

## Executar no PowerShell

Com o Docker Desktop iniciado e o [uv instalado](https://docs.astral.sh/uv/getting-started/installation/), execute na raiz do projeto.

```powershell
uv python install 3.12
uv sync --locked
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Defina `JWT_SECRET`, `SEED_ADMIN_PASSWORD` e `SEED_OPERADOR_PASSWORD` no seu `.env`. Para gerar o segredo em PowerShell 7, use `[Convert]::ToHexString([Security.Cryptography.RandomNumberGenerator]::GetBytes(32))`. Em seguida, aplique as migrações, gere os dados fictícios e inicie a API.

```powershell
docker compose up -d --wait
uv run --locked alembic upgrade head
uv run --locked python -m precifica.seed
uv run --locked uvicorn precifica.main:create_app --factory --reload --no-proxy-headers
```

Se a porta local 55432 estiver ocupada, altere `POSTGRES_PORT` e a porta em `DATABASE_URL` no seu `.env`. O Compose usa o projeto `precifica-python` e um volume próprio. O seed preserva os valores já cadastrados.

## Interface React

Com Node.js 24 instalado, mantenha a API rodando e abra outro PowerShell na raiz do projeto.

```powershell
if (-not (Test-Path web/.env)) { Copy-Item web/.env.example web/.env }
npm.cmd --prefix web ci
npm.cmd --prefix web run dev -- --host localhost --port 5173 --strictPort
```

Abra o painel e entre com `admin@salgados-demo.test` ou `operador@salgados-demo.test` e a senha fictícia que você definiu no seed. No primeiro acesso, troque a senha e entre de novo. [Painel](http://localhost:5173) · [Swagger UI](http://127.0.0.1:8000/docs)

O arquivo `web/.env` define `VITE_API_URL`. Se mudar o endereço do FastAPI, ajuste essa variável antes de subir ou compilar a interface. Se mudar o endereço do React, ajuste também `WEB_ORIGIN` no `.env` da API.

```powershell
npm.cmd --prefix web run build
```

O build gera a interface estática em `web/dist/`. As dependências são registradas em `web/package-lock.json`.

## Demonstração com dados fictícios

Em um banco recém-semeado, entre como administrador de `salgados-demo` e execute o fluxo abaixo.

1. Em **Precificação**, selecione **Coxinha de frango** e **iFood**. O custo direto unitário é R$ 1,48, o preço sugerido é R$ 4,13 e a margem real do preço praticado de R$ 3,90 é 17,96%.
2. Abra **Simular cenário**, informe margem desejada de 25% e calcule. O preço sugerido do cenário é R$ 4,79.
3. Feche o cenário, informe R$ 3,50 como preço praticado e salve. A margem passa para 13,62% e o ponto de equilíbrio é de 1.498 unidades.
4. Abra **Relatórios**, procure o iFood e confira o preço médio de R$ 3,50 e a margem média de 13,62%. Baixe o PDF e o Excel para consultar os dados.

![Relatório da cozinha fictícia com preço praticado de R$ 3,50 e margem de 13,62% no iFood](docs/relatorios-demo.png)

O seed também cria a `confeitaria-demo`, com receita e usuários próprios. O operador pode consultar e simular preços. A gravação é restrita ao administrador. [Testes HTTP de referência](tests/test_backend.py) · [Testes de cálculo](tests/test_dominio_paridade.py)

## Importar ingredientes por CSV

Entre como administrador e abra **Ingredientes → Importar CSV**. Baixe o modelo, preencha as linhas, escolha o arquivo e clique em **Validar arquivo**. A prévia mostra os ingredientes válidos e o número de cada linha que precisa de correção. Ao clicar em **Confirmar importação**, a API valida novamente e grava o lote inteiro em uma transação.

Use UTF-8, até 500 ingredientes e até 1 MiB por arquivo. O cabeçalho aceita as quatro colunas do modelo em qualquer ordem. Separe as colunas com ponto e vírgula ou vírgula. Valores como `23,50` precisam de aspas quando o separador também for vírgula. Use `g`, `kg`, `ml`, `l` ou `un` para a unidade. Nomes repetidos no arquivo ou já cadastrados no estabelecimento impedem a confirmação. [Modelo CSV](web/public/modelo-ingredientes.csv)

## Compras, relatórios e alertas de margem

- Em **Ingredientes → Importar XLSX**, use as quatro colunas do modelo CSV na primeira aba. Preencha com valores de célula, com até 500 linhas de dados e 1 MiB por arquivo. Revise a prévia antes de confirmar o lote.
- Em **Ingredientes → Importar NF-e**, selecione um XML em UTF-8, associe os itens aos ingredientes e clique em **Revisar preços**. O preço proposto usa `vProd / qCom` convertido de `uCom` para a quantidade da embalagem cadastrada. O valor de origem é o valor bruto dos produtos. A atualização e o histórico são gravados após a confirmação. [Manual de Orientação do Contribuinte da NF-e](https://www.nfe.fazenda.gov.br/portal/exibirArquivo.aspx?conteudo=HO2V+vzhFBk%3D#page=161)
- Em **Relatórios**, baixe a tabela de preços por canal em PDF ou Excel. Os alertas mostram quando um aumento de custo ou uma atualização de preços em lote leva a margem real de uma receita de pelo menos sua meta para abaixo dela. A comparação usa o preço praticado de cada canal ativo.

No PowerShell, aplique a migração e teste os comandos com o estabelecimento fictício.

```powershell
uv run --locked alembic upgrade head
uv run --locked python -m precifica.importar_ingredientes web/public/modelo-ingredientes.csv --estabelecimento salgados-demo
uv run --locked python -m precifica.recalcular --estabelecimento salgados-demo
```

O comando de importação aceita CSV ou XLSX. Acrescente `--confirmar` para gravar as linhas válidas. Se houver erros de linha, confira a saída e o código de saída `1`, mesmo quando parte do lote tiver sido gravada. O recálculo usa os preços atuais, gera um resumo JSON por canal e conta os alertas do dia no fuso `America/Sao_Paulo`. O resumo pode ser capturado pelo Agendador de Tarefas do Windows ou pelo `cron`. [Contrato HTTP](docs/CONTRACT.md)

## Histórico de fichas técnicas

Em **Receitas → Ficha técnica → Histórico de versões**, consulte os dados registrados em cada criação, edição e restauração. Altere o rendimento de uma receita, salve e compare a versão anterior com a mais recente. A comparação mostra os campos e ingredientes modificados e a variação do custo direto unitário.

O PostgreSQL mantém uma cópia em JSONB dos dados da ficha, incluindo quantidade, unidade, fator de correção e preço de cada ingrediente na data da versão. O custo histórico usa esses valores registrados, mesmo que os preços atuais tenham mudado. A migração `0004` cria a primeira versão das receitas existentes.

O administrador pode restaurar uma versão anterior de uma receita ativa após confirmar a operação. A restauração gera uma nova versão, usa os preços atuais dos ingredientes e preserva as versões anteriores. O botão **Auditoria** inclui o registro de exclusão das fichas e permite consultar seu histórico. [Contrato HTTP](docs/CONTRACT.md#versionamento-de-fichas-técnicas)

Para parar o banco e preservar seus dados, use `docker compose stop`.

| Variável | Uso |
| --- | --- |
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_PORT` | Banco, usuário, senha e porta do Compose. Os valores do exemplo servem para desenvolvimento local. |
| `DATABASE_URL` | Conexão da API, do Alembic e do seed. Use `postgresql+psycopg://` ou `postgresql://`. |
| `APP_ENV`, `SWAGGER_ENABLED` | Swagger disponível em desenvolvimento e teste. Em produção, habilite explicitamente com `SWAGGER_ENABLED=true`. |
| `WEB_ORIGIN` | Origem HTTP ou HTTPS autorizada pelo CORS, sem barra final. Obrigatória em produção. |
| `DATABASE_TEST_URL` | Conexão usada pelos testes de integração. Cada teste cria e remove seu próprio esquema. |
| `JWT_SECRET` | Segredo de pelo menos 32 bytes para assinar e verificar JWTs de uma hora. |
| `SEED_ADMIN_PASSWORD`, `SEED_OPERADOR_PASSWORD` | Senhas provisórias das contas fictícias. Use pelo menos 12 caracteres e no máximo 72 bytes em UTF-8. Execute o seed novamente para completar dados de demonstração preservando as senhas e os sinalizadores de primeiro acesso existentes. |

O limite de login é de oito tentativas por IP em 60 segundos, na memória de cada processo. O comando local usa o IP da conexão. Se a API rodar atrás de um proxy, configure `--proxy-headers --forwarded-allow-ips` com os IPs da infraestrutura confiável.

## API com Docker

O `Dockerfile` monta a aplicação com dependências fixadas pelo `uv.lock` e executa o Uvicorn com um usuário sem privilégios de root. O contêiner também inclui os comandos de migração, seed, importação e recálculo. Configure a conexão com o PostgreSQL e os segredos em execução. [Guia de operação local, backup e restauração](docs/OPERACAO.md)

## Verificar

```powershell
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked mypy
uv run --locked pytest -m "not integration"

docker compose up -d --wait
$env:DATABASE_TEST_URL = 'postgresql+psycopg://precifica_python:precifica_apenas_local@127.0.0.1:55432/precifica_python'
uv run --locked pytest
Remove-Item Env:DATABASE_TEST_URL
```

Os testes de domínio e de `/health` rodam sem um servidor de banco. O GitHub Actions usa um PostgreSQL descartável.

O CI também constrói a imagem Docker da API e verifica a migração e `/health` dentro do contêiner. Em outro job, verifica o build do React e roda os testes Playwright com respostas simuladas da API. Para executá-los localmente, abra um PowerShell na raiz do projeto.

```powershell
Push-Location web
npx.cmd playwright install chromium
npm.cmd run test:login
Pop-Location
```

## Mesmo produto, duas stacks

O projeto Python mantém o domínio de precificação da versão TypeScript e o contrato HTTP consumido pelo React. O código Python usa `snake_case` e os campos JSON mantêm a convenção esperada pelo frontend. [PrecificaAPI em TypeScript](https://github.com/thgcunha/PrecificaAPI)

| Versão TypeScript | Versão Python |
| --- | --- |
| NestJS com controllers e serviços | FastAPI com `APIRouter`, dependências e serviços para operações compartilhadas |
| DTOs do backend | Modelos Pydantic para entradas HTTP |
| Prisma e suas migrações | SQLAlchemy com uma `Session` por requisição e migrações Alembic |
| Aritmética decimal | `Decimal` na camada de domínio, com arredondamento explícito |
| Testes de API no NestJS | pytest com testes de domínio e integração contra PostgreSQL |

### Decisões técnicas

- **Domínio independente.** As fórmulas e conversões em `src/precifica/domain/` recebem valores `Decimal` e podem ser testadas sem requisições HTTP ou banco.
- **Persistência.** O SQLAlchemy usa sessões por requisição e consultas explícitas. As leituras que dependem de várias consultas usam uma visão consistente do PostgreSQL. O Alembic versiona o esquema.
- **Isolamento e consistência.** A API resolve o estabelecimento pela sessão autenticada. Alterações de preços usam transação e bloqueio para preservar o histórico e os alertas quando há atualizações concorrentes.
- **Automação.** A importação, os relatórios e o recálculo reaproveitam a validação e o cálculo existentes. O navegador e o terminal podem usar as mesmas operações.

### Documentação

- [Contrato HTTP e referência TypeScript](docs/CONTRACT.md)
- [Operação local com Docker e PostgreSQL](docs/OPERACAO.md)
