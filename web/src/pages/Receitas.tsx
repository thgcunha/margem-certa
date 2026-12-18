import { Select } from '../components/ui/Select';
import { Calculator, FileText, Plus, Trash2 } from 'lucide-react';
import { lazy, Suspense, useRef, useState, type FormEvent } from 'react';
import { Link } from 'react-router-dom';
import {
  Busca,
  Cabecalho,
  Campo,
  Erro,
  Estado,
  Janela,
  Paginacao,
  Sucesso,
  Tabela,
} from '../components/ui';
import { useSessao } from '../hooks/sessao';
import { useAcao } from '../hooks/useAcao';
import { useConsulta } from '../hooks/useConsulta';
import { api, rotaPaginada } from '../lib/api';
import {
  decimalVisivel,
  exigirPositivo,
  lerDecimal,
  moeda,
  percentual,
} from '../lib/formatos';
import type { Ingrediente, Pagina, Receita, Unidade } from '../types';

const HistoricoReceita = lazy(async () => {
  const componente = await import('../components/HistoricoReceita');
  return { default: componente.HistoricoReceita };
});

const unidades: Unidade[] = ['g', 'kg', 'ml', 'l', 'un'];
const custos = [
  ['custoEmbalagem', 'Embalagem do lote (R$)'],
  ['custoGasEnergia', 'Gás e energia do lote (R$)'],
  ['custoMaoDeObra', 'Mão de obra do lote (R$)'],
] as const;
type CamposCustos = (typeof custos)[number][0];
type EdicaoItem = {
  chave: number;
  ingredienteId: string;
  quantidadeUsada: string;
  unidadeUsada: Unidade;
  fatorCorrecao: string;
};

function FormularioReceita({
  receita,
  fechar,
  aoSalvar,
}: {
  receita?: Receita;
  fechar(): void;
  aoSalvar(): void;
}) {
  const insumos = useConsulta<Ingrediente[]>('/ingredientes', { todos: true });
  const acao = useAcao();
  const [nome, setNome] = useState(receita?.nome ?? '');
  const [descricao, setDescricao] = useState(receita?.descricao ?? '');
  const [rendimento, setRendimento] = useState(
    decimalVisivel(receita?.rendimentoTeorico ?? '1'),
  );
  const [perda, setPerda] = useState(
    decimalVisivel(receita?.percentualPerda ?? '0'),
  );
  const [extras, setExtras] = useState<Record<CamposCustos, string>>({
    custoEmbalagem: decimalVisivel(receita?.custoEmbalagem ?? '0'),
    custoGasEnergia: decimalVisivel(receita?.custoGasEnergia ?? '0'),
    custoMaoDeObra: decimalVisivel(receita?.custoMaoDeObra ?? '0'),
  });
  const [itens, setItens] = useState<EdicaoItem[]>(
    () =>
      receita?.itens.map((item, chave) => ({
        chave,
        ingredienteId: item.ingrediente.id,
        quantidadeUsada: decimalVisivel(item.quantidadeUsada.quantidade),
        unidadeUsada: item.quantidadeUsada.unidade,
        fatorCorrecao: decimalVisivel(item.fatorCorrecao),
      })) ?? [
        {
          chave: 0,
          ingredienteId: '',
          quantidadeUsada: '',
          unidadeUsada: 'g',
          fatorCorrecao: '1',
        },
      ],
  );
  const sequencia = useRef(itens.length);

  function editarItem(chave: number, campos: Partial<EdicaoItem>) {
    setItens((lista) =>
      lista.map((item) =>
        item.chave === chave ? { ...item, ...campos } : item,
      ),
    );
  }

  async function salvar(e: FormEvent) {
    e.preventDefault();
    const ok = await acao.executar((token) => {
      if (itens.some(({ ingredienteId }) => !ingredienteId))
        throw new Error('Selecione o ingrediente de cada item.');
      if (
        new Set(itens.map((item) => item.ingredienteId)).size !== itens.length
      ) {
        throw new Error('Cada ingrediente pode aparecer apenas uma vez.');
      }
      const corpo = {
        nome: nome.trim(),
        descricao: descricao.trim() || null,
        rendimentoTeorico: exigirPositivo(rendimento, 'Rendimento'),
        percentualPerda: lerDecimal(perda, 'Perda'),
        custoEmbalagem: lerDecimal(extras.custoEmbalagem, 'Embalagem'),
        custoGasEnergia: lerDecimal(extras.custoGasEnergia, 'Gás e energia'),
        custoMaoDeObra: lerDecimal(extras.custoMaoDeObra, 'Mão de obra'),
        itens: itens.map(
          ({
            ingredienteId,
            quantidadeUsada,
            unidadeUsada,
            fatorCorrecao,
          }) => ({
            ingredienteId,
            quantidadeUsada: exigirPositivo(
              quantidadeUsada,
              'Quantidade usada',
            ),
            unidadeUsada,
            fatorCorrecao: exigirPositivo(fatorCorrecao, 'Fator de correção'),
          }),
        ),
      };
      return api(receita ? `/receitas/${receita.id}` : '/receitas', {
        token,
        metodo: receita ? 'PUT' : 'POST',
        corpo,
      });
    });
    if (ok) aoSalvar();
  }

  return (
    <Janela
      titulo={receita ? 'Editar receita' : 'Nova receita'}
      fechar={fechar}
    >
      <Estado
        carregando={insumos.carregando}
        erro={insumos.erro}
        tentar={insumos.recarregar}
      >
        {insumos.dados?.length === 0 ? (
          <p className="estado">
            Cadastre pelo menos um ingrediente antes de criar uma receita.
          </p>
        ) : (
          insumos.dados && (
            <form className="pilha" onSubmit={(e) => void salvar(e)}>
              <Campo titulo="Nome da receita">
                <input
                  required
                  maxLength={120}
                  value={nome}
                  onChange={(e) => setNome(e.target.value)}
                />
              </Campo>
              <Campo titulo="Descrição">
                <textarea
                  rows={2}
                  maxLength={500}
                  value={descricao}
                  onChange={(e) => setDescricao(e.target.value)}
                />
              </Campo>
              <div className="linha-campos">
                <Campo titulo="Rendimento teórico">
                  <input
                    required
                    inputMode="decimal"
                    value={rendimento}
                    onChange={(e) => setRendimento(e.target.value)}
                  />
                </Campo>
                <Campo titulo="Perda de rendimento (%)">
                  <input
                    required
                    inputMode="decimal"
                    value={perda}
                    onChange={(e) => setPerda(e.target.value)}
                  />
                </Campo>
              </div>
              <div className="linha-campos tres">
                {custos.map(([chave, titulo]) => (
                  <Campo key={chave} titulo={titulo}>
                    <input
                      required
                      inputMode="decimal"
                      value={extras[chave]}
                      onChange={(e) =>
                        setExtras({ ...extras, [chave]: e.target.value })
                      }
                    />
                  </Campo>
                ))}
              </div>
              <fieldset className="ficha-itens">
                <legend>Ingredientes da receita</legend>
                {itens.map((item, indice) => (
                  <div className="ficha-item" key={item.chave}>
                    <Select
                      label={`Ingrediente ${indice + 1}`}
                      searchable
                      required
                      value={item.ingredienteId}
                      placeholder="Selecione um ingrediente"
                      options={
                        insumos.dados?.map(({ id, nome }) => ({
                          value: id,
                          label: nome,
                        })) ?? []
                      }
                      onChange={(value) => {
                        const ingrediente = insumos.dados?.find(
                          ({ id }) => id === value,
                        );
                        editarItem(item.chave, {
                          ingredienteId: value,
                          unidadeUsada: ingrediente?.embalagem.unidade ?? 'g',
                        });
                      }}
                    />
                    <div className="linha-campos tres">
                      <Campo titulo="Quantidade usada">
                        <input
                          required
                          inputMode="decimal"
                          value={item.quantidadeUsada}
                          onChange={(e) =>
                            editarItem(item.chave, {
                              quantidadeUsada: e.target.value,
                            })
                          }
                        />
                      </Campo>
                      <Select<Unidade>
                        label="Unidade"
                        value={item.unidadeUsada}
                        options={unidades.map((value) => ({
                          value,
                          label: value,
                        }))}
                        onChange={(value) =>
                          editarItem(item.chave, { unidadeUsada: value })
                        }
                      />
                      <Campo titulo="Fator de correção">
                        <input
                          required
                          inputMode="decimal"
                          value={item.fatorCorrecao}
                          onChange={(e) =>
                            editarItem(item.chave, {
                              fatorCorrecao: e.target.value,
                            })
                          }
                        />
                      </Campo>
                    </div>
                    {itens.length > 1 && (
                      <button
                        className="botao botao-sec texto-perigo"
                        type="button"
                        onClick={() =>
                          setItens(
                            itens.filter((dado) => dado.chave !== item.chave),
                          )
                        }
                      >
                        <Trash2 size={16} /> Remover ingrediente
                      </button>
                    )}
                  </div>
                ))}
                <button
                  className="botao botao-sec"
                  type="button"
                  disabled={itens.length >= 100}
                  onClick={() => {
                    setItens([
                      ...itens,
                      {
                        chave: sequencia.current,
                        ingredienteId: '',
                        quantidadeUsada: '',
                        unidadeUsada: 'g',
                        fatorCorrecao: '1',
                      },
                    ]);
                    sequencia.current += 1;
                  }}
                >
                  <Plus size={17} /> Adicionar ingrediente
                </button>
              </fieldset>
              <Erro mensagem={acao.erro} />
              <button className="botao" disabled={acao.ocupado}>
                {acao.ocupado ? 'Salvando…' : 'Salvar receita'}
              </button>
            </form>
          )
        )}
      </Estado>
    </Janela>
  );
}

type Edicao =
  { modo: 'criar' } | { modo: 'editar' | 'excluir'; receita: Receita };

export function ReceitasPage() {
  const [ficha, setFicha] = useState<Receita>();
  const [historico, setHistorico] = useState<{ receita?: Receita }>();
  const { sessao } = useSessao();
  const admin = sessao?.usuario.perfil === 'ADMIN';
  const [busca, setBusca] = useState('');
  const [pagina, setPagina] = useState(1);
  const [edicao, setEdicao] = useState<Edicao | null>(null);
  const [status, setStatus] = useState('');
  const acao = useAcao();
  const consulta = useConsulta<Pagina<Receita>>(
    rotaPaginada('/receitas', pagina, busca),
  );
  const fechar = () => setEdicao(null);
  function salvo(mensagem = 'Receita salva.') {
    fechar();
    setStatus(mensagem);
    consulta.recarregar();
  }
  async function excluir(receita: Receita) {
    if (
      await acao.executar((token) =>
        api(`/receitas/${receita.id}`, { token, metodo: 'DELETE' }),
      )
    ) {
      if (consulta.dados?.itens.length === 1 && pagina > 1)
        setPagina(pagina - 1);
      salvo('Receita excluída.');
    }
  }

  return (
    <>
      <Cabecalho
        titulo="Receitas"
        descricao="Cadastre fichas técnicas com ingredientes, rendimento e custos de produção."
        acao={
          <div className="acoes-cenarios">
            <button
              className="botao botao-sec"
              type="button"
              onClick={() => setHistorico({})}
            >
              Auditoria
            </button>
            {admin && (
              <button
                className="botao"
                onClick={() => setEdicao({ modo: 'criar' })}
              >
                <Plus size={19} /> Nova receita
              </button>
            )}
          </div>
        }
      />
      {status && <Sucesso mensagem={status} />}
      <section className="painel">
        <div className="barra-filtros">
          <Busca
            label="Buscar receita"
            valor={busca}
            onChange={(v) => {
              setBusca(v);
              setPagina(1);
            }}
          />
          <span className="contagem" aria-live="polite">
            {consulta.dados &&
              (consulta.dados.total === 1
                ? '1 resultado'
                : `${consulta.dados.total} resultados`)}
          </span>
        </div>
        <Estado
          carregando={consulta.carregando}
          erro={consulta.erro}
          tentar={consulta.recarregar}
          vazio={
            consulta.dados?.total === 0
              ? busca.trim()
                ? 'Nenhuma receita corresponde à pesquisa.'
                : 'Cadastre a primeira receita para calcular o preço de venda.'
              : undefined
          }
        >
          {consulta.dados && (
            <>
              <Tabela titulo="Receitas" lista>
                <thead role="rowgroup">
                  <tr role="row">
                    <th scope="col" role="columnheader">
                      Receita
                    </th>
                    <th scope="col" role="columnheader">
                      Rendimento
                    </th>
                    <th scope="col" role="columnheader">
                      Ingredientes
                    </th>
                    <th scope="col" role="columnheader">
                      Ações
                    </th>
                  </tr>
                </thead>
                <tbody role="rowgroup">
                  {consulta.dados.itens.map((receita) => (
                    <tr role="row" key={receita.id}>
                      <td role="cell" className="celula-titulo">
                        <strong>{receita.nome}</strong>
                      </td>
                      <td role="cell" data-rotulo="Rendimento">
                        {decimalVisivel(receita.rendimentoTeorico)} un.
                      </td>
                      <td role="cell" data-rotulo="Ingredientes">
                        {receita.itens.length}
                      </td>
                      <td role="cell" className="celula-acoes">
                        <div className="acoes-tabela">
                          <Link
                            className="acao-destaque"
                            to={`/precificacao?receita=${receita.id}`}
                          >
                            <Calculator size={16} aria-hidden="true" />{' '}
                            Precificar
                          </Link>
                          <button
                            type="button"
                            onClick={() => setFicha(receita)}
                          >
                            <FileText size={16} aria-hidden="true" />
                            Ficha técnica
                          </button>
                          {admin && (
                            <>
                              <button
                                onClick={() =>
                                  setEdicao({ modo: 'editar', receita })
                                }
                              >
                                Editar
                              </button>
                              <button
                                className="texto-perigo"
                                onClick={() =>
                                  setEdicao({ modo: 'excluir', receita })
                                }
                              >
                                Excluir
                              </button>
                            </>
                          )}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </Tabela>
              <Paginacao
                pagina={pagina}
                tamanho={consulta.dados.tamanho}
                total={consulta.dados.total}
                mudar={setPagina}
              />
            </>
          )}
        </Estado>
      </section>
      {ficha && (
        <Janela titulo={ficha.nome} fechar={() => setFicha(undefined)}>
          <div className="pilha">
            {ficha.descricao && (
              <p className="texto-suave">{ficha.descricao}</p>
            )}
            <dl className="detalhes">
              <div>
                <dt>Rendimento teórico</dt>
                <dd>{decimalVisivel(ficha.rendimentoTeorico)} un.</dd>
              </div>
              <div>
                <dt>Perda de rendimento</dt>
                <dd>{percentual(ficha.percentualPerda)}</dd>
              </div>
              <div>
                <dt>Embalagem do lote</dt>
                <dd>{moeda(ficha.custoEmbalagem)}</dd>
              </div>
              <div>
                <dt>Gás e energia do lote</dt>
                <dd>{moeda(ficha.custoGasEnergia)}</dd>
              </div>
              <div>
                <dt>Mão de obra do lote</dt>
                <dd>{moeda(ficha.custoMaoDeObra)}</dd>
              </div>
            </dl>
            <h3>Ingredientes da ficha</h3>
            <ul className="historico">
              {ficha.itens.map(
                ({ ingrediente, quantidadeUsada, fatorCorrecao }) => (
                  <li key={ingrediente.id}>
                    <strong>{ingrediente.nome}</strong>
                    <span>
                      {decimalVisivel(quantidadeUsada.quantidade)}{' '}
                      {quantidadeUsada.unidade} · fator{' '}
                      {decimalVisivel(fatorCorrecao)}
                    </span>
                  </li>
                ),
              )}
            </ul>
            <button
              className="botao botao-sec"
              type="button"
              onClick={() => {
                setHistorico({ receita: ficha });
                setFicha(undefined);
              }}
            >
              Histórico de versões
            </button>
          </div>
        </Janela>
      )}
      {historico && (
        <Suspense
          fallback={
            <p role="status" className="estado">
              Carregando histórico…
            </p>
          }
        >
          <HistoricoReceita
            receita={historico.receita}
            admin={admin}
            fechar={() => setHistorico(undefined)}
            aoRestaurar={() => {
              setHistorico(undefined);
              salvo('Ficha restaurada em uma nova versão.');
            }}
          />
        </Suspense>
      )}
      {edicao?.modo === 'excluir' ? (
        <Janela titulo="Excluir receita" fechar={fechar}>
          <div className="pilha">
            <p>
              Excluir <strong>{edicao.receita.nome}</strong> e os preços
              vinculados?
            </p>
            <Erro mensagem={acao.erro} />
            <button
              className="botao botao-perigo"
              disabled={acao.ocupado}
              onClick={() => void excluir(edicao.receita)}
            >
              Excluir receita
            </button>
          </div>
        </Janela>
      ) : (
        edicao && (
          <FormularioReceita
            receita={'receita' in edicao ? edicao.receita : undefined}
            fechar={fechar}
            aoSalvar={() => salvo()}
          />
        )
      )}
    </>
  );
}
