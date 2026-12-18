# Operação local da API

## Executar com Docker

Com o Docker Desktop iniciado, defina as variáveis do `.env` conforme o [README](../README.md#executar-no-powershell). Os exemplos abaixo usam o banco e as credenciais fictícias de `.env.example`. Ajuste a URL se alterar esses valores.

```powershell
docker compose up -d --wait
docker build -t margem-certa-api:local .

$imagem = 'margem-certa-api:local'
$rede = 'precifica-python_default'
$urlDocker = 'postgresql+psycopg://precifica_python:precifica_apenas_local@postgres:5432/precifica_python'

docker run --rm --network $rede --env-file .env --env "DATABASE_URL=$urlDocker" $imagem alembic upgrade head
docker run --rm --network $rede --env-file .env --env "DATABASE_URL=$urlDocker" $imagem python -m precifica.seed
docker run --rm --name margem-certa-api-local --network $rede --env-file .env --env "DATABASE_URL=$urlDocker" -p 127.0.0.1:8000:8000 $imagem
```

A API usa o nome do serviço `postgres` para alcançar o banco pela rede do Compose. A porta publicada pelo PostgreSQL, 55432 no exemplo, atende às conexões iniciadas pelo Windows. A porta 8000 da API é publicada apenas no computador local. Libere essa porta de uma eventual execução anterior do Uvicorn antes de iniciar o contêiner.

Em outro PowerShell, consulte a API e rode o React conforme o README.

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
```

O resultado esperado é `status: ok`. O endpoint confirma que o processo HTTP responde. A migração e os testes de integração verificam a conexão ao PostgreSQL. Use `Ctrl+C` para encerrar o contêiner da API e `docker compose stop` para parar o banco preservando os dados.

### Como a imagem foi montada

O primeiro estágio do [Dockerfile](../Dockerfile) instala as dependências de execução do lockfile e empacota o código Python. A imagem final recebe o ambiente virtual e as migrações, roda como um usuário comum e recebe as variáveis de ambiente em execução. A [lista de arquivos do contexto de build](../.dockerignore) exclui configurações locais, segredos, backups e dependências do React. As migrações são executadas em um comando próprio antes de iniciar a API, permitindo coordenar quem altera o banco. [Guia do uv para Docker](https://docs.astral.sh/uv/guides/integration/docker/) · [Boas práticas do Docker](https://docs.docker.com/build/building/best-practices/)

## Backup local do PostgreSQL

O exemplo a seguir usa `pg_dump` no formato customizado (`-Fc`). O arquivo é gerado dentro do contêiner e copiado com `docker cp`, que preserva seus bytes no PowerShell. O backup contém os dados e o esquema do banco indicado pelo `POSTGRES_DB`. Mantenha o arquivo em local com acesso restrito. [Manual do pg_dump](https://www.postgresql.org/docs/17/app-pgdump.html)

```powershell
docker compose up -d --wait
$container = docker compose ps -q postgres
if (-not $container) { throw 'PostgreSQL local indisponível.' }

New-Item -ItemType Directory -Force backups | Out-Null
$id = Get-Date -Format 'yyyyMMdd-HHmmss'
$arquivo = "margem-certa-$id.dump"
$origem = "/tmp/$arquivo"

docker compose exec -T postgres sh -c 'pg_dump -Fc -U "$POSTGRES_USER" -d "$POSTGRES_DB" -f "$1"' sh $origem
if ($LASTEXITCODE -ne 0) { throw 'Falha ao gerar o backup.' }
docker cp "${container}:$origem" "backups/$arquivo"
if ($LASTEXITCODE -ne 0) { throw 'Falha ao copiar o backup.' }
docker compose exec -T postgres rm -f $origem
Get-Item "backups/$arquivo"
```

## Exercício de restauração

No mesmo PowerShell, restaure o backup que acabou de gerar em um banco separado com nome único. Confira a revisão Alembic e os registros de ingredientes. O esquema e os dados do banco de trabalho serão preservados durante o exercício. Use arquivos cuja origem seja confiável. [Manual do pg_restore](https://www.postgresql.org/docs/17/app-pgrestore.html)

```powershell
$restaurado = "precifica_restore_$(Get-Date -Format 'yyyyMMddHHmmss')"
$destino = "/tmp/restore-$arquivo"

docker cp "backups/$arquivo" "${container}:$destino"
if ($LASTEXITCODE -ne 0) { throw 'Falha ao copiar o backup para restauração.' }
docker compose exec -T postgres sh -c 'createdb -U "$POSTGRES_USER" "$1"' sh $restaurado
if ($LASTEXITCODE -ne 0) { throw 'Falha ao criar o banco de restauração.' }
docker compose exec -T postgres sh -c 'pg_restore --exit-on-error --no-owner --no-privileges -U "$POSTGRES_USER" -d "$1" "$2"' sh $restaurado $destino
if ($LASTEXITCODE -ne 0) { throw 'Falha na restauração.' }
docker compose exec -T postgres sh -c 'psql -U "$POSTGRES_USER" -d "$1" -v ON_ERROR_STOP=1 -c "SELECT version_num FROM alembic_version;" -c "SELECT count(*) FROM ingredientes;"' sh $restaurado
docker compose exec -T postgres rm -f $destino
```

Para um banco novo sem alterações após o seed, a revisão deve ser `0004` e o total de ingredientes deve ser 11. Ao usar seu próprio backup, compare a revisão e os totais com os dados de origem na data em que gerou o arquivo. Preserve o banco restaurado se quiser usá-lo para validar outras consultas.

No exercício da Fase 6, a restauração preservou a revisão `0003`, os 11 ingredientes, 4 usuários, 2 receitas e 8 preços praticados. O recálculo executado sobre o banco restaurado recuperou o preço médio de R$ 3,50 e a margem média de 13,62% do iFood.
