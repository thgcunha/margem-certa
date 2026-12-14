# Guia de estudo e entrevista

Este guia acompanha os commits do projeto. Cada fase acrescenta dois ou três trechos no próprio commit da entrega. Leia na ordem e tente explicar a decisão, como ela aparece no código e qual teste protege o comportamento.

## Fase 1 · Catálogo e cálculo inicial

Commit `aefc74a` · entrega do catálogo público em PostgreSQL e do primeiro cálculo com `Decimal`.

1. [Consulta do catálogo](../src/precifica/api/catalogo.py#L62) — explique como o canal público ativo é escolhido, quando o Balcão entra e por que a consulta só retorna receitas publicadas com preço naquele canal.
2. [Fórmula do preço sugerido](../src/precifica/domain/precificacao.py#L8) — use o exemplo de R$ 2,00 com 42% de despesas, taxas e margem. Explique por que usar `Decimal` e arredondar para cima só no final.
3. [Teste de integração do catálogo](../tests/test_catalogo.py) — abra `test_catalogo_prioriza_canal_configurado_e_recua_para_balcao` e mostre como mudar o canal no PostgreSQL altera a resposta HTTP.

## Fase 2 · Paridade do backend

1. [Autenticação e troca de senha](../src/precifica/api/auth.py) — abra `usuario_identificado` e `trocar_senha`. Explique como a API usa a assinatura do JWT, busca o usuário no banco, resolve seu estabelecimento e invalida o token anterior quando o hash da senha muda.
2. [Preço e histórico de ingrediente](../src/precifica/api/ingredientes.py) — abra `atualizar_preco`. Mostre por que a leitura com bloqueio de linha antecede a gravação do preço e do histórico na mesma transação. Relacione com `test_alteracoes_concorrentes_encadeiam_historico`. [Teste de concorrência](../tests/test_backend.py)
3. [Cálculo e ponto de equilíbrio](../src/precifica/domain/precificacao.py) — calcule o caso da coxinha no iFood e explique por que os encargos variáveis afetam a contribuição unitária e por que a mensalidade entra no total fixo do ponto de equilíbrio. [Teste com as entradas da ficha](../tests/test_dominio_paridade.py)
