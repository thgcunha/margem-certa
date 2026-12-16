# Guia de estudo e entrevista

Este guia acompanha os commits do projeto. Cada fase acrescenta dois ou três trechos no próprio commit da entrega. Leia na ordem e tente explicar a decisão, como ela aparece no código e qual teste protege o comportamento.

## Fase 1 · Catálogo e cálculo inicial

Commit `aefc74a` · entrega do catálogo público em PostgreSQL e do primeiro cálculo com `Decimal`.

1. **Consulta original do catálogo** — abra `git show aefc74a:src/precifica/api/catalogo.py`. Explique como o canal público ativo era escolhido, quando o Balcão entrava e por que a consulta só retornava receitas publicadas com preço naquele canal.
2. [Fórmula do preço sugerido](../src/precifica/domain/precificacao.py#L8) — use o exemplo de R$ 2,00 com 42% de despesas, taxas e margem. Explique por que usar `Decimal` e arredondar para cima só no final.
3. **Teste de integração original** — abra `git show aefc74a:tests/test_catalogo.py`. Em `test_catalogo_prioriza_canal_configurado_e_recua_para_balcao`, mostre como mudar o canal no PostgreSQL alterava a resposta HTTP.

## Fase 2 · Paridade do backend

1. [Autenticação e troca de senha](../src/precifica/api/auth.py) — abra `usuario_identificado` e `trocar_senha`. Explique como a API usa a assinatura do JWT, busca o usuário no banco, resolve seu estabelecimento e invalida o token anterior quando o hash da senha muda.
2. [Preço e histórico de ingrediente](../src/precifica/api/ingredientes.py) — abra `atualizar_preco`. Mostre por que a leitura com bloqueio de linha antecede a gravação do preço e do histórico na mesma transação. Relacione com `test_alteracoes_concorrentes_encadeiam_historico`. [Teste de concorrência](../tests/test_backend.py)
3. [Cálculo e ponto de equilíbrio](../src/precifica/domain/precificacao.py) — calcule o caso da coxinha no iFood e explique por que os encargos variáveis afetam a contribuição unitária e por que a mensalidade entra no total fixo do ponto de equilíbrio. [Teste com as entradas da ficha](../tests/test_dominio_paridade.py)

## Fase 3 · Integração com o React

1. [Cliente HTTP da interface](../web/src/lib/api.ts) — explique como `VITE_API_URL` define o servidor, quando a requisição leva o token Bearer e como o cliente trata uma resposta 204 e as mensagens de validação.
2. [Rotas protegidas e troca de senha](../web/src/App.tsx) — siga o fluxo de `Protegida` até a tela de troca. Explique como o React redireciona o usuário e como o FastAPI também verifica o estado da conta em cada rota interna. [Sessão no backend](../src/precifica/api/auth.py)
3. [Salvamento de preço praticado](../web/src/pages/Precificacao.tsx) — abra `PrecoEditavel` e acompanhe o valor digitado até o `PUT`. Mostre por que a tela consulta o cálculo novamente após o salvamento e como esse preço chega ao relatório. [Rotas de cálculo](../src/precifica/api/calculo.py)

## Fase 4 · Importação CSV de ingredientes

1. Siga `ler_csv` da leitura do cabeçalho até `CriarIngrediente`. Explique como a linha original é preservada e como o formulário e o CSV compartilham as regras de preço, quantidade e unidade. [Leitura do CSV](../src/precifica/api/importacao_ingredientes.py)
2. Em `gravar_ingredientes`, mostre como a consulta de nomes usa o estabelecimento da sessão e por que a transação do CSV do painel é revertida se surgir um conflito durante a gravação. [Gravação do lote](../src/precifica/api/importacao_ingredientes.py) · [Teste concorrente](../tests/test_importacao_ingredientes.py)
3. Acompanhe o arquivo escolhido até a prévia, indique de onde vêm os erros por linha e explique por que a API valida novamente quando o usuário confirma. [Prévia e confirmação no React](../web/src/components/ImportarIngredientes.tsx)

## Fase 5 · Automação de compras e relatórios

Para reproduzir a fase no PowerShell, aplique `uv run --locked alembic upgrade head` e rode `uv run --locked pytest tests/test_automacoes.py` com `DATABASE_TEST_URL` configurada. O aceite cobre a prévia do XLSX com erros por linha, a confirmação de preços da NF-e com detecção de prévia desatualizada, a gravação do alerta ao cruzar a meta e a correspondência entre relatório e download. O comando de recálculo deve contar os alertas do dia para o estabelecimento selecionado. [Comandos para importar e recalcular](../README.md#compras-relatórios-e-alertas-de-margem)

1. Siga uma célula numérica de `ler_xlsx` até a validação compartilhada com o CSV. Explique como a importação preserva o número da linha e como a API e o CLI reaproveitam a gravação. [Leitura das planilhas](../src/precifica/api/importacao_planilhas.py) · [CLI de importação](../src/precifica/importar_ingredientes.py)
2. Use uma compra de 2,5 kg por R$ 250 para calcular o preço equivalente de uma embalagem de 5 kg. Em `confirmar` e `mudar_precos`, mostre como um preço alterado após a prévia invalida a confirmação e por que o histórico e o alerta são gravados juntos. [Confirmação da NF-e](../src/precifica/api/importacao_nfe.py) · [Histórico e alertas](../src/precifica/precos_ingredientes.py) · [Teste de integração](../tests/test_automacoes.py)
3. Siga `gerar_relatorio` até o PDF, a planilha e o resumo diário. Explique como o serviço evita repetir a regra de margem, por que o Excel recebe números e como `argparse` permite executar o recálculo pelo agendador do sistema. [Consulta e cálculo](../src/precifica/relatorios.py) · [Exportação](../src/precifica/exportacao_relatorios.py) · [Recálculo diário](../src/precifica/recalcular.py)
