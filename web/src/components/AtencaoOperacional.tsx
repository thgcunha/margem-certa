import { CircleCheck, CircleDollarSign, TriangleAlert } from 'lucide-react';
import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { useSessao } from '../hooks/sessao';
import { api, ErroApi, listarTodos } from '../lib/api';
import { moeda, percentual } from '../lib/formatos';
import type { Calculo, Receita, Relatorio } from '../types';
import { CabecalhoSecao, Estado } from './ui';

const limiteDeItens = 3;

async function buscarPrecosAbaixo(
  relatorio: Relatorio,
  token: string,
  signal: AbortSignal,
) {
  const opcoes = { token, signal };
  const receitas = await listarTodos<Receita>('/receitas', opcoes);
  const pares = relatorio.canais
    .filter(({ precosAbaixoDaMeta }) => precosAbaixoDaMeta > 0)
    .flatMap(({ canalId }) =>
      receitas.map((receita) => ({ receita, canalId })),
    );
  const meta = Number(relatorio.percentualMargemAlvo);
  const itens = [];
  const tamanhoDoLote = 6;

  for (let inicio = 0; inicio < pares.length; inicio += tamanhoDoLote) {
    signal.throwIfAborted();
    const resultados = await Promise.allSettled(
      pares
        .slice(inicio, inicio + tamanhoDoLote)
        .map(async ({ receita, canalId }) => {
          const calculo = await api<Calculo>(
            `/calculo/receitas/${receita.id}/canais/${canalId}`,
            opcoes,
          );
          const { precoPraticado, percentualMargemReal } = calculo;
          if (
            precoPraticado === null ||
            percentualMargemReal === null ||
            Number(percentualMargemReal) >= meta
          )
            return null;
          return {
            receita: receita.nome,
            calculo,
            precoPraticado,
            percentualMargemReal,
          };
        }),
    );
    for (const resultado of resultados) {
      if (resultado.status === 'fulfilled') {
        if (resultado.value) itens.push(resultado.value);
      } else if (
        resultado.reason instanceof ErroApi &&
        resultado.reason.status === 401
      ) {
        throw resultado.reason;
      }
    }
  }

  return itens.sort(
    (a, b) => Number(a.percentualMargemReal) - Number(b.percentualMargemReal),
  );
}

function ListaPrecosAbaixo({
  dados,
  total,
}: {
  dados: Relatorio;
  total: number;
}) {
  const { sessao, sair } = useSessao();
  const token = sessao?.accessToken;
  const [itens, setItens] =
    useState<Awaited<ReturnType<typeof buscarPrecosAbaixo>>>();

  useEffect(() => {
    if (!token) return;
    const controller = new AbortController();
    void buscarPrecosAbaixo(dados, token, controller.signal)
      .then((precos) => {
        if (!controller.signal.aborted) setItens(precos);
      })
      .catch((erro: unknown) => {
        if (controller.signal.aborted) return;
        if (erro instanceof ErroApi && erro.status === 401) sair();
        setItens([]);
      });
    return () => controller.abort();
  }, [dados, sair, token]);

  return (
    <>
      {!itens && <p role="status">Buscando os preços para revisar…</p>}
      {itens && itens.length < total && (
        <p role="status">Alguns preços não puderam ser detalhados agora.</p>
      )}
      {itens && itens.length > 0 && (
        <ul
          className="atencao-precos"
          role="list"
          aria-label="Preços abaixo da meta"
        >
          {itens
            .slice(0, limiteDeItens)
            .map(
              ({ receita, calculo, precoPraticado, percentualMargemReal }) => {
                const { receitaId, canal, precoSugerido } = calculo;
                const id = `atencao-preco-${receitaId}-${canal.id}`;
                const params = new URLSearchParams({
                  receita: receitaId,
                  canal: canal.id,
                });
                return (
                  <li key={id}>
                    <div>
                      <p id={id}>
                        <strong>
                          {receita} · {canal.nome}
                        </strong>{' '}
                        — margem {percentual(percentualMargemReal)} (meta{' '}
                        {percentual(dados.percentualMargemAlvo)})
                      </p>
                      {Number(percentualMargemReal) < 0 && (
                        <span className="etiqueta etiqueta-vermelha">
                          Prejuízo
                        </span>
                      )}
                      <p>
                        Preço sugerido: {moeda(precoSugerido)} · você cobra:{' '}
                        {moeda(precoPraticado)}
                      </p>
                    </div>
                    <Link
                      className="botao botao-sec"
                      to={`/precificacao?${params}`}
                      aria-describedby={id}
                    >
                      Corrigir preço
                    </Link>
                  </li>
                );
              },
            )}
        </ul>
      )}
      {total > limiteDeItens && (
        <Link to="/relatorios" className="atencao-ver-todos">
          Ver todos nos relatórios
        </Link>
      )}
    </>
  );
}

export function AtencaoOperacional({
  consulta,
  abaixo,
  precos,
}: {
  consulta: {
    dados?: Relatorio;
    carregando: boolean;
    erro?: string;
    recarregar(): void;
  };
  abaixo: number;
  precos: number;
}) {
  const { dados, carregando, erro, recarregar } = consulta;
  const menorMargem =
    abaixo === 0
      ? dados?.canais.reduce<Relatorio['canais'][number] | undefined>(
          (menor, canal) => {
            if (canal.percentualMargemMedia === null) return menor;
            return !menor ||
              Number(canal.percentualMargemMedia) <
                Number(menor.percentualMargemMedia)
              ? canal
              : menor;
          },
          undefined,
        )
      : undefined;

  return (
    <section
      className={`painel painel-interno painel-atencao${abaixo > 0 ? ' painel-atencao-alerta' : ''}`}
      aria-label="Atenção operacional"
    >
      <CabecalhoSecao titulo="Atenção operacional" />
      <Estado carregando={carregando} erro={erro} tentar={recarregar}>
        {dados &&
          (abaixo > 0 ? (
            <>
              <div className="atencao-chamada" role="alert">
                <TriangleAlert size={22} aria-hidden="true" />
                <h3>
                  {abaixo} {abaixo === 1 ? 'preço' : 'preços'} abaixo da meta
                </h3>
              </div>
              <ListaPrecosAbaixo dados={dados} total={abaixo} />
            </>
          ) : (
            <div className="atencao-corpo">
              <span className="atencao-icone" aria-hidden="true">
                {precos > 0 ? (
                  <CircleCheck size={20} />
                ) : (
                  <CircleDollarSign size={20} />
                )}
              </span>
              <div>
                <h3>
                  {precos > 0 ? 'Preços dentro da meta' : 'Preços pendentes'}
                </h3>
                <p>
                  {precos > 0
                    ? 'Os preços analisados atingem a margem desejada.'
                    : 'Registre um preço praticado para acompanhar a margem.'}
                </p>
              </div>
            </div>
          ))}
        {menorMargem && (
          <dl className="detalhes atencao-detalhe">
            <div>
              <dt>Menor margem média · {menorMargem.nome}</dt>
              <dd>{percentual(menorMargem.percentualMargemMedia)}</dd>
            </div>
          </dl>
        )}
      </Estado>
    </section>
  );
}
