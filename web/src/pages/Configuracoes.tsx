import { CanaisConfiguracao } from './CanaisConfiguracao';
import { Select } from '../components/ui/Select';
import { CircleUserRound, KeyRound, Store, Wallet } from 'lucide-react';
import { useState, type ComponentPropsWithoutRef, type FormEvent } from 'react';
import { useOutletContext } from 'react-router-dom';
import { FormularioTrocaSenha } from '../components/FormularioTrocaSenha';
import type { ContextoGestao } from '../components/Layout';
import {
  Cabecalho,
  CabecalhoSecao,
  Campo,
  Erro,
  Estado,
  Sucesso,
} from '../components/ui';
import { useSessao } from '../hooks/sessao';
import { useAcao } from '../hooks/useAcao';
import { useConsulta } from '../hooks/useConsulta';
import { api } from '../lib/api';
import {
  decimalVisivel,
  exigirPositivo,
  lerDecimal,
  moeda,
  percentual,
} from '../lib/formatos';
import type {
  ConfiguracaoCusto,
  Estabelecimento,
  Perfil,
  Usuario,
} from '../types';

const campos = [
  ['despesasFixasMensais', 'Despesas fixas mensais (R$)'],
  ['faturamentoMensal', 'Faturamento mensal (R$)'],
  ['percentualImpostos', 'Impostos (%)'],
  ['percentualMargemAlvo', 'Margem desejada (%)'],
] as const;

function DadosNegocio({
  dados,
  atualizar,
}: {
  dados: Estabelecimento;
  atualizar(): void;
}) {
  const [nome, setNome] = useState(dados.nome);
  const acao = useAcao();
  async function salvar(e: FormEvent) {
    e.preventDefault();
    if (
      await acao.executar((token) =>
        api('/estabelecimentos/atual', {
          token,
          metodo: 'PATCH',
          corpo: { nome: nome.trim() },
        }),
      )
    )
      atualizar();
  }

  return (
    <form className="form-inline" onSubmit={(e) => void salvar(e)}>
      <Campo titulo="Nome do estabelecimento">
        <input
          value={nome}
          required
          maxLength={120}
          onChange={(e) => setNome(e.target.value)}
        />
      </Campo>
      <button className="botao" disabled={acao.ocupado}>
        Salvar nome
      </button>
      <Erro mensagem={acao.erro} />
    </form>
  );
}

function EntradaCusto({
  dinheiro,
  value,
  ...props
}: ComponentPropsWithoutRef<'input'> & { dinheiro: boolean; value: string }) {
  const [editando, setEditando] = useState(false);
  let visivel = value;
  if (dinheiro && !editando && value.trim()) {
    try {
      visivel = moeda(lerDecimal(value, 'Valor')).replace(/^R\$\s/u, '');
    } catch {
      /* A validação do formulário apresenta o erro. */
    }
  }
  return (
    <div
      className={`entrada-afixada ${dinheiro ? 'entrada-prefixo' : 'entrada-sufixo'}`}
    >
      <span aria-hidden="true">{dinheiro ? 'R$' : '%'}</span>
      <input
        {...props}
        value={visivel}
        onFocus={() => setEditando(true)}
        onBlur={() => setEditando(false)}
      />
    </div>
  );
}

function Custos({
  dados,
  atualizar,
}: {
  dados: ConfiguracaoCusto | null;
  atualizar(): void;
}) {
  const [form, setForm] = useState<
    Omit<ConfiguracaoCusto, 'percentualDespesasFixas'>
  >(() => ({
    despesasFixasMensais: decimalVisivel(dados?.despesasFixasMensais ?? '0'),
    faturamentoMensal: decimalVisivel(dados?.faturamentoMensal ?? ''),
    percentualImpostos: decimalVisivel(dados?.percentualImpostos ?? '0'),
    percentualMargemAlvo: decimalVisivel(dados?.percentualMargemAlvo ?? '0'),
  }));
  const acao = useAcao();
  async function salvar(e: FormEvent) {
    e.preventDefault();
    if (
      await acao.executar((token) =>
        api('/estabelecimentos/atual/configuracao', {
          token,
          metodo: 'PUT',
          corpo: {
            despesasFixasMensais: lerDecimal(
              form.despesasFixasMensais,
              'Despesas fixas',
            ),
            faturamentoMensal: exigirPositivo(
              form.faturamentoMensal,
              'Faturamento',
            ),
            percentualImpostos: lerDecimal(form.percentualImpostos, 'Impostos'),
            percentualMargemAlvo: lerDecimal(
              form.percentualMargemAlvo,
              'Margem desejada',
            ),
          },
        }),
      )
    )
      atualizar();
  }
  return (
    <section className="painel painel-interno" id="custos">
      <h2>
        <Wallet size={21} /> Custos e margem
      </h2>
      <form className="pilha" onSubmit={(e) => void salvar(e)}>
        <div className="linha-campos">
          {campos.map(([id, titulo]) => (
            <Campo key={id} titulo={titulo}>
              <EntradaCusto
                dinheiro={
                  id === 'despesasFixasMensais' || id === 'faturamentoMensal'
                }
                required
                inputMode="decimal"
                value={form[id]}
                onChange={(e) => setForm({ ...form, [id]: e.target.value })}
              />
            </Campo>
          ))}
        </div>
        {dados && (
          <p className="texto-suave">
            Despesas fixas sobre a venda: {moeda(dados.despesasFixasMensais)} ÷{' '}
            {moeda(dados.faturamentoMensal)} ={' '}
            <strong>{percentual(dados.percentualDespesasFixas)}</strong>
          </p>
        )}
        <Erro mensagem={acao.erro} />
        <button className="botao" disabled={acao.ocupado}>
          Salvar custos
        </button>
      </form>
    </section>
  );
}

function Usuarios({ aoSalvar }: { aoSalvar(): void }) {
  const consulta = useConsulta<Usuario[]>('/usuarios');
  const [nome, setNome] = useState('');
  const [email, setEmail] = useState('');
  const [senha, setSenha] = useState('');
  const [perfil, setPerfil] = useState<Perfil>('OPERADOR');
  const acao = useAcao();
  async function salvar(e: FormEvent) {
    e.preventDefault();
    if (
      await acao.executar((token) =>
        api('/usuarios', {
          token,
          metodo: 'POST',
          corpo: { nome: nome.trim(), email: email.trim(), senha, perfil },
        }),
      )
    ) {
      setNome('');
      setEmail('');
      setSenha('');
      setPerfil('OPERADOR');
      consulta.recarregar();
      aoSalvar();
    }
  }
  return (
    <section className="painel painel-interno" id="usuarios">
      <h2>
        <CircleUserRound size={21} /> Usuários
      </h2>
      <Estado
        carregando={consulta.carregando}
        erro={consulta.erro}
        tentar={consulta.recarregar}
      >
        <ul className="historico">
          {consulta.dados?.map((usuario) => (
            <li key={usuario.id}>
              <strong>{usuario.nome}</strong>
              <span>
                {usuario.email} · {usuario.perfil}
              </span>
            </li>
          ))}
        </ul>
      </Estado>
      <form className="pilha" onSubmit={(e) => void salvar(e)}>
        <div className="linha-campos">
          <Campo titulo="Nome do usuário">
            <input
              required
              maxLength={120}
              value={nome}
              onChange={(e) => setNome(e.target.value)}
            />
          </Campo>
          <Campo titulo="E-mail do usuário">
            <input
              required
              type="email"
              maxLength={254}
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
          </Campo>
          <Campo titulo="Senha provisória">
            <input
              required
              type="password"
              minLength={12}
              maxLength={72}
              autoComplete="new-password"
              value={senha}
              onChange={(e) => setSenha(e.target.value)}
            />
          </Campo>
          <Select<Perfil>
            label="Perfil"
            value={perfil}
            onChange={setPerfil}
            options={[
              { value: 'OPERADOR', label: 'Operador' },
              { value: 'ADMIN', label: 'Administrador' },
            ]}
          />
        </div>
        <Erro mensagem={acao.erro} />
        <button className="botao" disabled={acao.ocupado}>
          Adicionar usuário
        </button>
      </form>
    </section>
  );
}

function Senha() {
  return (
    <section id="seguranca" className="painel painel-interno painel-seguranca">
      <CabecalhoSecao
        titulo="Minha senha"
        descricao="Após a troca, entre novamente com a nova senha."
        acao={<KeyRound size={19} aria-hidden="true" />}
      />
      <FormularioTrocaSenha />
    </section>
  );
}

export function ConfiguracoesPage() {
  const { sessao } = useSessao();
  const admin = sessao?.usuario.perfil === 'ADMIN';
  const estabelecimento = useOutletContext<ContextoGestao>();
  const [status, setStatus] = useState('');
  const atualizar = (mensagem: string) => {
    estabelecimento.recarregar();
    setStatus(mensagem);
  };

  return (
    <>
      <Cabecalho
        titulo="Configurações"
        descricao={
          admin
            ? 'Gerencie o estabelecimento, os canais de venda e os acessos.'
            : 'Gerencie a senha da sua conta.'
        }
      />
      {status && <Sucesso mensagem={status} />}
      {admin && (
        <nav className="config-navegacao" aria-label="Seções de configurações">
          <a href="#estabelecimento">Estabelecimento</a>
          <a href="#custos">Custos e margem</a>
          <a href="#canais">Canais de venda</a>
          <a href="#usuarios">Usuários</a>
          <a href="#seguranca">Minha senha</a>
        </nav>
      )}
      <div className={admin ? 'config-grade' : 'config-individual'}>
        {admin && (
          <div className="config-coluna">
            <Estado
              carregando={estabelecimento.carregando}
              erro={estabelecimento.erro}
              tentar={estabelecimento.recarregar}
            >
              {estabelecimento.dados && (
                <>
                  <section
                    className="painel painel-interno"
                    id="estabelecimento"
                  >
                    <h2>
                      <Store size={21} /> Estabelecimento
                    </h2>
                    <DadosNegocio
                      dados={estabelecimento.dados}
                      atualizar={() =>
                        atualizar('Nome do estabelecimento salvo.')
                      }
                    />
                  </section>
                  <Custos
                    dados={estabelecimento.dados.configuracao}
                    atualizar={() => atualizar('Configuração de custos salva.')}
                  />
                </>
              )}
            </Estado>
            <CanaisConfiguracao
              dados={estabelecimento.dados}
              recarregarDados={estabelecimento.recarregar}
              aoSalvar={setStatus}
            />
            <Usuarios aoSalvar={() => setStatus('Usuário cadastrado.')} />
          </div>
        )}
        <Senha />
      </div>
    </>
  );
}
