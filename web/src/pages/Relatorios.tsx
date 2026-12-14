import { ajudaTaxas, avisoTaxaZero } from '../lib/canais';
import {
  ChartNoAxesCombined,
  CircleDollarSign,
  Target,
  TriangleAlert,
} from 'lucide-react';
import {
  Cabecalho,
  CabecalhoSecao,
  Estado,
  Metrica,
  Tabela,
} from '../components/ui';
import {
  GraficoMargens,
  resumoRelatorio,
  SituacaoMargem,
} from '../components/Rentabilidade';
import { useConsulta } from '../hooks/useConsulta';
import { moeda, percentual } from '../lib/formatos';
import type { Relatorio } from '../types';

export function RelatoriosPage() {
  const consulta = useConsulta<Relatorio>('/relatorios/precos-por-canal');
  const dados = consulta.dados;
  const resumo = dados && resumoRelatorio(dados);
  const comMargem =
    dados?.canais.filter(
      ({ percentualMargemMedia }) => percentualMargemMedia !== null,
    ) ?? [];
  const melhor = comMargem.reduce<number | undefined>(
    (atual, canal) =>
      Math.max(atual ?? -Infinity, Number(canal.percentualMargemMedia)),
    undefined,
  );
  const destaques = comMargem.filter(
    (canal) => Number(canal.percentualMargemMedia) === melhor,
  );
  return (
    <>
      <Cabecalho
        titulo="Relatórios"
        descricao="Acompanhe a margem dos preços praticados e compare os canais de venda."
      />
      <Estado
        carregando={consulta.carregando}
        erro={consulta.erro}
        tentar={consulta.recarregar}
        vazio={
          dados?.canais.length === 0
            ? 'Ainda não há canais cadastrados.'
            : undefined
        }
      >
        {dados && resumo && (
          <>
            <section
              className="metricas"
              aria-label="Resumo dos preços por canal"
            >
              <Metrica
                titulo="Preços abaixo da meta"
                valor={
                  <span
                    className={resumo.abaixo > 0 ? 'texto-perigo' : undefined}
                  >
                    {resumo.abaixo}
                  </span>
                }
                icone={<TriangleAlert size={18} />}
                detalhe="Registros de preço a revisar"
              />
              <Metrica
                titulo="Meta de margem"
                valor={percentual(dados.percentualMargemAlvo)}
                icone={<Target size={18} />}
                detalhe="Meta configurada no estabelecimento"
              />
              <Metrica
                titulo="Preços praticados"
                valor={resumo.precos}
                icone={<CircleDollarSign size={18} />}
                detalhe="Soma dos preços por canal"
              />
              <Metrica
                titulo="Canais com preço"
                valor={resumo.canais}
                icone={<ChartNoAxesCombined size={18} />}
                detalhe={`De ${dados.canais.length} canais cadastrados`}
              />
            </section>
            {dados.canais.some(
              ({ taxaNaoConfigurada }) => taxaNaoConfigurada,
            ) && (
              <p className="aviso" role="status">
                {avisoTaxaZero} {ajudaTaxas}
              </p>
            )}
            <div className="grade-paineis">
              <section className="painel painel-interno">
                <CabecalhoSecao
                  titulo="Margem média por canal"
                  descricao="Calculada sobre os preços praticados. A linha pontilhada indica a meta."
                />
                <GraficoMargens
                  canais={dados.canais}
                  meta={dados.percentualMargemAlvo}
                />
              </section>
              <section className="painel painel-interno painel-atencao">
                <CabecalhoSecao titulo="Maior margem média" />
                {destaques.length ? (
                  <div className="atencao-corpo">
                    <span className="atencao-icone" aria-hidden="true">
                      <ChartNoAxesCombined size={20} />
                    </span>
                    <div>
                      <h3>{destaques.map(({ nome }) => nome).join(', ')}</h3>
                      <p>
                        {percentual(destaques[0]?.percentualMargemMedia)} nos
                        preços praticados.
                      </p>
                    </div>
                  </div>
                ) : (
                  <p className="texto-suave">
                    Disponível após cadastrar preços.
                  </p>
                )}
              </section>
            </div>
            <section className="painel">
              <div className="painel-titulo">
                <CabecalhoSecao titulo="Detalhamento por canal" />
              </div>
              <Tabela titulo="Detalhamento dos preços praticados por canal">
                <thead>
                  <tr>
                    <th scope="col">Canal</th>
                    <th scope="col" className="numero">
                      Receitas com preço
                    </th>
                    <th scope="col" className="numero">
                      Preço médio
                    </th>
                    <th scope="col" className="numero">
                      Margem média
                    </th>
                    <th scope="col" className="numero">
                      Preços abaixo da meta
                    </th>
                    <th scope="col">Situação da média</th>
                  </tr>
                </thead>
                <tbody>
                  {dados.canais.map((canal) => (
                    <tr key={canal.canalId}>
                      <th scope="row">
                        {canal.nome}
                        {canal.taxaNaoConfigurada && (
                          <small className="etiqueta etiqueta-amarela">
                            Taxa não configurada
                          </small>
                        )}
                      </th>
                      <td className="numero">
                        {canal.quantidadeReceitasComPreco}
                      </td>
                      <td className="numero">
                        {canal.precoMedio === null
                          ? 'Sem preço'
                          : moeda(canal.precoMedio)}
                      </td>
                      <td className="numero">
                        {canal.percentualMargemMedia === null
                          ? 'Sem preço'
                          : percentual(canal.percentualMargemMedia)}
                      </td>
                      <td className="numero">{canal.precosAbaixoDaMeta}</td>
                      <td>
                        <SituacaoMargem
                          margem={canal.percentualMargemMedia}
                          meta={dados.percentualMargemAlvo}
                        />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </Tabela>
            </section>
          </>
        )}
      </Estado>
    </>
  );
}
