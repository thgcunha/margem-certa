import { useCallback, useEffect, useState } from 'react';
import { api, ErroApi, listarTodos, mensagemDeErro } from '../lib/api';
import { useSessao } from './sessao';

interface Consulta<T> {
  chave: string;
  dados?: T;
  erro?: string;
}

export function useConsulta<T>(
  rota: string | null,
  opcoes: { publica?: boolean; todos?: boolean } = {},
) {
  const { sessao, sair } = useSessao();
  const token = opcoes.publica ? undefined : sessao?.accessToken;
  const todos = opcoes.todos === true;
  const [revisao, setRevisao] = useState(0);
  const [consulta, setConsulta] = useState<Consulta<T>>();
  const chave = `${rota ?? ''}:${revisao}`;

  useEffect(() => {
    if (!rota) return;
    const controller = new AbortController();
    const request = { signal: controller.signal, token };
    const promessa = todos
      ? (listarTodos(rota, request) as Promise<T>)
      : api<T>(rota, request);
    promessa
      .then((dados) => {
        if (!controller.signal.aborted) setConsulta({ chave, dados });
      })
      .catch((erro: unknown) => {
        if (controller.signal.aborted) return;
        if (token && erro instanceof ErroApi && erro.status === 401) sair();
        setConsulta({ chave, erro: mensagemDeErro(erro) });
      });
    return () => controller.abort();
  }, [rota, todos, token, chave, sair]);

  const recarregar = useCallback(() => setRevisao((n) => n + 1), []);
  const atual = consulta?.chave === chave ? consulta : undefined;

  return {
    dados: atual?.dados,
    erro: atual?.erro,
    carregando: Boolean(rota && !atual),
    recarregar,
  };
}
