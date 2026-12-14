import { useCallback, useState, type ReactNode } from 'react';
import { api } from '../lib/api';
import type { Sessao } from '../types';
import { ContextoSessao } from './sessao';

const chave = 'precifica.sessao.v1';

interface RegistroSessao {
  dados: Sessao;
  expiraEm: number;
}

function recuperar(): Sessao | null {
  try {
    const registro = JSON.parse(
      sessionStorage.getItem(chave) ?? 'null',
    ) as RegistroSessao | null;
    return registro?.dados.accessToken && registro.expiraEm > Date.now()
      ? registro.dados
      : null;
  } catch {
    return null;
  }
}

export function SessaoProvider({ children }: { children: ReactNode }) {
  const [sessao, setSessao] = useState(recuperar);

  const entrar = useCallback(async (email: string, senha: string) => {
    const dados = await api<Sessao>('/auth/login', {
      metodo: 'POST',
      corpo: { email, senha },
    });
    sessionStorage.setItem(
      chave,
      JSON.stringify({ dados, expiraEm: Date.now() + dados.expiresIn * 1000 }),
    );
    setSessao(dados);
  }, []);

  const sair = useCallback(() => {
    sessionStorage.removeItem(chave);
    setSessao(null);
  }, []);

  return (
    <ContextoSessao.Provider value={{ sessao, entrar, sair }}>
      {children}
    </ContextoSessao.Provider>
  );
}
