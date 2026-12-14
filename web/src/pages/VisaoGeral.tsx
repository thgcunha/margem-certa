import {
  ArrowRight,
  Boxes,
  Calculator,
  ChefHat,
  CircleDollarSign,
  ListChecks,
  TriangleAlert,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import { AtencaoOperacional } from '../components/AtencaoOperacional';
import { Cabecalho, CabecalhoSecao, Estado, Metrica } from '../components/ui';
import { GraficoMargens, resumoRelatorio } from '../components/Rentabilidade';
import { useConsulta } from '../hooks/useConsulta';
import { useSessao } from '../hooks/sessao';
import type { Ingrediente, Pagina, Receita, Relatorio } from '../types';

const atalhos = [
  {
    titulo: 'Consultar ingredientes',
    descricao: 'Preços de compra e histórico',
    rota: '/ingredientes',
    Icone: Boxes,
  },
  {
    titulo: 'Abrir receitas',
    descricao: 'Fichas técnicas e rendimentos',
    rota: '/receitas',
    Icone: ChefHat,
  },
  {
    titulo: 'Ver relatórios',
    descricao: 'Preços e margens por canal',
    rota: '/relatorios',
    Icone: ListChecks,
  },
];

function volume(
  consulta: { carregando: boolean; erro?: string },
  valor?: number,
) {
  if (consulta.carregando) return '…';
  if (consulta.erro) return 'Indisponível';
  return valor ?? '—';
}

export function VisaoGeralPage() {
  const { sessao } = useSessao();
  const admin = sessao?.usuario.perfil === 'ADMIN';
  const uso = useConsulta<{
    ultimoAcessoEm: string | null;
    precosSalvosNoMes: number;
    receitas: number;
    ingredientes: number;
  }>(admin ? '/estabelecimentos/atual/indicadores' : null);
  const ingredientes = useConsulta<Pagina<Ingrediente>>(
    '/ingredientes?tamanho=1',
  );
  const receitas = useConsulta<Pagina<Receita>>('/receitas?tamanho=1');
  const relatorio = useConsulta<Relatorio>('/relatorios/precos-por-canal');
  const dados = relatorio.dados;
  const resumo = dados && resumoRelatorio(dados);

  return (
    <>
      <Cabecalho
        titulo="Visão geral"
        descricao="Acompanhe os custos, preços e margens praticadas no seu negócio."
        acao={
          <Link className="botao" to="/precificacao">
            <Calculator size={17} aria-hidden="true" />
            Precificar receita
          </Link>
        }
      />
      <section className="metricas" aria-label="Resumo do estabelecimento">
        <Metrica
          titulo="Ingredientes"
          valor={volume(ingredientes, ingredientes.dados?.total)}
          icone={<Boxes size={18} />}
          detalhe="Insumos cadastrados"
        />
        <Metrica
          titulo="Receitas"
          valor={volume(receitas, receitas.dados?.total)}
          icone={<ChefHat size={18} />}
          detalhe="Fichas técnicas cadastradas"
        />
        <Metrica
          titulo="Preços praticados"
          valor={volume(relatorio, resumo?.precos)}
          icone={<CircleDollarSign size={18} />}
          detalhe="Valores de venda por canal"
        />
        <Metrica
          titulo="Abaixo da meta"
          valor={
            <span
              className={(resumo?.abaixo ?? 0) > 0 ? 'texto-perigo' : undefined}
            >
              {volume(relatorio, resumo?.abaixo)}
            </span>
          }
          icone={<TriangleAlert size={18} />}
          detalhe="Preços com margem a revisar"
        />
      </section>
      {(ingredientes.erro || receitas.erro) && (
        <div className="aviso aviso-compacto" role="status">
          <span>Algumas contagens estão indisponíveis.</span>
          <button
            type="button"
            className="botao botao-sec"
            onClick={() => {
              if (ingredientes.erro) ingredientes.recarregar();
              if (receitas.erro) receitas.recarregar();
            }}
          >
            Tentar novamente
          </button>
        </div>
      )}
      <div className="grade-paineis">
        <section className="painel painel-interno painel-rentabilidade">
          <CabecalhoSecao
            titulo="Rentabilidade por canal"
            descricao="Margem média calculada sobre os preços praticados."
          />
          <Estado
            carregando={relatorio.carregando}
            erro={relatorio.erro}
            tentar={relatorio.recarregar}
          >
            {dados && (
              <GraficoMargens
                canais={dados.canais}
                meta={dados.percentualMargemAlvo}
              />
            )}
          </Estado>
        </section>
        <AtencaoOperacional
          consulta={relatorio}
          abaixo={resumo?.abaixo ?? 0}
          precos={resumo?.precos ?? 0}
        />
      </div>
      <section className="painel painel-interno painel-atalhos">
        <CabecalhoSecao titulo="Ações rápidas" />
        <div className="atalhos">
          {atalhos.map(({ titulo, descricao, rota, Icone }) => (
            <Link to={rota} key={rota}>
              <span className="atalho-icone" aria-hidden="true">
                <Icone size={19} />
              </span>
              <span>
                <strong>{titulo}</strong>
                <small>{descricao}</small>
              </span>
              <ArrowRight size={16} aria-hidden="true" />
            </Link>
          ))}
        </div>
      </section>
      {admin && (
        <section className="painel painel-interno">
          <CabecalhoSecao
            titulo="Indicadores de uso"
            descricao="Os preços salvos contam as gravações deste mês."
          />
          <Estado
            carregando={uso.carregando}
            erro={uso.erro}
            tentar={uso.recarregar}
          >
            {uso.dados && (
              <dl className="detalhes">
                <div>
                  <dt>Último acesso</dt>
                  <dd>
                    {uso.dados.ultimoAcessoEm
                      ? new Date(uso.dados.ultimoAcessoEm).toLocaleString(
                          'pt-BR',
                          { timeZone: 'America/Sao_Paulo' },
                        )
                      : 'Sem registro'}
                  </dd>
                </div>
                <div>
                  <dt>Preços salvos neste mês</dt>
                  <dd>{uso.dados.precosSalvosNoMes}</dd>
                </div>
                <div>
                  <dt>Receitas</dt>
                  <dd>{uso.dados.receitas}</dd>
                </div>
                <div>
                  <dt>Ingredientes</dt>
                  <dd>{uso.dados.ingredientes}</dd>
                </div>
              </dl>
            )}
          </Estado>
        </section>
      )}
    </>
  );
}
