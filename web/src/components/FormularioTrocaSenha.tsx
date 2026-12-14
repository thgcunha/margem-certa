import { useState, type FormEvent } from 'react';
import { useSessao } from '../hooks/sessao';
import { useAcao } from '../hooks/useAcao';
import { api } from '../lib/api';
import { avisoSenhaAlterada } from '../lib/feedback';
import { CampoSenha, Erro } from './ui';

export function FormularioTrocaSenha({
  provisoria = false,
}: {
  provisoria?: boolean;
}) {
  const { sair } = useSessao();
  const [senhaAtual, setSenhaAtual] = useState('');
  const [senhaNova, setSenhaNova] = useState('');
  const [confirmacao, setConfirmacao] = useState('');
  const [erroCampo, setErroCampo] = useState<'tamanho' | 'confirmacao'>();
  const acao = useAcao();

  async function salvar(e: FormEvent) {
    e.preventDefault();
    if (new TextEncoder().encode(senhaNova).length > 72) {
      setErroCampo('tamanho');
      return;
    }
    if (senhaNova !== confirmacao) {
      setErroCampo('confirmacao');
      return;
    }
    setErroCampo(undefined);
    if (
      await acao.executar(
        (token) =>
          api('/usuarios/me/senha', {
            token,
            metodo: 'PATCH',
            corpo: { senhaAtual, senhaNova },
          }),
        false,
      )
    ) {
      sessionStorage.setItem(avisoSenhaAlterada, '1');
      sair();
    }
  }

  return (
    <form
      className="pilha"
      aria-busy={acao.ocupado}
      onSubmit={(e) => void salvar(e)}
    >
      <CampoSenha
        titulo={provisoria ? 'Senha provisória' : 'Senha atual'}
        autoComplete="current-password"
        autoFocus={provisoria}
        required
        value={senhaAtual}
        onChange={(e) => setSenhaAtual(e.target.value)}
      />
      <div className="pilha-compacta">
        <CampoSenha
          titulo="Nova senha"
          autoComplete="new-password"
          required
          minLength={12}
          maxLength={72}
          value={senhaNova}
          aria-describedby={
            erroCampo === 'tamanho' ? 'regra-senha erro-senha' : 'regra-senha'
          }
          aria-invalid={erroCampo === 'tamanho' || undefined}
          onChange={(e) => {
            setSenhaNova(e.target.value);
            setErroCampo(undefined);
          }}
        />
        <p id="regra-senha" className="texto-suave">
          Use pelo menos 12 caracteres, até o limite de 72 bytes.
        </p>
      </div>
      <CampoSenha
        titulo="Confirme a nova senha"
        autoComplete="new-password"
        required
        value={confirmacao}
        aria-describedby={
          erroCampo === 'confirmacao' ? 'erro-senha' : undefined
        }
        aria-invalid={erroCampo === 'confirmacao' || undefined}
        onChange={(e) => {
          setConfirmacao(e.target.value);
          setErroCampo(undefined);
        }}
      />
      <Erro
        id="erro-senha"
        mensagem={
          erroCampo === 'confirmacao'
            ? 'As duas senhas novas precisam ser iguais.'
            : erroCampo === 'tamanho'
              ? 'A nova senha ultrapassa 72 bytes.'
              : acao.erro
        }
      />
      <button className="botao" disabled={acao.ocupado}>
        {acao.ocupado ? 'Salvando…' : 'Trocar senha'}
      </button>
    </form>
  );
}
