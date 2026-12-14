import { ajudaTaxas, avisoTaxaZero } from '../lib/canais';
import { Select } from '../components/ui/Select';
import {
  Calculator,
  ChartNoAxesCombined,
  CircleDollarSign,
  FlaskConical,
  Package,
  Scale,
  Target,
} from 'lucide-react';
import { useState, type FormEvent } from 'react';
import { Link, useOutletContext, useSearchParams } from 'react-router-dom';
import { CompararCanais, SimularCenario } from '../components/Cenarios';
import { SituacaoMargem } from '../components/Rentabilidade';
import {
  Cabecalho,
  CabecalhoSecao,
  Campo,
  Erro,
  Estado,
  Metrica,
  Sucesso,
} from '../components/ui';
import type { ContextoGestao } from '../components/Layout';
import { useSessao } from '../hooks/sessao';
import { useAcao } from '../hooks/useAcao';
import { useConsulta } from '../hooks/useConsulta';
import { api } from '../lib/api';
import {
  decimalVisivel,
  exigirPositivo,
  moeda,
  percentual,
} from '../lib/formatos';
import type { Calculo, Canal, Receita } from '../types';

function PrecoEditavel({
  rota,
  preco,
  onSave,
}: {
  rota: string;
  preco: string | null;
  onSave(): void;
}) {
  const [valor, setValor] = useState(preco ? decimalVisivel(preco) : '');
  const acao = useAcao();
  async function salvar(e: FormEvent) {
    e.preventDefault();
    if (
      await acao.executar((token) =>
        api(`${rota}/preco-praticado`, {
          token,
          metodo: 'PUT',
          corpo: { valor: exigirPositivo(valor, 'Preço praticado', 2) },
        }),
      )
    )
      onSave();
  }
  return (
    <form
      className="form-inline preco-form"
      aria-busy={acao.ocupado}
      onSubmit={(e) => void salvar(e)}
    >
      <Campo titulo="Preço praticado (R$)">
        <input
          required
          inputMode="decimal"
          value={valor}
          onChange={(e) => setValor(e.target.value)}
          placeholder="0,00"
          aria-describedby={acao.erro ? 'erro-preco' : undefined}
          aria-invalid={Boolean(acao.erro) || undefined}
        />
      </Campo>
      <button className="botao" disabled={acao.ocupado}>
        {acao.ocupado ? 'Salvando…' : 'Salvar preço'}
      </button>
      <Erro id="erro-preco" mensagem={acao.erro} />
    </form>
  );
}

export function PrecificacaoPage() {
  const { sessao } = useSessao();
  const admin = sessao?.usuario.perfil === 'ADMIN';
  const estabelecimento = useOutletContext<ContextoGestao>();
  const [params, setParams] = useSearchParams();
  const [canalEscolhido, setCanalEscolhido] = useState('');
  const [status, setStatus] = useState('');
  const [cenario, setCenario] = useState<'simular' | 'comparar' | null>(null);
  const receitas = useConsulta<Receita[]>('/receitas', { todos: true });
  const canais = useConsulta<Canal[]>('/canais');
  const receita =
    receitas.dados?.find(({ id }) => id === params.get('receita')) ??
    receitas.dados?.[0];
  const canal =
    canais.dados?.find(({ id }) => id === canalEscolhido) ??
    canais.dados?.find(
      ({ id }) => id === estabelecimento.dados?.canalPadraoId,
    ) ??
    canais.dados?.[0];
  const rota =
    receita && canal
      ? `/calculo/receitas/${receita.id}/canais/${canal.id}`
      : null;
  const consulta = useConsulta<Calculo>(rota);
  const dado = consulta.dados;
  const impostos = estabelecimento.dados?.configuracao?.percentualImpostos;

  return (
    <>
      <Cabecalho
        titulo="Precificação"
        descricao="Calcule preços de venda e acompanhe a rentabilidade de cada canal."
      />
      <section
        className="painel painel-interno painel-contexto"
        aria-label="Receita e canal de precificação"
      >
        <Estado
          carregando={
            receitas.carregando ||
            canais.carregando ||
            estabelecimento.carregando
          }
          erro={receitas.erro ?? canais.erro}
          tentar={() => {
            receitas.recarregar();
            canais.recarregar();
          }}
        >
          {!receita || !canal ? (
            <div className="estado">
              <p>
                {receita
                  ? 'Configure um canal de venda para calcular o preço.'
                  : 'Cadastre uma receita para começar a calcular seus preços.'}
              </p>
              <Link
                className="botao botao-sec"
                to={receita ? '/configuracoes' : '/receitas'}
              >
                {receita ? 'Abrir configurações' : 'Abrir receitas'}
              </Link>
            </div>
          ) : (
            <div className="contexto-preco">
              <div className="linha-campos">
                <Select
                  label="Receita"
                  searchable
                  value={receita.id}
                  options={
                    receitas.dados?.map(({ id, nome }) => ({
                      value: id,
                      label: nome,
                    })) ?? []
                  }
                  onChange={(value) => {
                    setParams({ receita: value });
                    setStatus('');
                    setCenario(null);
                  }}
                />
                <Select
                  label="Canal de venda"
                  value={canal.id}
                  options={
                    canais.dados?.map(({ id, nome }) => ({
                      value: id,
                      label: nome,
                    })) ?? []
                  }
                  onChange={(value) => {
                    setCanalEscolhido(value);
                    setStatus('');
                    setCenario(null);
                  }}
                />
              </div>
              <div className="acoes-cenarios">
                <button
                  className="botao botao-sec"
                  type="button"
                  disabled={!dado}
                  onClick={() => setCenario('simular')}
                >
                  <FlaskConical size={17} aria-hidden="true" />
                  Simular cenário
                </button>
                <button
                  className="botao botao-sec"
                  type="button"
                  onClick={() => setCenario('comparar')}
                >
                  <ChartNoAxesCombined size={17} aria-hidden="true" />
                  Comparar canais
                </button>
              </div>
            </div>
          )}
        </Estado>
      </section>
      {status && <Sucesso mensagem={status} />}
      {cenario === 'comparar' && receita && canais.dados && (
        <CompararCanais
          receita={receita}
          canais={canais.dados}
          fechar={() => setCenario(null)}
        />
      )}
      {rota && (
        <Estado
          carregando={consulta.carregando}
          erro={consulta.erro}
          tentar={consulta.recarregar}
        >
          {dado && receita && (
            <>
              {dado.canal.taxaNaoConfigurada && (
                <p className="aviso" role="status">
                  {avisoTaxaZero}
                </p>
              )}
              {[
                receita.custoEmbalagem,
                receita.custoGasEnergia,
                receita.custoMaoDeObra,
              ].some((valor) => !/[1-9]/u.test(valor)) && (
                <p className="aviso" role="status">
                  Custos de embalagem, gás ou mão de obra não informados: o
                  preço sugerido pode estar subestimado.
                </p>
              )}
              <section className="metricas" aria-label="Resumo de precificação">
                <Metrica
                  titulo="Custo por unidade"
                  valor={moeda(dado.custoDiretoUnitario)}
                  icone={<Package size={18} />}
                  detalhe="Produção e insumos por unidade"
                />
                <Metrica
                  titulo="Preço sugerido"
                  valor={moeda(dado.precoSugerido)}
                  icone={<Calculator size={18} />}
                  detalhe={`Para atingir a meta de ${percentual(dado.percentualMargemAlvo)}`}
                  destaque
                />
                <Metrica
                  titulo="Preço praticado"
                  valor={
                    dado.precoPraticado === null
                      ? 'Sem preço'
                      : moeda(dado.precoPraticado)
                  }
                  icone={<CircleDollarSign size={18} />}
                  detalhe="Valor que você cobra neste canal"
                />
                <Metrica
                  titulo="Margem real"
                  valor={
                    dado.percentualMargemReal === null
                      ? 'Sem preço'
                      : percentual(dado.percentualMargemReal)
                  }
                  icone={<Target size={18} />}
                  detalhe={
                    <SituacaoMargem
                      margem={dado.percentualMargemReal}
                      meta={dado.percentualMargemAlvo}
                    />
                  }
                />
              </section>
              <div className="grade-paineis grade-preco">
                <section className="painel painel-interno">
                  <CabecalhoSecao
                    titulo="Composição de custos"
                    descricao="Valores do lote e percentuais aplicados sobre a venda."
                  />
                  <dl className="detalhes">
                    <div>
                      <dt>Ingredientes do lote</dt>
                      <dd>{moeda(dado.custoIngredientes)}</dd>
                    </div>
                    <div>
                      <dt>Embalagem do lote</dt>
                      <dd>{moeda(receita.custoEmbalagem)}</dd>
                    </div>
                    <div>
                      <dt>Gás e energia do lote</dt>
                      <dd>{moeda(receita.custoGasEnergia)}</dd>
                    </div>
                    <div>
                      <dt>Mão de obra do lote</dt>
                      <dd>{moeda(receita.custoMaoDeObra)}</dd>
                    </div>
                    <div>
                      <dt>Rendimento após perdas</dt>
                      <dd>{decimalVisivel(dado.rendimentoReal)} un.</dd>
                    </div>
                    <div>
                      <dt>Despesas fixas sobre a venda</dt>
                      <dd>{percentual(dado.percentualDespesasFixas)}</dd>
                    </div>
                    {impostos !== undefined && (
                      <div>
                        <dt>Impostos</dt>
                        <dd>{percentual(impostos)}</dd>
                      </div>
                    )}
                    <div>
                      <dt>Comissão</dt>
                      <dd>{percentual(dado.canal.comissao)}</dd>
                    </div>
                    <div>
                      <dt>Taxa de pagamento</dt>
                      <dd>{percentual(dado.canal.taxaPagamento)}</dd>
                    </div>
                    <div>
                      <dt>Taxa de entrega</dt>
                      <dd>{percentual(dado.canal.taxaEntrega)}</dd>
                    </div>
                    <div>
                      <dt>Taxa total do canal</dt>
                      <dd>{percentual(dado.canal.taxaTotal)}</dd>
                    </div>
                  </dl>
                  <p className="texto-suave">{ajudaTaxas}</p>
                </section>
                <section className="painel painel-interno">
                  <CabecalhoSecao
                    titulo="Resultado da precificação"
                    descricao="Rentabilidade com base no preço praticado neste canal."
                  />
                  <dl className="detalhes">
                    <div>
                      <dt>Lucro por unidade</dt>
                      <dd>
                        {dado.lucroUnitario === null
                          ? 'Sem preço'
                          : moeda(dado.lucroUnitario)}
                      </dd>
                    </div>
                    <div>
                      <dt>Margem desejada</dt>
                      <dd>{percentual(dado.percentualMargemAlvo)}</dd>
                    </div>
                  </dl>
                  <div className="equilibrio">
                    <Scale size={20} aria-hidden="true" />
                    <div>
                      <h3>Ponto de equilíbrio mensal</h3>
                      <strong>
                        {dado.pontoEquilibrio
                          ? `${decimalVisivel(dado.pontoEquilibrio.unidadesPorMes)} un.`
                          : 'Não calculado'}
                      </strong>
                      <p>
                        {dado.pontoEquilibrio
                          ? `Se você vendesse só este produto neste canal, precisaria vender ${decimalVisivel(dado.pontoEquilibrio.unidadesPorMes)} unidades por mês para cobrir as despesas fixas${dado.canal.mensalidade ? ' e a mensalidade do canal' : ''}.`
                          : (dado.motivoSemEquilibrio ??
                            'Cadastre um preço praticado para calcular a estimativa.')}
                      </p>
                    </div>
                  </div>
                  {admin && (
                    <PrecoEditavel
                      key={`${rota}:${dado.precoPraticado}`}
                      rota={rota}
                      preco={dado.precoPraticado}
                      onSave={() => {
                        setStatus('Preço praticado salvo.');
                        consulta.recarregar();
                      }}
                    />
                  )}
                </section>
              </div>
              {cenario === 'simular' && (
                <SimularCenario
                  receita={receita}
                  calculo={dado}
                  rota={rota}
                  fechar={() => setCenario(null)}
                />
              )}
            </>
          )}
        </Estado>
      )}
    </>
  );
}
