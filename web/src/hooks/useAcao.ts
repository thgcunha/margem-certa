import { useState } from 'react';
import { ErroApi, mensagemDeErro } from '../lib/api';
import { useSessao } from './sessao';

export function useAcao() {
  const { sessao, sair } = useSessao();
  const [estado, setEstado] = useState<{ ocupado: boolean; erro?: string }>({
    ocupado: false,
  });

  async function executar(
    acao: (token?: string) => Promise<unknown>,
    encerrarEm401 = true,
  ): Promise<boolean> {
    setEstado({ ocupado: true });
    try {
      await acao(sessao?.accessToken);
      setEstado({ ocupado: false });
      return true;
    } catch (erro) {
      if (
        encerrarEm401 &&
        sessao &&
        erro instanceof ErroApi &&
        erro.status === 401
      )
        sair();
      setEstado({ ocupado: false, erro: mensagemDeErro(erro) });
      return false;
    }
  }

  return { ...estado, executar };
}
