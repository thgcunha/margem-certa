const padraoDecimal = /^[0-9]+(?:\.[0-9]+)?$/u;

export function lerDecimal(valor: string, campo: string, casas = 6): string {
  const normalizado = valor.trim().replace(',', '.');
  if (!padraoDecimal.test(normalizado))
    throw new Error(`${campo}: informe um número válido.`);
  const [inteiro = '', frac = ''] = normalizado.split('.');
  if (frac.length > casas)
    throw new Error(`${campo}: use até ${casas} casas decimais.`);
  const semZeros = inteiro.replace(/^0+(?=[0-9])/u, '');
  return frac ? `${semZeros}.${frac}` : semZeros;
}

export function exigirPositivo(
  valor: string,
  campo: string,
  casas = 6,
): string {
  const resultado = lerDecimal(valor, campo, casas);
  if (!/[1-9]/u.test(resultado))
    throw new Error(`${campo}: informe um valor maior que zero.`);
  return resultado;
}

export function moeda(valor: string | null | undefined): string {
  if (valor == null) return '—';
  const [inteiro = '', fracao = ''] = valor.replace(/^-/, '').split('.');
  const parteFracionaria = fracao.padEnd(2, '0');
  const centavos =
    BigInt(inteiro + parteFracionaria.slice(0, 2)) +
    ((parteFracionaria[2] ?? '0') >= '5' ? 1n : 0n);
  const fixo = centavos.toString().padStart(3, '0');
  const sinal = valor.startsWith('-') && centavos > 0n ? '−' : '';
  return `${sinal}R$ ${fixo.slice(0, -2).replace(/\B(?=(\d{3})+(?!\d))/gu, '.')},${fixo.slice(-2)}`;
}

export function decimalVisivel(valor: string | null | undefined): string {
  return valor == null ? '—' : valor.replace('.', ',');
}

export function percentual(valor: string | null | undefined): string {
  return valor == null ? '—' : `${decimalVisivel(valor)}%`;
}
