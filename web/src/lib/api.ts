import type { Pagina } from '../types';

const origem = (
  import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000'
).replace(/\/$/u, '');

interface Opcoes {
  token?: string;
  metodo?: string;
  corpo?: unknown;
  signal?: AbortSignal;
}

export class ErroApi extends Error {
  constructor(
    readonly status: number,
    mensagem: string,
  ) {
    super(mensagem);
  }
}

async function requisitar(rota: string, opcoes: Opcoes): Promise<Response> {
  const headers = new Headers({ Accept: 'application/json' });
  if (opcoes.token) headers.set('Authorization', `Bearer ${opcoes.token}`);
  const formulario = opcoes.corpo instanceof FormData;
  if (opcoes.corpo !== undefined && !formulario)
    headers.set('Content-Type', 'application/json');

  let resposta: Response;
  try {
    resposta = await fetch(origem + rota, {
      method: opcoes.metodo ?? 'GET',
      body:
        opcoes.corpo instanceof FormData
          ? opcoes.corpo
          : JSON.stringify(opcoes.corpo),
      headers,
      signal: opcoes.signal,
    });
  } catch (erro) {
    if (opcoes.signal?.aborted) throw erro;
    throw new ErroApi(
      0,
      'A API está indisponível. Confira a conexão e tente novamente.',
    );
  }

  if (!resposta.ok) {
    const dados: {
      message?: string | string[];
      detalhes?: { campo: string; mensagem: string }[];
    } = await resposta.json().catch(() => ({}));
    const campos = dados.detalhes
      ?.map(({ campo, mensagem }) =>
        campo ? `${campo} — ${mensagem}` : mensagem,
      )
      .join(' ');
    const base = Array.isArray(dados.message)
      ? dados.message.join(' ')
      : dados.message;
    throw new ErroApi(
      resposta.status,
      campos || base || 'Não foi possível concluir a solicitação.',
    );
  }

  return resposta;
}

export async function api<T>(rota: string, opcoes: Opcoes = {}): Promise<T> {
  const resposta = await requisitar(rota, opcoes);
  return (resposta.status === 204 ? undefined : await resposta.json()) as T;
}

export async function baixarArquivo(
  rota: string,
  nome: string,
  token?: string,
) {
  const resposta = await requisitar(rota, { token });
  const url = URL.createObjectURL(await resposta.blob());
  const a = document.createElement('a');
  a.href = url;
  a.download = nome;
  document.body.append(a);
  a.click();
  a.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export async function listarTodos<T>(
  rota: string,
  opcoes: Opcoes,
): Promise<T[]> {
  const tamanho = 100;
  const primeira = await api<Pagina<T>>(
    `${rota}?pagina=1&tamanho=${tamanho}`,
    opcoes,
  );
  const itens = [...primeira.itens];
  for (
    let pagina = 2;
    pagina <= Math.ceil(primeira.total / tamanho);
    pagina += 1
  ) {
    itens.push(
      ...(
        await api<Pagina<T>>(
          `${rota}?pagina=${pagina}&tamanho=${tamanho}`,
          opcoes,
        )
      ).itens,
    );
  }
  return itens;
}

export function rotaPaginada(
  rota: string,
  pagina: number,
  busca: string,
  tamanho = 10,
): string {
  const parametros = new URLSearchParams({
    pagina: String(pagina),
    tamanho: String(tamanho),
  });
  if (busca.trim()) parametros.set('busca', busca.trim());
  return `${rota}?${parametros}`;
}

export function mensagemDeErro(erro: unknown): string {
  return erro instanceof Error
    ? erro.message
    : 'Ocorreu um problema. Tente novamente.';
}
