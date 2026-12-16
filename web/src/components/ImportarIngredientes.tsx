import { useState } from 'react';
import { useAcao } from '../hooks/useAcao';
import { api } from '../lib/api';
import { decimalVisivel, moeda } from '../lib/formatos';
import type { Unidade } from '../types';
import { Campo, Erro, Janela, Tabela } from './ui';

interface ResultadoImportacao {
  validos: {
    linha: number;
    ingrediente: {
      nome: string;
      precoEmbalagem: string;
      quantidadeEmbalagem: string;
      unidadeEmbalagem: Unidade;
    };
  }[];
  erros: { linha: number; campo: string | null; mensagem: string }[];
  importados: number;
}

const rotulos: Readonly<Record<string, string>> = {
  nome: 'Nome',
  precoEmbalagem: 'Preço da embalagem',
  quantidadeEmbalagem: 'Quantidade da embalagem',
  unidadeEmbalagem: 'Unidade',
};

async function lerArquivo(arquivo: File): Promise<string> {
  const dados = await arquivo.arrayBuffer();
  try {
    return new TextDecoder('utf-8', { fatal: true }).decode(dados);
  } catch {
    throw new Error('Salve o arquivo CSV no formato UTF-8.');
  }
}

export function ImportarIngredientes({
  formato,
  fechar,
  aoImportar,
}: {
  formato: 'csv' | 'xlsx';
  fechar(): void;
  aoImportar(quantidade: number): void;
}) {
  const [arquivo, setArquivo] = useState<File>();
  const [resultado, setPrevia] = useState<ResultadoImportacao>();
  const acao = useAcao();
  const linhasComErro = new Set(resultado?.erros.map(({ linha }) => linha))
    .size;

  async function enviar(confirmar: boolean) {
    if (!arquivo || acao.ocupado || (confirmar && !resultado)) return;

    await acao.executar(async (token) => {
      if (arquivo.size > 1024 * 1024)
        throw new Error('Escolha um arquivo de até 1 MiB.');
      let corpo: unknown;
      if (formato === 'xlsx') {
        const formulario = new FormData();
        formulario.set('arquivo', arquivo);
        formulario.set('confirmar', String(confirmar));
        corpo = formulario;
      } else {
        corpo = { csv: await lerArquivo(arquivo), confirmar };
      }
      const resposta = await api<ResultadoImportacao>(
        `/ingredientes/importacao-${formato}`,
        { token, metodo: 'POST', corpo },
      );
      if (resposta.importados > 0) aoImportar(resposta.importados);
      else setPrevia(resposta);
    });
  }

  return (
    <Janela
      titulo="Importar ingredientes"
      variante="larga"
      fechar={() => {
        if (!acao.ocupado) fechar();
      }}
    >
      <form
        className="pilha"
        aria-busy={acao.ocupado}
        onSubmit={(evento) => {
          evento.preventDefault();
          void enviar(false);
        }}
      >
        <p className="texto-suave">
          {formato === 'csv'
            ? 'Escolha um CSV em UTF-8 com até 500 ingredientes.'
            : 'Use as colunas do modelo na primeira aba do XLSX, com até 500 linhas de dados.'}{' '}
          <a href="/modelo-ingredientes.csv" download>
            Baixar modelo CSV
          </a>
        </p>
        <Campo titulo={`Arquivo ${formato.toUpperCase()}`}>
          <input
            type="file"
            accept={`.${formato}`}
            required
            disabled={acao.ocupado}
            onChange={(evento) => {
              setArquivo(evento.currentTarget.files?.[0]);
              setPrevia(undefined);
            }}
          />
        </Campo>
        <div className="acoes-cenarios">
          <button
            className="botao botao-sec"
            disabled={!arquivo || acao.ocupado}
          >
            Validar arquivo
          </button>
          <button
            className="botao"
            type="button"
            onClick={() => void enviar(true)}
            disabled={
              !resultado ||
              !resultado.validos.length ||
              linhasComErro > 0 ||
              acao.ocupado
            }
          >
            Confirmar importação
          </button>
        </div>
        <Erro mensagem={acao.erro} />
      </form>
      {resultado && (
        <div className="pilha">
          <p role="status">
            {resultado.validos.length}{' '}
            {resultado.validos.length === 1 ? 'linha válida' : 'linhas válidas'}
            .
            {linhasComErro > 0 && (
              <>
                {' '}
                Corrija {linhasComErro}{' '}
                {linhasComErro === 1 ? 'linha' : 'linhas'} para importar.
              </>
            )}
          </p>
          {resultado.erros.length > 0 && (
            <ul aria-label={`Erros do ${formato.toUpperCase()}`}>
              {resultado.erros.map(({ linha, campo, mensagem }, indice) => (
                <li key={`${linha}-${campo}-${indice}`}>
                  Linha {linha}
                  {campo && ` · ${rotulos[campo] ?? campo}`} — {mensagem}
                </li>
              ))}
            </ul>
          )}
          {resultado.validos.length > 0 && (
            <Tabela titulo="Ingredientes validados">
              <thead>
                <tr>
                  <th scope="col">Linha</th>
                  <th scope="col">Ingrediente</th>
                  <th scope="col">Embalagem</th>
                  <th scope="col">Preço</th>
                </tr>
              </thead>
              <tbody>
                {resultado.validos.map(({ linha, ingrediente }) => (
                  <tr key={linha}>
                    <td>{linha}</td>
                    <td>{ingrediente.nome}</td>
                    <td>
                      {decimalVisivel(ingrediente.quantidadeEmbalagem)}{' '}
                      {ingrediente.unidadeEmbalagem}
                    </td>
                    <td>{moeda(ingrediente.precoEmbalagem)}</td>
                  </tr>
                ))}
              </tbody>
            </Tabela>
          )}
        </div>
      )}
    </Janela>
  );
}
