import { CircleCheck, TriangleAlert } from 'lucide-react';
import type { CSSProperties } from 'react';
import { percentual } from '../lib/formatos';
import type { CanalRelatorio, Relatorio } from '../types';

export function resumoRelatorio(dados: Relatorio) {
  return dados.canais.reduce(
    (resumo, canal) => ({
      abaixo: resumo.abaixo + canal.precosAbaixoDaMeta,
      precos: resumo.precos + canal.quantidadeReceitasComPreco,
      canais: resumo.canais + (canal.quantidadeReceitasComPreco > 0 ? 1 : 0),
    }),
    { abaixo: 0, precos: 0, canais: 0 },
  );
}

export function SituacaoMargem({
  margem,
  meta,
}: {
  margem: string | null;
  meta: string;
}) {
  if (margem === null) return <span className="etiqueta">Sem preço</span>;
  const abaixo = Number(margem) < Number(meta);
  return (
    <span
      className={`etiqueta ${abaixo ? 'etiqueta-vermelha' : 'etiqueta-verde'}`}
    >
      {abaixo ? (
        <TriangleAlert size={13} aria-hidden="true" />
      ) : (
        <CircleCheck size={13} aria-hidden="true" />
      )}
      {abaixo ? 'Abaixo da meta' : 'Na meta ou acima'}
    </span>
  );
}

export function GraficoMargens({
  canais,
  meta,
}: {
  canais: CanalRelatorio[];
  meta: string;
}) {
  const valores = canais.flatMap(({ percentualMargemMedia }) =>
    percentualMargemMedia === null ? [] : [Number(percentualMargemMedia)],
  );
  if (valores.length === 0)
    return (
      <p className="estado">
        Cadastre preços praticados para comparar as margens por canal.
      </p>
    );

  const alvo = Number(meta);
  const minimo = Math.min(0, Math.floor(Math.min(...valores) / 25) * 25);
  const maximo = Math.max(75, Math.ceil(Math.max(alvo, ...valores) / 25) * 25);
  const amplitude = maximo - minimo;
  const posicao = (valor: number) => ((valor - minimo) / amplitude) * 100;
  const zero = posicao(0);
  const marco = posicao(alvo);
  const escala = Number.isInteger(amplitude / 2)
    ? [minimo, minimo + amplitude / 2, maximo]
    : [minimo, maximo];

  return (
    <figure className="grafico">
      <figcaption className="grafico-legenda">
        <span>
          <i aria-hidden="true" />
          Margem média praticada
        </span>
        <span>
          <i className="grafico-legenda-meta" aria-hidden="true" />
          Meta de {percentual(meta)}
        </span>
      </figcaption>
      <ul className="grafico-linhas">
        {[...canais]
          .sort((a, b) => {
            if (a.percentualMargemMedia === null)
              return b.percentualMargemMedia === null ? 0 : 1;
            if (b.percentualMargemMedia === null) return -1;
            return (
              Number(b.percentualMargemMedia) - Number(a.percentualMargemMedia)
            );
          })
          .map(({ canalId, nome, percentualMargemMedia }) => {
            const valor =
              percentualMargemMedia === null
                ? null
                : Number(percentualMargemMedia);
            const barra = valor === null ? 0 : posicao(valor);
            const abaixo = valor !== null && valor < alvo;
            return (
              <li key={canalId} className="grafico-linha">
                <span className="grafico-canal">{nome}</span>
                <div
                  className="grafico-trilha"
                  aria-hidden="true"
                  style={
                    {
                      '--zero': `${zero}%`,
                      '--meta': `${marco}%`,
                    } as CSSProperties
                  }
                >
                  {valor !== null && (
                    <span
                      className={`grafico-barra ${abaixo ? 'grafico-abaixo' : ''}`}
                      style={{
                        left: `${Math.min(zero, barra)}%`,
                        width: `${Math.abs(barra - zero)}%`,
                      }}
                    />
                  )}
                  <span className="grafico-linha-zero" />
                  <span className="grafico-meta" />
                </div>
                <strong className="grafico-valor">
                  {percentualMargemMedia === null
                    ? 'Sem preço'
                    : percentual(percentualMargemMedia)}
                </strong>
                {abaixo && <span className="so-leitor">Abaixo da meta</span>}
              </li>
            );
          })}
      </ul>
      <div className="grafico-escala" aria-hidden="true">
        <div>
          {escala.map((valor) => (
            <span key={valor}>{valor}%</span>
          ))}
        </div>
      </div>
    </figure>
  );
}
