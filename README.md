# Precifica em Python

Aplicação de precificação para pequenos negócios de alimentação. O painel React usa o FastAPI para autenticação, fichas técnicas, histórico de preços, simulações e relatórios de margem. O PostgreSQL local pode ser preenchido com dados fictícios.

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

Abra o painel e entre com `admin@salgados-demo.test` ou `operador@salgados-demo.test` e a senha fictícia que você definiu no seed. No primeiro acesso, troque a senha e entre de novo. Em **Precificação**, selecione **Coxinha de frango** e **iFood**, simule uma margem e, como administrador, salve um preço praticado. Consulte o resultado em **Relatórios**. [Painel](http://localhost:5173) · [Swagger UI](http://127.0.0.1:8000/docs)

O arquivo `web/.env` define `VITE_API_URL`. Se mudar o endereço do FastAPI, ajuste essa variável antes de subir ou compilar a interface. Se mudar o endereço do React, ajuste também `WEB_ORIGIN` no `.env` da API.

```powershell
npm.cmd --prefix web run build
```

O build gera a interface estática em `web/dist/`. As dependências são registradas em `web/package-lock.json`.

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

O CI também verifica o build do React e roda os testes Playwright com respostas simuladas da API. Para executá-los localmente, abra um PowerShell na raiz do projeto.

```powershell
Push-Location web
npx.cmd playwright install chromium
npm.cmd run test:login
Pop-Location
```

## Mesmo produto, duas stacks

O NestJS usa Prisma. A versão Python usa SQLAlchemy com uma sessão por requisição e entrega ao React os campos e as escalas decimais que o painel espera. O Alembic versiona as tabelas e o pytest verifica os fluxos HTTP contra PostgreSQL. [Contrato de referência](docs/CONTRACT.md) · [Guia de estudo e entrevista](docs/ESTUDO.md)
