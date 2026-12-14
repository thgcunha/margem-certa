export type DecimalTexto = string;
export type Unidade = 'g' | 'kg' | 'ml' | 'l' | 'un';
export type Perfil = 'ADMIN' | 'OPERADOR';
export type TipoCanal =
  | 'PRESENCIAL'
  | 'MARKETPLACE'
  | 'CARDAPIO_DIGITAL'
  | 'ENTREGA_PROPRIA'
  | 'PERSONALIZADO';

export interface Usuario {
  id: string;
  estabelecimentoId: string;
  nome: string;
  email: string;
  perfil: Perfil;
  precisaTrocarSenha: boolean;
}

export interface Sessao {
  accessToken: string;
  expiresIn: number;
  usuario: Usuario;
}

export interface Pagina<T> {
  itens: T[];
  pagina: number;
  tamanho: number;
  total: number;
}

export interface Ingrediente {
  id: string;
  nome: string;
  precoEmbalagem: DecimalTexto;
  embalagem: { quantidade: DecimalTexto; unidade: Unidade };
  atualizadoEm: string | null;
  custoReferencia: { valor: DecimalTexto; unidade: 'kg' | 'l' | 'un' };
}

export interface AlteracaoPreco {
  precoAnterior: DecimalTexto;
  precoNovo: DecimalTexto;
  registradoEm: string;
}

export interface ItemReceita {
  ingrediente: Ingrediente;
  quantidadeUsada: { quantidade: DecimalTexto; unidade: Unidade };
  fatorCorrecao: DecimalTexto;
}

export interface Receita {
  id: string;
  nome: string;
  descricao: string | null;
  rendimentoTeorico: DecimalTexto;
  percentualPerda: DecimalTexto;
  custoEmbalagem: DecimalTexto;
  custoGasEnergia: DecimalTexto;
  custoMaoDeObra: DecimalTexto;
  itens: ItemReceita[];
}

export interface Canal {
  id: string;
  tipo: TipoCanal;
  nome: string;
  modelo: string | null;
  comissao: DecimalTexto;
  taxaPagamento: DecimalTexto;
  taxaEntrega: DecimalTexto;
  taxaTotal: DecimalTexto;
  mensalidade: DecimalTexto | null;
  ativo: boolean;
  ordem: number;
  taxaNaoConfigurada: boolean;
}

export interface Calculo {
  receitaId: string;
  canal: Canal;
  rendimentoReal: DecimalTexto;
  custoIngredientes: DecimalTexto;
  custoDiretoTotal: DecimalTexto;
  custoDiretoUnitario: DecimalTexto;
  percentualDespesasFixas: DecimalTexto;
  percentualMargemAlvo: DecimalTexto;
  percentualTotal: DecimalTexto;
  precoSugerido: DecimalTexto;
  precoPraticado: DecimalTexto | null;
  lucroUnitario: DecimalTexto | null;
  percentualMargemReal: DecimalTexto | null;
  pontoEquilibrio: {
    unidadesPorMes: DecimalTexto;
    margemContribuicaoUnitaria: DecimalTexto;
  } | null;
  motivoSemEquilibrio: string | null;
}

export interface CanalRelatorio {
  canalId: string;
  nome: string;
  quantidadeReceitasComPreco: number;
  precoMedio: DecimalTexto | null;
  taxaNaoConfigurada: boolean;
  precosAbaixoDaMeta: number;
  percentualMargemMedia: DecimalTexto | null;
}

export interface Relatorio {
  percentualMargemAlvo: DecimalTexto;
  canais: CanalRelatorio[];
}

export interface ConfiguracaoCusto {
  despesasFixasMensais: DecimalTexto;
  faturamentoMensal: DecimalTexto;
  percentualImpostos: DecimalTexto;
  percentualMargemAlvo: DecimalTexto;
  percentualDespesasFixas: DecimalTexto;
}

export interface Estabelecimento {
  id: string;
  nome: string;
  slug: string;
  configuracao: ConfiguracaoCusto | null;
  canalPadraoId: string | null;
}
