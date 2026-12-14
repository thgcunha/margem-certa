# Precifica em Python

API para pequenos negócios de alimentação calcularem custos, sugerirem preços por canal e publicarem um catálogo. O backend inclui autenticação, cadastros, histórico de preços, simulação e relatório de margens, com dados fictícios no PostgreSQL.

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

Se a porta local 55432 estiver ocupada, altere `POSTGRES_PORT` e a porta em `DATABASE_URL` no seu `.env`. O Compose usa o projeto `precifica-python` e um volume próprio. Em uma instalação nova, o catálogo mostra a Coxinha de frango por `"3.50"`. O seed preserva valores já cadastrados, incluindo a demonstração da Fase 1.

Em outro terminal, consulte o exemplo fictício.

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
Invoke-RestMethod http://127.0.0.1:8000/publico/salgados-demo/catalogo |
    ConvertTo-Json -Depth 5
```

No Swagger, use `POST /auth/login` com `admin@salgados-demo.test` ou `operador@salgados-demo.test` e a senha fictícia que você definiu no seed. Autorize com o `accessToken` e chame `PATCH /usuarios/me/senha` com `senhaAtual` e `senhaNova`. Faça login com a senha nova e autorize com o novo token. O seed também inclui `admin@confeitaria-demo.test` e `operador@confeitaria-demo.test`. [Swagger UI](http://127.0.0.1:8000/docs) · [OpenAPI](http://127.0.0.1:8000/docs-json)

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

## Mesmo produto, duas stacks

O NestJS usa Prisma e serializa o preço público com duas casas decimais. A versão Python usa consultas SQLAlchemy com uma sessão por requisição e entrega a mesma forma de resposta ao React. O Alembic versiona as tabelas e o pytest verifica os fluxos HTTP contra PostgreSQL. [Contrato de referência](docs/CONTRACT.md) · [Guia de estudo e entrevista](docs/ESTUDO.md)
