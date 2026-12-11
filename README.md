# Precifica em Python

API para pequenos negócios de alimentação calcularem custos, sugerirem preços por canal e publicarem um catálogo. Esta etapa entrega o catálogo público com dados fictícios no PostgreSQL e o primeiro cálculo de domínio, testado separadamente.

## Executar no PowerShell

Com o Docker Desktop iniciado e o [uv instalado](https://docs.astral.sh/uv/getting-started/installation/), execute na raiz do projeto.

```powershell
uv python install 3.12
uv sync --locked
Copy-Item .env.example .env
docker compose up -d --wait
uv run --locked alembic upgrade head
uv run --locked python -m precifica.seed
uv run --locked uvicorn precifica.main:create_app --factory --reload
```

O comando de cópia é para a primeira execução. Use o `.env` que você já configurou nas execuções seguintes. Se a porta local 55432 estiver ocupada, altere `POSTGRES_PORT` e a porta em `DATABASE_URL` no seu `.env`. O Compose usa o projeto `precifica-python` e um volume próprio.

Em outro terminal, consulte o exemplo fictício.

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
Invoke-RestMethod http://127.0.0.1:8000/publico/salgados-demo/catalogo |
    ConvertTo-Json -Depth 5
```

O catálogo traz a Coxinha de frango por `"4.50"`. O Swagger está em [Swagger UI](http://127.0.0.1:8000/docs) e o JSON em [OpenAPI](http://127.0.0.1:8000/docs-json). Para parar o banco e preservar seus dados, use `docker compose stop`.

| Variável | Uso |
| --- | --- |
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_PORT` | Banco, usuário, senha e porta do Compose. Os valores do exemplo servem para desenvolvimento local. |
| `DATABASE_URL` | Conexão da API, do Alembic e do seed. Use `postgresql+psycopg://` ou `postgresql://`. |
| `APP_ENV`, `SWAGGER_ENABLED` | Swagger disponível em desenvolvimento e teste. Em produção, habilite explicitamente com `SWAGGER_ENABLED=true`. |
| `WEB_ORIGIN` | Origem HTTP ou HTTPS autorizada pelo CORS, sem barra final. Obrigatória em produção. |
| `DATABASE_TEST_URL` | Conexão usada pelos testes de integração. Cada teste cria e remove seu próprio esquema. |
| `JWT_SECRET`, `SEED_ADMIN_PASSWORD`, `SEED_OPERADOR_PASSWORD` | Reservadas para a Fase 2. O seed da Fase 1 popula somente o catálogo. |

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

## Mesmo produto, duas stacks

O NestJS usa Prisma e serializa o preço público com duas casas decimais. A versão Python usa consultas SQLAlchemy com uma sessão por requisição e entrega a mesma forma de resposta ao React. O Alembic versiona as tabelas e o pytest verifica o caminho de leitura no PostgreSQL. Veja o [contrato de referência](docs/CONTRACT.md).
