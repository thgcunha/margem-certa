import { ajudaTaxas, avisoTaxaZero } from '../lib/canais';
import { Check, Plus } from 'lucide-react';
import { useState, type FormEvent } from 'react';
import {
  CabecalhoSecao,
  Campo,
  Erro,
  Estado,
  Janela,
  Tabela,
} from '../components/ui';
import { Select } from '../components/ui/Select';
import { useAcao } from '../hooks/useAcao';
import { useConsulta } from '../hooks/useConsulta';
import { api } from '../lib/api';
import { decimalVisivel, lerDecimal, percentual } from '../lib/formatos';
import type { Canal, Estabelecimento, TipoCanal } from '../types';

const tipos: Record<TipoCanal, string> = {
  PRESENCIAL: 'Presencial / direto',
  MARKETPLACE: 'Marketplace',
  CARDAPIO_DIGITAL: 'Cardápio digital',
  ENTREGA_PROPRIA: 'Delivery próprio',
  PERSONALIZADO: 'Personalizado',
};
type Modelo = Pick<Canal, 'nome' | 'tipo'> & { modelo: string };
const camposTaxa = [
  ['comissao', 'Comissão (%)'],
  ['taxaPagamento', 'Taxa de pagamento (%)'],
  ['taxaEntrega', 'Taxa de entrega (%)'],
] as const;
type Edicao =
  | { modo: 'salvar'; canal?: Canal }
  | { modo: 'modelo' }
  | { modo: 'excluir'; canal: Canal };

function FormularioCanal({
  canal,
  concluir,
}: {
  canal?: Canal;
  concluir(mensagem: string): void;
}) {
  const [nome, setNome] = useState(canal?.nome ?? '');
  const [tipo, setTipo] = useState<TipoCanal>(canal?.tipo ?? 'PERSONALIZADO');
  const [taxas, setTaxas] = useState({
    comissao: decimalVisivel(canal?.comissao ?? '0'),
    taxaPagamento: decimalVisivel(canal?.taxaPagamento ?? '0'),
    taxaEntrega: decimalVisivel(canal?.taxaEntrega ?? '0'),
  });
  const [mensalidade, setMensalidade] = useState(
    decimalVisivel(canal?.mensalidade ?? ''),
  );
  const [ordem, setOrdem] = useState(String(canal?.ordem ?? 1000));
  const [ativo, setAtivo] = useState(canal?.ativo ?? true);
  const acao = useAcao();

  async function salvar(e: FormEvent) {
    e.preventDefault();
    if (
      await acao.executar((token) =>
        api(canal ? `/canais/${canal.id}` : '/canais', {
          token,
          metodo: canal ? 'PUT' : 'POST',
          corpo: {
            nome: nome.trim(),
            tipo,
            ativo,
            ordem: Number(ordem),
            comissao: lerDecimal(taxas.comissao, 'Comissão'),
            taxaPagamento: lerDecimal(taxas.taxaPagamento, 'Pagamento'),
            taxaEntrega: lerDecimal(taxas.taxaEntrega, 'Entrega'),
            mensalidade: mensalidade.trim()
              ? lerDecimal(mensalidade, 'Mensalidade')
              : null,
          },
        }),
      )
    )
      concluir(canal ? 'Canal atualizado.' : 'Canal cadastrado.');
  }

  return (
    <form className="pilha" onSubmit={(e) => void salvar(e)}>
      <div className="linha-campos">
        <Campo titulo="Nome do canal">
          <input
            required
            maxLength={120}
            value={nome}
            onChange={(e) => setNome(e.target.value)}
          />
        </Campo>
        <Select<TipoCanal>
          label="Tipo de canal"
          value={tipo}
          onChange={setTipo}
          options={Object.entries(tipos).map(([value, label]) => ({
            value: value as TipoCanal,
            label,
          }))}
        />
      </div>
      <div className="linha-campos tres">
        {camposTaxa.map(([chave, titulo]) => (
          <Campo key={chave} titulo={titulo}>
            <input
              required
              inputMode="decimal"
              value={taxas[chave]}
              onChange={(e) => setTaxas({ ...taxas, [chave]: e.target.value })}
            />
          </Campo>
        ))}
      </div>
      <div className="linha-campos">
        <Campo titulo="Mensalidade opcional (R$)">
          <input
            inputMode="decimal"
            value={mensalidade}
            onChange={(e) => setMensalidade(e.target.value)}
          />
        </Campo>
        <Campo titulo="Ordem de exibição">
          <input
            type="number"
            required
            min={0}
            max={10000}
            value={ordem}
            onChange={(e) => setOrdem(e.target.value)}
          />
        </Campo>
      </div>
      <label className="checkbox">
        <input
          type="checkbox"
          checked={ativo}
          onChange={(e) => setAtivo(e.target.checked)}
        />
        Canal ativo
      </label>
      <p className="texto-suave">{ajudaTaxas}</p>
      <Erro mensagem={acao.erro} />
      <button className="botao" disabled={acao.ocupado}>
        {acao.ocupado ? 'Salvando…' : 'Salvar canal'}
      </button>
    </form>
  );
}

function CanalPronto({
  canais,
  concluir,
}: {
  canais: Canal[];
  concluir(mensagem: string): void;
}) {
  const consulta = useConsulta<Modelo[]>('/canais/modelos');
  const [modelo, setModelo] = useState('');
  const acao = useAcao();
  const ativos = new Set(
    canais.filter(({ ativo }) => ativo).map((canal) => canal.modelo),
  );
  const opcoes =
    consulta.dados
      ?.filter(({ modelo: codigo }) => !ativos.has(codigo))
      .map(({ modelo: value, nome: label }) => ({ value, label })) ?? [];
  async function adicionar(e: FormEvent) {
    e.preventDefault();
    if (
      await acao.executar((token) =>
        api('/canais/modelos', { token, metodo: 'POST', corpo: { modelo } }),
      )
    )
      concluir('Canal pronto ativado.');
  }
  return (
    <Estado
      carregando={consulta.carregando}
      erro={consulta.erro}
      tentar={consulta.recarregar}
      vazio={
        consulta.dados && !opcoes.length
          ? 'Todos os modelos já estão ativos.'
          : undefined
      }
    >
      <form className="pilha" onSubmit={(e) => void adicionar(e)}>
        <Select
          label="Modelo de canal"
          value={modelo}
          onChange={setModelo}
          options={opcoes}
          searchable
        />
        <p className="texto-suave">
          {ajudaTaxas} Se o modelo já existir, as taxas cadastradas serão
          preservadas.
        </p>
        <Erro mensagem={acao.erro} />
        <button className="botao" disabled={!modelo || acao.ocupado}>
          Ativar canal pronto
        </button>
      </form>
    </Estado>
  );
}

function Preferencias({
  dados,
  canais,
  concluir,
}: {
  dados: Pick<Estabelecimento, 'canalPadraoId'>;
  canais: Canal[];
  concluir(mensagem: string): void;
}) {
  const [padrao, setPadrao] = useState(dados.canalPadraoId ?? '');
  const acao = useAcao();
  const opcoes = canais
    .filter(({ ativo }) => ativo)
    .map(({ id, nome }) => ({ value: id, label: nome }));
  async function salvar(e: FormEvent) {
    e.preventDefault();
    if (
      await acao.executar((token) =>
        api('/canais/preferencias', {
          token,
          metodo: 'PATCH',
          corpo: { canalPadraoId: padrao || null },
        }),
      )
    )
      concluir('Canal padrão salvo.');
  }
  return (
    <form className="pilha" onSubmit={(e) => void salvar(e)}>
      <div className="linha-campos">
        <Select
          label="Canal padrão"
          value={padrao}
          onChange={setPadrao}
          options={[{ value: '', label: 'Primeiro canal ativo' }, ...opcoes]}
        />
      </div>
      <Erro mensagem={acao.erro} />
      <button className="botao botao-sec" disabled={acao.ocupado}>
        Salvar canal padrão
      </button>
    </form>
  );
}

export function CanaisConfiguracao({
  dados,
  recarregarDados,
  aoSalvar,
}: {
  dados?: Estabelecimento;
  recarregarDados(): void;
  aoSalvar(mensagem: string): void;
}) {
  const consulta = useConsulta<Canal[]>('/canais?todos=true');
  const [edicao, setEdicao] = useState<Edicao>();
  const acao = useAcao();
  function concluir(mensagem: string) {
    setEdicao(undefined);
    consulta.recarregar();
    recarregarDados();
    aoSalvar(mensagem);
  }
  async function alternar(canal: Canal) {
    if (
      await acao.executar((token) =>
        api(`/canais/${canal.id}/ativo`, {
          token,
          metodo: 'PATCH',
          corpo: { ativo: !canal.ativo },
        }),
      )
    )
      concluir(canal.ativo ? 'Canal desativado.' : 'Canal ativado.');
  }
  async function excluir(canal: Canal) {
    if (
      await acao.executar((token) =>
        api(`/canais/${canal.id}`, { token, metodo: 'DELETE' }),
      )
    )
      concluir('Canal excluído.');
  }
  const canais = consulta.dados;
  return (
    <section id="canais" className="painel painel-interno">
      <CabecalhoSecao titulo="Canais de venda" descricao={ajudaTaxas} />
      <div className="acoes-cenarios">
        <button
          className="botao"
          type="button"
          onClick={() => setEdicao({ modo: 'salvar' })}
        >
          <Plus size={16} aria-hidden="true" />
          Novo canal
        </button>
        <button
          className="botao botao-sec"
          type="button"
          onClick={() => setEdicao({ modo: 'modelo' })}
        >
          Adicionar canal pronto
        </button>
      </div>
      {!edicao && <Erro mensagem={acao.erro} />}
      <Estado
        carregando={consulta.carregando}
        erro={consulta.erro}
        tentar={consulta.recarregar}
        vazio={
          canais?.length === 0
            ? 'Cadastre um canal para começar a precificar.'
            : undefined
        }
      >
        {canais && (
          <>
            {dados && (
              <Preferencias
                key={dados.canalPadraoId ?? ''}
                dados={dados}
                canais={canais}
                concluir={concluir}
              />
            )}
            <Tabela titulo="Canais cadastrados">
              <thead>
                <tr>
                  <th scope="col">Canal</th>
                  <th scope="col">Taxa total</th>
                  <th scope="col">Situação</th>
                  <th scope="col">Ações</th>
                </tr>
              </thead>
              <tbody>
                {canais.map((canal) => (
                  <tr key={canal.id}>
                    <th scope="row">
                      {canal.nome}
                      <small className="texto-suave canal-tipo">
                        {tipos[canal.tipo]}
                      </small>
                    </th>
                    <td>
                      {percentual(canal.taxaTotal)}{' '}
                      {canal.taxaNaoConfigurada && (
                        <small
                          className="etiqueta etiqueta-amarela"
                          title={avisoTaxaZero}
                        >
                          Taxa não configurada
                        </small>
                      )}
                    </td>
                    <td>
                      <span
                        className={`etiqueta ${canal.ativo ? 'etiqueta-verde' : ''}`}
                      >
                        {canal.ativo ? (
                          <>
                            <Check size={14} aria-hidden="true" />
                            Ativo
                          </>
                        ) : (
                          'Inativo'
                        )}
                      </span>
                    </td>
                    <td>
                      <div className="acoes-tabela">
                        <button
                          type="button"
                          onClick={() => setEdicao({ modo: 'salvar', canal })}
                        >
                          Editar
                        </button>
                        <button
                          type="button"
                          disabled={acao.ocupado}
                          onClick={() => void alternar(canal)}
                        >
                          {canal.ativo ? 'Desativar' : 'Ativar'}
                        </button>
                        <button
                          type="button"
                          className="texto-perigo"
                          onClick={() => setEdicao({ modo: 'excluir', canal })}
                        >
                          Excluir
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </Tabela>
          </>
        )}
      </Estado>
      {edicao?.modo === 'salvar' && (
        <Janela
          titulo={edicao.canal ? 'Editar canal' : 'Novo canal'}
          fechar={() => setEdicao(undefined)}
        >
          <FormularioCanal canal={edicao.canal} concluir={concluir} />
        </Janela>
      )}
      {edicao?.modo === 'modelo' && (
        <Janela
          titulo="Adicionar canal pronto"
          fechar={() => setEdicao(undefined)}
        >
          <CanalPronto canais={canais ?? []} concluir={concluir} />
        </Janela>
      )}
      {edicao?.modo === 'excluir' && (
        <Janela titulo="Excluir canal" fechar={() => setEdicao(undefined)}>
          <p>Excluir o canal {edicao.canal.nome}?</p>
          <Erro mensagem={acao.erro} />
          <button
            className="botao botao-perigo"
            type="button"
            disabled={acao.ocupado}
            onClick={() => void excluir(edicao.canal)}
          >
            Excluir canal
          </button>
        </Janela>
      )}
    </section>
  );
}
