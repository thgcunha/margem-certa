import { useState } from 'react';
import { useAcao } from '../hooks/useAcao';
import { useConsulta } from '../hooks/useConsulta';
import { api, rotaPaginada } from '../lib/api';
import { decimalVisivel, moeda } from '../lib/formatos';
import type { Pagina, Receita } from '../types';
import { Campo, Erro, Estado, Janela, Paginacao, Tabela } from './ui';

interface Versao {
  receitaId: string;
  numero: number;
  nome: string;
  acao: 'INICIAL' | 'CRIACAO' | 'EDICAO' | 'RESTAURACAO' | 'EXCLUSAO';
  autorNome: string | null;
  registradoEm: string;
  versaoOrigem: number | null;
}

interface ItemHistorico {
  ingredienteId: string;
  nome: string;
  quantidadeUsada: string;
  unidadeUsada: string;
  fatorCorrecao: string;
  precoEmbalagem: string;
  quantidadeEmbalagem: string;
  unidadeEmbalagem: string;
}

const campos = {
  nome: 'Nome',
  descricao: 'Descrição',
  rendimentoTeorico: 'Rendimento teórico',
  percentualPerda: 'Perda (%)',
  custoEmbalagem: 'Embalagem do lote',
  custoGasEnergia: 'Gás e energia do lote',
  custoMaoDeObra: 'Mão de obra do lote',
};
type CampoFicha = keyof typeof campos;
type Custos = {
  custoDiretoUnitario: string;
  custoDiretoTotal: string;
  rendimentoReal: string;
};
interface Detalhe extends Versao {
  ficha: Record<CampoFicha, string | null> & { itens: ItemHistorico[] };
  custos: Custos;
}
interface Comparacao {
  campos: {
    campo: CampoFicha;
    anterior: string | null;
    posterior: string | null;
  }[];
  itens: {
    ingredienteId: string;
    anterior: ItemHistorico | null;
    posterior: ItemHistorico | null;
  }[];
  custosAnteriores: Custos;
  custosPosteriores: Custos;
  variacaoCustoDiretoUnitario: string;
}

const acoes = {
  INICIAL: 'Registro inicial',
  CRIACAO: 'Criação',
  EDICAO: 'Edição',
  RESTAURACAO: 'Restauração',
  EXCLUSAO: 'Exclusão',
};

function valorCampo(campo: CampoFicha, valor: string | null) {
  if (campo.startsWith('custo')) return moeda(valor);
  if (campo === 'rendimentoTeorico' || campo === 'percentualPerda')
    return decimalVisivel(valor);
  return valor ?? '—';
}

function descreverItem(item: ItemHistorico | null) {
  if (!item) return '—';
  return `${item.nome} · ${decimalVisivel(item.quantidadeUsada)} ${item.unidadeUsada} · fator ${decimalVisivel(item.fatorCorrecao)} · ${moeda(item.precoEmbalagem)} / ${decimalVisivel(item.quantidadeEmbalagem)} ${item.unidadeEmbalagem}`;
}

export function HistoricoReceita({
  receita,
  admin,
  fechar,
  aoRestaurar,
}: {
  receita?: Receita;
  admin: boolean;
  fechar(): void;
  aoRestaurar(): void;
}) {
  const [pagina, setPagina] = useState(1);
  const [selecionada, setSelecionada] = useState<Versao>();
  const [compararCom, setCompararCom] = useState('');
  const [alvo, setAlvo] = useState<number>();
  const [confirmar, setConfirmar] = useState(false);
  const caminho = receita
    ? `/receitas/${receita.id}/versoes`
    : '/receitas/auditoria';
  const lista = useConsulta<Pagina<Versao> & { versaoAtual?: number }>(
    rotaPaginada(caminho, pagina, ''),
  );
  const rotaVersao = selecionada
    ? `/receitas/${selecionada.receitaId}/versoes/${selecionada.numero}`
    : null;
  const detalhe = useConsulta<Detalhe>(rotaVersao);
  const ficha = detalhe.dados?.ficha;
  const comparacao = useConsulta<Comparacao>(
    rotaVersao && alvo ? `${rotaVersao}/comparar/${alvo}` : null,
  );
  const acao = useAcao();
  const atual = lista.dados?.versaoAtual;

  function selecionar(versao: Versao) {
    setSelecionada(versao);
    setAlvo(undefined);
    setCompararCom(atual && atual !== versao.numero ? String(atual) : '');
    setConfirmar(false);
  }

  async function restaurar() {
    if (!rotaVersao || !atual || !confirmar) return;
    const ok = await acao.executar((token) =>
      api(`${rotaVersao}/restaurar`, {
        token,
        metodo: 'POST',
        corpo: { versaoAtual: atual },
      }),
    );
    if (ok) aoRestaurar();
  }

  return (
    <Janela
      titulo={
        receita
          ? `Histórico de ${receita.nome}`
          : 'Auditoria de fichas técnicas'
      }
      variante="larga"
      fechar={() => {
        if (!acao.ocupado) fechar();
      }}
    >
      <div className="pilha">
        <Estado
          carregando={lista.carregando}
          erro={lista.erro}
          tentar={lista.recarregar}
          vazio={
            lista.dados?.total === 0
              ? 'Nenhuma alteração registrada.'
              : undefined
          }
        >
          {lista.dados && (
            <>
              <Tabela titulo="Versões registradas">
                <thead>
                  <tr>
                    <th>Ficha e versão</th>
                    <th>Alteração</th>
                    <th>Autor e data</th>
                    <th>Ações</th>
                  </tr>
                </thead>
                <tbody>
                  {lista.dados.itens.map((versao) => (
                    <tr key={`${versao.receitaId}-${versao.numero}`}>
                      <td>
                        {versao.nome} · v{versao.numero}
                      </td>
                      <td>
                        {acoes[versao.acao]}
                        {versao.versaoOrigem && ` da v${versao.versaoOrigem}`}
                      </td>
                      <td>
                        {versao.autorNome ?? 'Sistema'}
                        <br />
                        {new Date(versao.registradoEm).toLocaleString('pt-BR')}
                      </td>
                      <td>
                        <button
                          className="botao botao-sec"
                          type="button"
                          aria-label={
                            receita
                              ? undefined
                              : `Ver versão ${versao.numero} de ${versao.nome}`
                          }
                          onClick={() => selecionar(versao)}
                          disabled={acao.ocupado}
                        >
                          Ver versão {versao.numero}
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </Tabela>
              <Paginacao
                pagina={pagina}
                tamanho={lista.dados.tamanho}
                total={lista.dados.total}
                mudar={setPagina}
              />
            </>
          )}
        </Estado>
        {selecionada && (
          <Estado
            carregando={detalhe.carregando}
            erro={detalhe.erro}
            tentar={detalhe.recarregar}
          >
            {detalhe.dados && ficha && (
              <div className="pilha">
                <h3>
                  Versão {detalhe.dados.numero} · {detalhe.dados.nome}
                </h3>
                <dl className="detalhes">
                  <div>
                    <dt>Custo direto unitário registrado</dt>
                    <dd>{moeda(detalhe.dados.custos.custoDiretoUnitario)}</dd>
                  </div>
                  <div>
                    <dt>Custo direto do lote</dt>
                    <dd>{moeda(detalhe.dados.custos.custoDiretoTotal)}</dd>
                  </div>
                  {(Object.entries(campos) as [CampoFicha, string][]).map(
                    ([campo, rotulo]) => (
                      <div key={campo}>
                        <dt>{rotulo}</dt>
                        <dd>{valorCampo(campo, ficha[campo])}</dd>
                      </div>
                    ),
                  )}
                </dl>
                <h3>Ingredientes registrados</h3>
                <ul className="historico">
                  {ficha.itens.map((item) => (
                    <li key={item.ingredienteId}>{descreverItem(item)}</li>
                  ))}
                </ul>
                <div className="acoes-cenarios">
                  <Campo titulo="Comparar com a versão">
                    <input
                      type="number"
                      min="1"
                      max={atual}
                      value={compararCom}
                      onChange={(e) => {
                        setCompararCom(e.target.value);
                        setAlvo(undefined);
                      }}
                    />
                  </Campo>
                  <button
                    className="botao botao-sec"
                    type="button"
                    disabled={
                      !Number.isInteger(Number(compararCom)) ||
                      Number(compararCom) < 1 ||
                      Number(compararCom) === selecionada.numero ||
                      (atual !== undefined && Number(compararCom) > atual)
                    }
                    onClick={() => setAlvo(Number(compararCom))}
                  >
                    Comparar versões
                  </button>
                </div>
                {alvo && (
                  <Estado
                    carregando={comparacao.carregando}
                    erro={comparacao.erro}
                    tentar={comparacao.recarregar}
                  >
                    {comparacao.dados && (
                      <div className="pilha">
                        <p>
                          Custo direto unitário da versão {selecionada.numero}{' '}
                          para a versão {alvo} —{' '}
                          {moeda(
                            comparacao.dados.custosAnteriores
                              .custoDiretoUnitario,
                          )}{' '}
                          →{' '}
                          {moeda(
                            comparacao.dados.custosPosteriores
                              .custoDiretoUnitario,
                          )}
                          . Variação de{' '}
                          {moeda(comparacao.dados.variacaoCustoDiretoUnitario)}.
                        </p>
                        <Tabela titulo="Diferenças entre versões">
                          <thead>
                            <tr>
                              <th>Campo</th>
                              <th>Versão {selecionada.numero}</th>
                              <th>Versão {alvo}</th>
                            </tr>
                          </thead>
                          <tbody>
                            {comparacao.dados.campos.map((campo) => (
                              <tr key={campo.campo}>
                                <td>{campos[campo.campo]}</td>
                                <td>
                                  {valorCampo(campo.campo, campo.anterior)}
                                </td>
                                <td>
                                  {valorCampo(campo.campo, campo.posterior)}
                                </td>
                              </tr>
                            ))}
                            {comparacao.dados.itens.map((item) => (
                              <tr key={item.ingredienteId}>
                                <td>Ingrediente</td>
                                <td>{descreverItem(item.anterior)}</td>
                                <td>{descreverItem(item.posterior)}</td>
                              </tr>
                            ))}
                          </tbody>
                        </Tabela>
                        {!comparacao.dados.campos.length &&
                          !comparacao.dados.itens.length && (
                            <p>As fichas têm os mesmos dados.</p>
                          )}
                      </div>
                    )}
                  </Estado>
                )}
                {receita && admin && atual && selecionada.numero < atual && (
                  <>
                    {confirmar ? (
                      <>
                        <p>
                          Restaurar a ficha da versão {selecionada.numero} em
                          uma nova versão? Os preços atuais dos ingredientes
                          serão usados no recálculo.
                        </p>
                        <Erro mensagem={acao.erro} />
                        <button
                          className="botao"
                          type="button"
                          disabled={acao.ocupado}
                          onClick={() => void restaurar()}
                        >
                          Confirmar restauração
                        </button>
                        <button
                          className="botao botao-sec"
                          disabled={acao.ocupado}
                          onClick={() => {
                            setConfirmar(false);
                            lista.recarregar();
                          }}
                        >
                          Cancelar e atualizar histórico
                        </button>
                      </>
                    ) : (
                      <button
                        className="botao botao-sec"
                        type="button"
                        onClick={() => setConfirmar(true)}
                      >
                        Restaurar esta versão
                      </button>
                    )}
                  </>
                )}
              </div>
            )}
          </Estado>
        )}
      </div>
    </Janela>
  );
}
