import { ajudaTaxas, avisoTaxaZero } from '../lib/canais';
import { Select } from './ui/Select';
import { useState, type FormEvent } from 'react';
import { Campo, Erro, Janela, Tabela } from './ui';
import { SituacaoMargem } from './Rentabilidade';
import { useConsulta } from '../hooks/useConsulta';
import { useAcao } from '../hooks/useAcao';
import { api } from '../lib/api';
import { decimalVisivel, lerDecimal, moeda, percentual } from '../lib/formatos';
import type { Calculo, Canal, Receita } from '../types';

function LinhaCanal({ receitaId, canal }: { receitaId: string; canal: Canal }) {
  const consulta = useConsulta<Calculo>(
    `/calculo/receitas/${receitaId}/canais/${canal.id}`,
  );
  const dado = consulta.dados;
  return (
    <tr>
      <th scope="row">
        {canal.nome}
        {canal.taxaNaoConfigurada && (
          <small className="etiqueta etiqueta-amarela" title={avisoTaxaZero}>
            Taxa não configurada
          </small>
        )}
      </th>
      {consulta.carregando || consulta.erro ? (
        <td colSpan={6}>
          {consulta.carregando ? (
            'Carregando…'
          ) : (
            <Erro mensagem={consulta.erro} />
          )}
        </td>
      ) : (
        <>
          <td className="numero">{moeda(dado?.precoSugerido)}</td>
          <td className="numero">
            {dado?.precoPraticado == null
              ? 'Sem preço'
              : moeda(dado.precoPraticado)}
          </td>
          <td className="numero">{percentual(canal.taxaTotal)}</td>
          <td className="numero">
            {dado?.lucroUnitario == null
              ? 'Sem preço'
              : moeda(dado.lucroUnitario)}
          </td>
          <td className="numero">
            {dado?.percentualMargemReal == null
              ? 'Sem preço'
              : percentual(dado.percentualMargemReal)}
          </td>
          <td>
            {dado && (
              <SituacaoMargem
                margem={dado.percentualMargemReal}
                meta={dado.percentualMargemAlvo}
              />
            )}
          </td>
        </>
      )}
    </tr>
  );
}

export function CompararCanais({
  receita,
  canais,
  fechar,
}: {
  receita: Receita;
  canais: Canal[];
  fechar(): void;
}) {
  return (
    <Janela titulo="Comparar canais" fechar={fechar} variante="larga">
      <p className="texto-suave">
        {receita.nome}. {ajudaTaxas}
      </p>
      <Tabela titulo="Preços e margens por canal">
        <thead>
          <tr>
            <th>Canal</th>
            <th scope="col" className="numero">
              Preço sugerido
            </th>
            <th scope="col" className="numero">
              Preço praticado
            </th>
            <th scope="col" className="numero">
              Taxa total
            </th>
            <th scope="col" className="numero">
              Lucro por unidade
            </th>
            <th scope="col" className="numero">
              Margem real
            </th>
            <th scope="col">Situação</th>
          </tr>
        </thead>
        <tbody>
          {canais.map((canal) => (
            <LinhaCanal key={canal.id} receitaId={receita.id} canal={canal} />
          ))}
        </tbody>
      </Tabela>
    </Janela>
  );
}

export function SimularCenario({
  receita,
  calculo,
  rota,
  fechar,
}: {
  receita: Receita;
  calculo: Calculo;
  rota: string;
  fechar(): void;
}) {
  const [ingredienteId, setIngredienteId] = useState('');
  const [preco, setPreco] = useState('');
  const [margem, setMargem] = useState(
    decimalVisivel(calculo.percentualMargemAlvo),
  );
  const [taxas, setTaxas] = useState({
    comissao: decimalVisivel(calculo.canal.comissao),
    taxaPagamento: decimalVisivel(calculo.canal.taxaPagamento),
    taxaEntrega: decimalVisivel(calculo.canal.taxaEntrega),
  });
  const [resultado, setResultado] = useState<Calculo>();
  const acao = useAcao();

  async function calcular(e: FormEvent) {
    e.preventDefault();
    setResultado(undefined);
    await acao.executar(async (token) => {
      const corpo = {
        percentualMargemAlvo: lerDecimal(margem, 'Margem desejada'),
        comissao: lerDecimal(taxas.comissao, 'Comissão'),
        taxaPagamento: lerDecimal(taxas.taxaPagamento, 'Taxa de pagamento'),
        taxaEntrega: lerDecimal(taxas.taxaEntrega, 'Taxa de entrega'),
        ...(ingredienteId && {
          ingrediente: {
            id: ingredienteId,
            precoEmbalagem: lerDecimal(preco, 'Preço do ingrediente'),
          },
        }),
      };
      setResultado(
        await api<Calculo>(`${rota}/simulacao`, {
          token,
          metodo: 'POST',
          corpo,
        }),
      );
    });
  }

  return (
    <Janela titulo="Simular cenário" fechar={fechar}>
      <p className="texto-suave">
        Teste valores para {calculo.canal.nome}. O cenário é uma prévia sem
        gravação.
      </p>
      <form className="pilha" onSubmit={(e) => void calcular(e)}>
        <fieldset
          className="linha-campos grupo-sem-borda"
          disabled={acao.ocupado}
        >
          <Campo titulo="Margem desejada (%)">
            <input
              inputMode="decimal"
              required
              value={margem}
              onChange={(e) => {
                setMargem(e.target.value);
                setResultado(undefined);
              }}
            />
          </Campo>
          {(
            [
              ['comissao', 'Comissão (%)'],
              ['taxaPagamento', 'Taxa de pagamento (%)'],
              ['taxaEntrega', 'Taxa de entrega (%)'],
            ] as const
          ).map(([chave, rotulo]) => (
            <Campo key={chave} titulo={rotulo}>
              <input
                required
                inputMode="decimal"
                value={taxas[chave]}
                onChange={(e) => {
                  setTaxas((atual) => ({ ...atual, [chave]: e.target.value }));
                  setResultado(undefined);
                }}
              />
            </Campo>
          ))}
          <Select
            label="Ingrediente para simular"
            searchable
            disabled={acao.ocupado}
            value={ingredienteId}
            options={[
              { value: '', label: 'Manter os valores dos ingredientes' },
              ...receita.itens.map(({ ingrediente }) => ({
                value: ingrediente.id,
                label: ingrediente.nome,
              })),
            ]}
            onChange={(value) => {
              const escolhido = receita.itens.find(
                ({ ingrediente }) => ingrediente.id === value,
              );
              setIngredienteId(value);
              setPreco(
                escolhido
                  ? decimalVisivel(escolhido.ingrediente.precoEmbalagem)
                  : '',
              );
              setResultado(undefined);
            }}
          />
          {ingredienteId && (
            <Campo titulo="Preço simulado da embalagem (R$)">
              <input
                required
                inputMode="decimal"
                value={preco}
                onChange={(e) => {
                  setPreco(e.target.value);
                  setResultado(undefined);
                }}
              />
            </Campo>
          )}
        </fieldset>
        <Erro mensagem={acao.erro} />
        <button className="botao" disabled={acao.ocupado}>
          {acao.ocupado ? 'Calculando…' : 'Calcular cenário'}
        </button>
      </form>
      {resultado && (
        <div className="resultado-simulacao">
          <p role="status" className="texto-suave">
            Cenário calculado.
          </p>
          <Tabela titulo="Valores atuais e simulados">
            <thead>
              <tr>
                <th>Indicador</th>
                <th>Atual</th>
                <th>Simulado</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <th scope="row">Custo direto por unidade</th>
                <td>{moeda(calculo.custoDiretoUnitario)}</td>
                <td>{moeda(resultado.custoDiretoUnitario)}</td>
              </tr>
              <tr>
                <th scope="row">Preço sugerido</th>
                <td>{moeda(calculo.precoSugerido)}</td>
                <td>
                  <strong>{moeda(resultado.precoSugerido)}</strong>
                </td>
              </tr>
              <tr>
                <th scope="row">Margem no preço praticado</th>
                <td>
                  {calculo.percentualMargemReal === null
                    ? 'Sem preço'
                    : percentual(calculo.percentualMargemReal)}
                </td>
                <td>
                  {resultado.percentualMargemReal === null
                    ? 'Sem preço'
                    : percentual(resultado.percentualMargemReal)}
                </td>
              </tr>
            </tbody>
          </Tabela>
        </div>
      )}
    </Janela>
  );
}
