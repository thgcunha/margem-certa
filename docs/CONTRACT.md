# Contrato HTTP de referência

Referência TypeScript no commit [`6115b3796ade2caef705b6f6bc5e467ec3233212`](https://github.com/thgcunha/PrecificaAPI/tree/6115b3796ade2caef705b6f6bc5e467ec3233212). O inventário cruza os controllers, o [teste HTTP](https://github.com/thgcunha/PrecificaAPI/blob/6115b3796ade2caef705b6f6bc5e467ec3233212/apps/api/test/api.spec.ts), o [cliente do React](https://github.com/thgcunha/PrecificaAPI/blob/6115b3796ade2caef705b6f6bc5e467ec3233212/apps/web/src/lib/api.ts) e seus [tipos](https://github.com/thgcunha/PrecificaAPI/blob/6115b3796ade2caef705b6f6bc5e467ec3233212/apps/web/src/types.ts).

## Rotas

“Sessão” significa Bearer com senha regular e acesso de `ADMIN` ou `OPERADOR`. O usuário com senha provisória pode trocar a própria senha. Rotas públicas dispensam autenticação. Os códigos na tabela representam o caminho de sucesso. A tabela descreve os caminhos ativos no FastAPI após a integração com o React.

| Grupo | Método e caminho | Acesso | Sucesso |
| --- | --- | --- | --- |
| Saúde | `GET /health` | Público | 200 |
| Swagger | `GET /docs`, `GET /docs-json` | Público quando habilitado | 200 |
| Autenticação | `POST /auth/login` | Público | 200 |
| Usuários | `GET /usuarios/me` | Sessão | 200 |
| Usuários | `GET /usuarios`, `POST /usuarios` | ADMIN | 200, 201 |
| Usuários | `PATCH /usuarios/me/senha` | Próprio usuário, inclusive senha provisória | 204 |
| Estabelecimento | `GET /estabelecimentos/atual` | Sessão | 200 |
| Estabelecimento | `GET /estabelecimentos/atual/indicadores`, `PATCH /estabelecimentos/atual`, `PUT /estabelecimentos/atual/configuracao` | ADMIN | 200 |
| Ingredientes | `GET /ingredientes`, `GET /ingredientes/{id}`, `GET /ingredientes/{id}/historico` | Sessão | 200 |
| Ingredientes | `POST /ingredientes`, `PUT /ingredientes/{id}`, `PATCH /ingredientes/{id}/preco`, `DELETE /ingredientes/{id}` | ADMIN | 201, 200, 200, 204 |
| Ingredientes | `POST /ingredientes/importacao-csv` | ADMIN | 200 |
| Receitas | `GET /receitas`, `GET /receitas/{id}` | Sessão | 200 |
| Receitas | `POST /receitas`, `PUT /receitas/{id}`, `DELETE /receitas/{id}` | ADMIN | 201, 200, 204 |
| Canais | `GET /canais`, `GET /canais/modelos`, `GET /canais/{id}` | Sessão | 200 |
| Canais | `POST /canais`, `POST /canais/modelos`, `PATCH /canais/preferencias`, `PUT /canais/{id}`, `PATCH /canais/{id}/ativo`, `DELETE /canais/{id}` | ADMIN | 201, 201, 200, 200, 200, 204 |
| Cálculo | `GET /calculo/receitas/{receitaId}/canais/{canalId}` | Sessão | 200 |
| Cálculo | `POST /calculo/receitas/{receitaId}/canais/{canalId}/simulacao` | Sessão | 200 |
| Cálculo | `PUT /calculo/receitas/{receitaId}/canais/{canalId}/preco-praticado` | ADMIN | 200 |
| Relatórios | `GET /relatorios/precos-por-canal` | Sessão | 200 |

## Importação CSV de ingredientes

Envie JSON com `csv` como texto UTF-8. Com `confirmar: false` ou sem esse campo, a API devolve uma prévia. Com `confirmar: true`, valida o mesmo conteúdo e tenta gravá-lo em uma única transação.

```json
{
  "csv": "nome;precoEmbalagem;quantidadeEmbalagem;unidadeEmbalagem\nLeite integral;5,49;1;l",
  "confirmar": false
}
```

A resposta 200 contém `validos` com `linha` e `ingrediente`, `erros` com `linha`, `campo` e `mensagem`, e `importados` com a quantidade efetivamente gravada. A primeira linha do arquivo é o cabeçalho. Erros no arquivo ou conflitos de nome retornam `importados: 0`. O escopo é o estabelecimento da sessão.

## Saúde, documentação e acesso público

`GET /health` retorna 200 com `{"status":"ok"}`. Em produção, `SWAGGER_ENABLED=true` habilita `/docs` e `/docs-json`.

A Fase 3 retirou a exposição pública de produtos e preços. O caminho anterior `GET /publico/{slug}/catalogo` retorna 404. A publicação de receitas saiu do painel e da API. Em `PATCH /canais/preferencias`, envie `{"canalPadraoId":"<uuid>"}` ou `{"canalPadraoId":null}` para selecionar o primeiro canal ativo.

## Fluxos autenticados da Fase 2

Durante a Fase 2, FastAPI e NestJS publicaram as mesmas 37 operações HTTP na comparação local. Com seeds fictícios em bancos separados, comparei as respostas de saúde, catálogo, login, troca de senha, estabelecimento, ingredientes, canais, cálculo, salvamento, simulação, relatório e indicadores. A comparação normalizou os IDs, tokens e horários gerados em cada execução.

- `POST /auth/login` recebe `{"email":"admin@salgados-demo.test","senha":"senha-ficticia-local"}` e entrega `accessToken`, `tokenType: "Bearer"`, `expiresIn: 3600` e `usuario`, com `precisaTrocarSenha` dentro de `usuario`. Credenciais inválidas retornam 401. O limite retorna 429 a partir da nona tentativa na janela.
- `PATCH /usuarios/me/senha` recebe `senhaAtual` e `senhaNova`, retorna 204 sem corpo, libera o usuário e invalida o token anterior. O primeiro acesso bloqueia as demais rotas internas com 403 e `codigo: "SenhaProvisoria"`.
- Listas paginadas usam `pagina` (padrão 1), `tamanho` (padrão 20, até 100) e `busca` quando suportada, com `itens`, `total`, `pagina` e `tamanho` na resposta. O cliente React lê `message` e dá preferência às mensagens de `detalhes` quando presentes.
- A simulação retorna 200, aceita pelo menos um ajuste e está disponível para `OPERADOR`. O salvamento do preço praticado exige `ADMIN` e recebe `{"valor":"3.50"}`. O indicador mensal registra cada salvamento no fuso America/Sao_Paulo.
- Em um banco novo, o seed da Fase 2 usa a mesma ficha fictícia do NestJS. A Coxinha de frango no iFood retorna `custoIngredientes: "68.34"`, `custoDiretoUnitario: "1.48"`, `precoSugerido: "4.13"` e `percentualMargemReal: "17.96"` ao preço de `"3.90"`. Ao gravar `"3.50"`, a margem é `"13.62"` e o equilíbrio é de `"1498"` unidades.
- `GET /canais?todos=true` inclui inativos. `GET /canais/{id}` permite consultar um canal inativo do mesmo estabelecimento. Simulação e relatórios usam canais ativos.
- A quantidade e o preço cadastrado de ingredientes são strings decimais sem zeros finais. O custo de referência usa seis casas e o preço praticado usa duas. O ponto de equilíbrio inclui a contribuição em dinheiro e unidades inteiras em texto, ou informa `pontoEquilibrio: null` e o motivo quando a contribuição não é positiva.
