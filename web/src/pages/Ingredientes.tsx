import { Select } from '../components/ui/Select';
import { History, Plus, Upload } from 'lucide-react';
import { lazy, Suspense, useState, type FormEvent } from 'react';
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
} from '../lib/formatos';
import type { AlteracaoPreco, Ingrediente, Pagina, Unidade } from '../types';

const unidades: Unidade[] = ['g', 'kg', 'ml', 'l', 'un'];
const ImportarIngredientes = lazy(async () => {
  const componente = await import('../components/ImportarIngredientes');
  return { default: componente.ImportarIngredientes };
});
const ImportarNfe = lazy(async () => {
  const componente = await import('../components/ImportarNfe');
  return { default: componente.ImportarNfe };
});

type Edicao =
  | { modo: 'criar' }
  | {
      modo: 'editar' | 'preco' | 'historico' | 'excluir';
      ingrediente: Ingrediente;
    };

function Formulario({
  edicao,
  fechar,
  aoSalvar,
}: {
  edicao: Exclude<Edicao, { modo: 'historico' }>;
  fechar(): void;
  aoSalvar(): void;
}) {
  const item = 'ingrediente' in edicao ? edicao.ingrediente : undefined;
  const [nome, setNome] = useState(item?.nome ?? '');
  const [quantidade, setQuantidade] = useState(
    decimalVisivel(item?.embalagem.quantidade ?? '1'),
  );
  const [unidade, setUnidade] = useState<Unidade>(
    item?.embalagem.unidade ?? 'kg',
  );
  const [preco, setPreco] = useState(
    item ? decimalVisivel(item.precoEmbalagem) : '',
  );
  const acao = useAcao();
  const modo = edicao.modo;

  async function salvar(e: FormEvent) {
    e.preventDefault();
    const ok = await acao.executar((token) => {
      const rota = item ? `/ingredientes/${item.id}` : '/ingredientes';
      if (modo === 'excluir') return api(rota, { token, metodo: 'DELETE' });
      if (modo === 'preco')
        return api(`${rota}/preco`, {
          token,
          metodo: 'PATCH',
          corpo: { precoEmbalagem: lerDecimal(preco, 'Preço') },
        });
      const dados = {
        nome: nome.trim(),
        quantidadeEmbalagem: exigirPositivo(quantidade, 'Quantidade'),
        unidadeEmbalagem: unidade,
      };
      return api(rota, {
        token,
        metodo: item ? 'PUT' : 'POST',
        corpo: item
          ? dados
          : { ...dados, precoEmbalagem: lerDecimal(preco, 'Preço') },
      });
    });
    if (ok) aoSalvar();
  }

  const titulo = {
    criar: 'Novo ingrediente',
    editar: 'Editar ingrediente',
    preco: 'Atualizar preço',
    excluir: 'Excluir ingrediente',
    historico: 'Histórico',
  }[modo];
  return (
    <Janela titulo={titulo} fechar={fechar}>
      <form className="pilha" onSubmit={(e) => void salvar(e)}>
        {(modo === 'criar' || modo === 'editar') && (
          <>
            <Campo titulo="Nome do ingrediente">
              <input
                required
                maxLength={120}
                value={nome}
                onChange={(e) => setNome(e.target.value)}
              />
            </Campo>
            <div className="linha-campos">
              <Campo titulo="Quantidade da embalagem">
                <input
                  inputMode="decimal"
                  required
                  value={quantidade}
                  onChange={(e) => setQuantidade(e.target.value)}
                />
              </Campo>
              <Select<Unidade>
                label="Unidade"
                value={unidade}
                onChange={setUnidade}
                options={unidades.map((value) => ({ value, label: value }))}
              />
            </div>
          </>
        )}
        {(modo === 'criar' || modo === 'preco') && (
          <Campo titulo="Preço da embalagem (R$)">
            <input
              required
              inputMode="decimal"
              value={preco}
              onChange={(e) => setPreco(e.target.value)}
            />
          </Campo>
        )}
        {modo === 'excluir' && (
          <p>
            Excluir <strong>{item?.nome}</strong> do cadastro?
          </p>
        )}
        <Erro mensagem={acao.erro} />
        <button
          className={`botao ${modo === 'excluir' ? 'botao-perigo' : ''}`}
          disabled={acao.ocupado}
        >
          {acao.ocupado
            ? 'Aguarde…'
            : modo === 'excluir'
              ? 'Excluir ingrediente'
              : 'Salvar ingrediente'}
        </button>
      </form>
    </Janela>
  );
}

function Historico({ item, fechar }: { item: Ingrediente; fechar(): void }) {
  const consulta = useConsulta<AlteracaoPreco[]>(
    `/ingredientes/${item.id}/historico`,
  );
  return (
    <Janela titulo={`Histórico de ${item.nome}`} fechar={fechar}>
      <Estado
        carregando={consulta.carregando}
        erro={consulta.erro}
        tentar={consulta.recarregar}
        vazio={
          consulta.dados?.length === 0
            ? 'Nenhuma alteração de preço registrada.'
            : undefined
        }
      >
        <ul className="historico">
          {consulta.dados?.map((linha, i) => (
            <li key={`${linha.registradoEm}-${i}`}>
              <strong>
                {moeda(linha.precoAnterior)} → {moeda(linha.precoNovo)}
              </strong>
              <span>
                {new Date(linha.registradoEm).toLocaleString('pt-BR')}
              </span>
            </li>
          ))}
        </ul>
      </Estado>
    </Janela>
  );
}

export function IngredientesPage() {
  const { sessao } = useSessao();
  const admin = sessao?.usuario.perfil === 'ADMIN';
  const [busca, setBusca] = useState('');
  const [pagina, setPagina] = useState(1);
  const [edicao, setEdicao] = useState<Edicao | null>(null);
  const [importando, setImportando] = useState<'csv' | 'xlsx' | 'nfe' | null>(
    null,
  );
  const [status, setStatus] = useState('');
  const consulta = useConsulta<Pagina<Ingrediente>>(
    rotaPaginada('/ingredientes', pagina, busca),
  );
  const fechar = () => setEdicao(null);
  function importacaoConcluida(mensagem: string) {
    setStatus(mensagem);
    setImportando(null);
    setPagina(1);
    setBusca('');
    consulta.recarregar();
  }
  const salvar = () => {
    if (
      edicao?.modo === 'excluir' &&
      consulta.dados?.itens.length === 1 &&
      pagina > 1
    )
      setPagina(pagina - 1);
    setStatus(
      edicao?.modo === 'excluir'
        ? 'Ingrediente excluído.'
        : 'Ingrediente salvo.',
    );
    fechar();
    consulta.recarregar();
  };

  return (
    <>
      <Cabecalho
        titulo="Ingredientes"
        descricao="Gerencie insumos, embalagens e preços de compra."
        acao={
          admin && (
            <div className="acoes-cenarios">
              <button
                className="botao botao-sec"
                onClick={() => setImportando('csv')}
              >
                <Upload size={17} aria-hidden="true" /> Importar CSV
              </button>
              <button
                className="botao botao-sec"
                onClick={() => setImportando('xlsx')}
              >
                Importar XLSX
              </button>
              <button
                className="botao botao-sec"
                onClick={() => setImportando('nfe')}
              >
                Importar NF-e
              </button>
              <button
                className="botao"
                onClick={() => setEdicao({ modo: 'criar' })}
              >
                <Plus size={19} /> Novo ingrediente
              </button>
            </div>
          )
        }
      />
      {status && <Sucesso mensagem={status} />}
      <section className="painel">
        <div className="barra-filtros">
          <Busca
            label="Buscar ingrediente"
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
                ? 'Nenhum ingrediente corresponde à pesquisa.'
                : 'Cadastre o primeiro ingrediente para montar suas receitas.'
              : undefined
          }
        >
          {consulta.dados && (
            <>
              <Tabela titulo="Ingredientes" lista>
                <thead role="rowgroup">
                  <tr role="row">
                    <th scope="col" role="columnheader">
                      Ingrediente
                    </th>
                    <th scope="col" role="columnheader">
                      Unidade de compra
                    </th>
                    <th scope="col" role="columnheader" className="numero">
                      Preço de compra
                    </th>
                    <th scope="col" role="columnheader">
                      Custo por kg/litro/un
                    </th>
                    <th scope="col" role="columnheader">
                      Atualizado em
                    </th>
                    <th scope="col" role="columnheader">
                      Ações
                    </th>
                  </tr>
                </thead>
                <tbody role="rowgroup">
                  {consulta.dados.itens.map((ingrediente) => (
                    <tr role="row" key={ingrediente.id}>
                      <td role="cell" className="celula-titulo">
                        <strong>{ingrediente.nome}</strong>
                      </td>
                      <td role="cell" data-rotulo="Unidade de compra">
                        {decimalVisivel(ingrediente.embalagem.quantidade)}{' '}
                        {ingrediente.embalagem.unidade}
                      </td>
                      <td
                        role="cell"
                        className="numero valor"
                        data-rotulo="Preço de compra"
                      >
                        {moeda(ingrediente.precoEmbalagem)}
                      </td>
                      <td
                        role="cell"
                        className="numero"
                        data-rotulo="Custo por kg/litro/un"
                      >
                        {moeda(ingrediente.custoReferencia.valor)}/
                        {ingrediente.custoReferencia.unidade}
                      </td>
                      <td role="cell" data-rotulo="Atualizado em">
                        {ingrediente.atualizadoEm
                          ? new Date(
                              ingrediente.atualizadoEm,
                            ).toLocaleDateString('pt-BR')
                          : 'Sem registro'}
                      </td>
                      <td role="cell" className="celula-acoes">
                        <div className="acoes-tabela">
                          {admin && (
                            <>
                              <button
                                onClick={() =>
                                  setEdicao({ modo: 'editar', ingrediente })
                                }
                              >
                                Editar
                              </button>
                              <button
                                onClick={() =>
                                  setEdicao({ modo: 'preco', ingrediente })
                                }
                              >
                                Preço
                              </button>
                            </>
                          )}
                          <button
                            className="acao-destaque"
                            onClick={() =>
                              setEdicao({ modo: 'historico', ingrediente })
                            }
                          >
                            <History size={16} aria-hidden="true" /> Histórico
                          </button>
                          {admin && (
                            <button
                              className="texto-perigo"
                              onClick={() =>
                                setEdicao({ modo: 'excluir', ingrediente })
                              }
                            >
                              Excluir
                            </button>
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
      {importando && (
        <Suspense
          fallback={
            <Janela
              titulo="Importar ingredientes"
              fechar={() => setImportando(null)}
            >
              <p role="status">Carregando importação…</p>
            </Janela>
          }
        >
          {importando === 'nfe' ? (
            <ImportarNfe
              fechar={() => setImportando(null)}
              aoImportar={importacaoConcluida}
            />
          ) : (
            <ImportarIngredientes
              formato={importando}
              fechar={() => setImportando(null)}
              aoImportar={(quantidade) =>
                importacaoConcluida(
                  quantidade === 1
                    ? '1 ingrediente importado.'
                    : `${quantidade} ingredientes importados.`,
                )
              }
            />
          )}
        </Suspense>
      )}
      {edicao?.modo === 'historico' && 'ingrediente' in edicao ? (
        <Historico item={edicao.ingrediente} fechar={fechar} />
      ) : (
        edicao && (
          <Formulario edicao={edicao} fechar={fechar} aoSalvar={salvar} />
        )
      )}
    </>
  );
}
