import { createContext, useContext } from 'react';
import type { Sessao } from '../types';

export interface EstadoSessao {
  sessao: Sessao | null;
  entrar(email: string, senha: string): Promise<void>;
  sair(): void;
}

export const ContextoSessao = createContext<EstadoSessao | null>(null);

export function useSessao(): EstadoSessao {
  const contexto = useContext(ContextoSessao);
  if (!contexto) throw new Error('Contexto de sessão indisponível.');
  return contexto;
}
