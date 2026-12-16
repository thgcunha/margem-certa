import { useState } from 'react';
import { useAcao } from '../hooks/useAcao';
import { useConsulta } from '../hooks/useConsulta';
import { api } from '../lib/api';
import { decimalVisivel, moeda } from '../lib/formatos';
import type { Ingrediente } from '../types';
import { Campo, Erro, Janela, Tabela } from './ui';
import { Select } from './ui/Select';

interface ItemNota {
  numero: number;
  produto: string;
  unidade: string;
  quantidade: string;
  valorTotal: string;
  unidadeAceita: boolean;
}
interface Alteracao {
  item: number;
  ingredienteId: string;
  ingrediente: string;
  precoAnterior: string;
  precoNovo: string;
}
interface Previa {
  itens: ItemNota[];
  alteracoes: Alteracao[];
}

const rota = '/estabelecimentos/atual/importacoes/nfe';

export function ImportarNfe({
  fechar,
  aoImportar,
}: {
  fechar(): void;
  aoImportar(mensagem: string): void;
}) {
  const [arquivo, setArquivo] = useState<File>();
  const [xml, setXml] = useState('');
  const [previa, setPrevia] = useState<Previa>();
  const [vinculos, setVinculos] = useState<Record<number, string>>({});
  const ingredientes = useConsulta<Ingrediente[]>('/ingredientes', {
    todos: true,
  });
  const acao = useAcao();
  const opcoes = (ingredientes.dados ?? []).map(({ id, nome }) => ({
    value: id,
    label: nome,
  }));
  const selecionados = Object.entries(vinculos)
    .filter(([, id]) => id)
    .map(([item, ingredienteId]) => ({ item: Number(item), ingredienteId }));

  async function lerNota() {
    if (!arquivo) return;
    await acao.executar(async (token) => {
      if (arquivo.size > 1024 * 1024)
        throw new Error('Escolha um XML de até 1 MiB.');
      const conteudo = new TextDecoder('utf-8', { fatal: true }).decode(
        await arquivo.arrayBuffer(),
      );
      const resposta = await api<Previa>(rota + '/previa', {
        token,
        metodo: 'POST',
        corpo: { xml: conteudo },
      });
      setXml(conteudo);
      setPrevia(resposta);
      setVinculos({});
    });
  }

  async function revisar() {
    await acao.executar(async (token) => {
      const resposta = await api<Previa>(rota + '/previa', {
        token,
        metodo: 'POST',
        corpo: { xml, vinculos: selecionados },
      });
      setPrevia(resposta);
    });
  }

  async function confirmar() {
    if (!previa?.alteracoes.length) return;
    await acao.executar(async (token) => {
      const dados = previa.alteracoes.map(
        ({ item, ingredienteId, precoAnterior, precoNovo }) => ({
          item,
          ingredienteId,
          precoAnterior,
          precoNovo,
        }),
      );
      const resposta = await api<{ atualizados: number; alertas: number }>(
        rota + '/confirmar',
        {
          token,
          metodo: 'POST',
          corpo: { xml, vinculos: dados },
        },
      );
      aoImportar(
        resposta.atualizados === 0
          ? 'Nenhum preço precisou mudar.'
          : `Preços atualizados: ${resposta.atualizados}. Quedas de margem registradas: ${resposta.alertas}.`,
      );
    });
  }

  return (
    <Janela
      titulo="Atualizar preços por NF-e"
      variante="larga"
      fechar={() => {
        if (!acao.ocupado) fechar();
      }}
    >
      <div className="pilha" aria-busy={acao.ocupado}>
        <Campo titulo="XML da NF-e">
          <input
            type="file"
            accept=".xml,text/xml,application/xml"
            disabled={acao.ocupado}
            onChange={(evento) => {
              setArquivo(evento.currentTarget.files?.[0]);
              setPrevia(undefined);
              setVinculos({});
              setXml('');
            }}
          />
        </Campo>
        <div className="acoes-cenarios">
          <button
            className="botao botao-sec"
            type="button"
            disabled={!arquivo || acao.ocupado}
            onClick={() => void lerNota()}
          >
            Ler nota
          </button>
          {previa && (
            <button
              className="botao botao-sec"
              type="button"
              disabled={!selecionados.length || acao.ocupado}
              onClick={() => void revisar()}
            >
              Revisar preços
            </button>
          )}
        </div>
        {previa && (
          <div className="pilha">
            <p className="texto-suave">
              Vincule apenas os itens que deseja usar para atualizar preços.
            </p>
            <Erro mensagem={ingredientes.erro} />
            {previa.itens.map((item) => (
              <div className="ficha-item" key={item.numero}>
                <strong>
                  {item.numero}. {item.produto}
                </strong>
                <span>
                  {decimalVisivel(item.quantidade)} {item.unidade} ·{' '}
                  {moeda(item.valorTotal)}
                </span>
                {item.unidadeAceita ? (
                  <Select
                    label={`Ingrediente do item ${item.numero}`}
                    searchable
                    value={vinculos[item.numero] ?? ''}
                    options={[{ value: '', label: 'Ignorar item' }, ...opcoes]}
                    disabled={acao.ocupado || ingredientes.carregando}
                    onChange={(valor) => {
                      setVinculos((atuais) => ({
                        ...atuais,
                        [item.numero]: valor,
                      }));
                      setPrevia(
                        (atual) => atual && { ...atual, alteracoes: [] },
                      );
                    }}
                  />
                ) : (
                  <p className="texto-suave">
                    Unidade sem conversão no cadastro.
                  </p>
                )}
              </div>
            ))}
          </div>
        )}
        {previa && previa.alteracoes.length > 0 && (
          <>
            <Tabela titulo="Prévia de preços por embalagem">
              <thead>
                <tr>
                  <th scope="col">Ingrediente</th>
                  <th scope="col">Atual</th>
                  <th scope="col">Novo</th>
                </tr>
              </thead>
              <tbody>
                {previa.alteracoes.map((item) => (
                  <tr key={item.item}>
                    <td>{item.ingrediente}</td>
                    <td>{moeda(item.precoAnterior)}</td>
                    <td>{moeda(item.precoNovo)}</td>
                  </tr>
                ))}
              </tbody>
            </Tabela>
            <button
              className="botao"
              type="button"
              disabled={acao.ocupado}
              onClick={() => void confirmar()}
            >
              Confirmar atualização
            </button>
          </>
        )}
        <Erro mensagem={acao.erro} />
      </div>
    </Janela>
  );
}
