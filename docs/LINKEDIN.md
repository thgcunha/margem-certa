# Rascunhos de posts para o LinkedIn

## Post 1 — Projeto de portfólio em Python

Desenvolvi uma versão em Python de um sistema de precificação para pequenos negócios de alimentação que já tinha implementado com NestJS e Prisma.

O projeto usa FastAPI, SQLAlchemy, Pydantic, PostgreSQL e Alembic, com React no painel. Um dos desafios foi manter o contrato HTTP enquanto adaptava as consultas e as regras de negócio à nova stack.

No cálculo de custos e margens, usei `Decimal` e escrevi testes com valores conhecidos. Também incluí testes HTTP com PostgreSQL para verificar autenticação, permissões e isolamento entre estabelecimentos.

É um projeto de portfólio voltado ao meu desenvolvimento como backend Python. O código, as instruções para executar localmente e o guia de decisões estão no GitHub.

https://github.com/thgcunha/margem-certa

#Python #FastAPI #PostgreSQL #Backend #Portfolio

## Post 2 — Da planilha ao alerta de margem

O que acontece com o preço de venda quando o fornecedor aumenta o custo de um ingrediente?

Esse problema motivou uma evolução do meu projeto de precificação em Python. Implementei importação de CSV e XLSX com validação por linha, leitura de NF-e com prévia de preços e registro de alterações em ingredientes e margens.

Um exemplo dos testes usa uma embalagem de farinha de 5 kg. Se uma compra fictícia de 2,5 kg custar R$ 250, o sistema propõe R$ 500 como custo equivalente da embalagem cadastrada. A confirmação registra o preço, seu histórico e os alertas quando a margem cruza a meta para baixo.

As regras de cálculo também alimentam a exportação de relatórios em PDF e Excel e um comando de recálculo diário.

O projeto está disponível para execução local, com Docker e testes automatizados.

https://github.com/thgcunha/margem-certa

#Python #Automacao #FastAPI #SQLAlchemy #PostgreSQL
