import { expect, test, type Page } from '@playwright/test';
import type { Canal, CanalRelatorio, Receita } from '../src/types';

const receitas = [
  { id: 'empada', nome: 'Empada de palmito' },
  { id: 'coxinha', nome: 'Coxinha de frango' },
  { id: 'quibe', nome: 'Quibe de carne' },
  { id: 'esfiha', nome: 'Esfiha de frango' },
] satisfies Pick<Receita, 'id' | 'nome'>[];

const balcao = { id: 'balcao', nome: 'Balcão', tipo: 'PRESENCIAL' } as Canal;
const ifood = { id: 'ifood', nome: 'iFood', tipo: 'MARKETPLACE' } as Canal;

async function abrirVisaoGeral(page: Page, margens: Record<string, string>) {
  const detalhes: string[] = [];
  const abaixo = Object.values(margens).filter((margem) => Number(margem) < 20);
  const canais: CanalRelatorio[] = [
    {
      canalId: balcao.id,
      nome: balcao.nome,
      quantidadeReceitasComPreco: 1,
      precoMedio: '6',
      taxaNaoConfigurada: false,
      precosAbaixoDaMeta: 0,
      percentualMargemMedia: '30',
    },
    {
      canalId: ifood.id,
      nome: ifood.nome,
      quantidadeReceitasComPreco: Object.keys(margens).length,
      precoMedio: '3.50',
      taxaNaoConfigurada: false,
      precosAbaixoDaMeta: abaixo.length,
      percentualMargemMedia: abaixo.length ? '13.62' : null,
    },
  ];

  await page.addInitScript(() => {
    sessionStorage.setItem(
      'precifica.sessao.v1',
      JSON.stringify({
        expiraEm: Date.now() + 3600000,
        dados: {
          accessToken: 'token-de-teste',
          expiresIn: 3600,
          usuario: {
            nome: 'Teste',
            perfil: 'OPERADOR',
            precisaTrocarSenha: false,
          },
        },
      }),
    );
  });
  await page.route('**/api/**', async (route) => {
    const caminho = new URL(route.request().url()).pathname;
    const calculo = caminho.match(
      /^\/api\/calculo\/receitas\/([^/]+)\/canais\/([^/]+)$/u,
    );
    if (calculo) {
      const [, receitaId = '', canalId] = calculo;
      detalhes.push(`${receitaId}/${canalId}`);
      await route.fulfill({
        json: {
          receitaId,
          canal: canalId === ifood.id ? ifood : balcao,
          rendimentoReal: '100',
          custoIngredientes: '151.52',
          custoDiretoTotal: '151.52',
          custoDiretoUnitario: '1.52',
          percentualDespesasFixas: '10',
          percentualMargemAlvo: '20',
          percentualTotal: '55',
          precoSugerido: '4.13',
          precoPraticado: margens[receitaId] === undefined ? null : '3.50',
          percentualMargemReal: margens[receitaId] ?? null,
          lucroUnitario: null,
          pontoEquilibrio: null,
          motivoSemEquilibrio: null,
        },
      });
      return;
    }
    switch (caminho) {
      case '/api/estabelecimentos/atual':
        await route.fulfill({
          json: { nome: 'Cozinha de teste', canalPadraoId: balcao.id },
        });
        break;
      case '/api/relatorios/precos-por-canal':
        await route.fulfill({ json: { percentualMargemAlvo: '20', canais } });
        break;
      case '/api/receitas':
        await route.fulfill({
          json: { itens: receitas, total: receitas.length },
        });
        break;
      case '/api/ingredientes':
        await route.fulfill({ json: { itens: [], total: 0 } });
        break;
      case '/api/canais':
        await route.fulfill({ json: [balcao, ifood] });
        break;
      default:
        await route.fulfill({ status: 404 });
    }
  });
  await page.goto('/');
  return {
    cartao: page.getByRole('region', { name: 'Atenção operacional' }),
    detalhes,
  };
}

test('mantém o estado verde quando os preços praticados atingem a meta', async ({
  page,
}) => {
  const { cartao, detalhes } = await abrirVisaoGeral(page, {});
  await expect(
    cartao.getByRole('heading', { name: 'Preços dentro da meta' }),
  ).toBeVisible();
  await expect(cartao.getByText('Menor margem média · Balcão')).toBeVisible();
  await expect(cartao.getByRole('alert')).toHaveCount(0);
  await expect(cartao.getByRole('link')).toHaveCount(0);
  expect(detalhes).toEqual([]);
});

test('anuncia um preço no singular e abre a receita e o canal do link', async ({
  page,
}) => {
  const { cartao } = await abrirVisaoGeral(page, { coxinha: '13.62' });
  await expect(cartao.getByRole('alert')).toHaveText('1 preço abaixo da meta');
  await expect(cartao.getByRole('listitem')).toHaveText(
    /Coxinha de frango · iFood — margem 13,62% \(meta 20%\)/u,
  );
  await expect(
    cartao.getByText('Preço sugerido: R$ 4,13 · você cobra: R$ 3,50'),
  ).toBeVisible();
  await expect(cartao.getByText('Menor margem média')).toHaveCount(0);
  await expect(
    cartao.getByRole('link', { name: 'Ver todos nos relatórios' }),
  ).toHaveCount(0);
  const corrigir = cartao.getByRole('link', { name: 'Corrigir preço' });
  await expect(corrigir).toHaveAttribute(
    'href',
    '/precificacao?receita=coxinha&canal=ifood',
  );
  await corrigir.press('Tab');
  await page.keyboard.press('Shift+Tab');
  await expect(corrigir).toBeFocused();
  await expect(corrigir).toHaveCSS('outline-color', 'rgb(180, 35, 24)');
  await expect(corrigir).toHaveCSS('outline-width', '2px');
  await corrigir.press('Enter');
  await expect(page).toHaveURL('/precificacao?receita=coxinha&canal=ifood');
  await expect(page.getByRole('combobox', { name: 'Receita' })).toHaveValue(
    'Coxinha de frango',
  );
  await expect(page.getByRole('button', { name: 'Canal de venda' })).toHaveText(
    'iFood',
  );
  await page.goto('/precificacao?receita=coxinha');
  await expect(page.getByRole('button', { name: 'Canal de venda' })).toHaveText(
    'Balcão',
  );
});

test('mostra os três piores, sinaliza prejuízo e mantém o cartão legível em 375 px', async ({
  page,
}) => {
  await page.emulateMedia({ reducedMotion: 'reduce' });
  const { cartao, detalhes } = await abrirVisaoGeral(page, {
    empada: '15',
    coxinha: '-2.50',
    quibe: '7',
    esfiha: '12',
  });
  await expect(cartao.getByRole('alert')).toHaveText('4 preços abaixo da meta');
  await expect(cartao.getByRole('alert')).toHaveCount(1);
  await expect(cartao.getByRole('listitem')).toHaveCount(3);
  const itens = cartao.getByRole('listitem');
  await expect(itens.nth(0)).toContainText('Coxinha de frango');
  await expect(itens.nth(0).getByText('Prejuízo')).toBeVisible();
  await expect(itens.nth(1)).toContainText('Quibe de carne');
  await expect(itens.nth(2)).toContainText('Esfiha de frango');
  expect(detalhes.sort()).toEqual(
    receitas.map(({ id }) => `${id}/ifood`).sort(),
  );

  const vermelho = 'rgb(180, 35, 24)';
  await expect(cartao).toHaveCSS('background-color', 'rgb(253, 240, 238)');
  await expect(cartao).toHaveCSS('border-left-width', '4px');
  await expect(cartao).toHaveCSS('border-left-color', vermelho);
  await expect(cartao.getByRole('alert')).toHaveCSS('color', vermelho);
  await expect(page.locator('.painel-rentabilidade .grafico-abaixo')).toHaveCSS(
    'background-color',
    vermelho,
  );
  await expect(
    page
      .locator('.metrica')
      .filter({ hasText: 'Abaixo da meta' })
      .locator('strong span'),
  ).toHaveCSS('color', vermelho);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(
    375,
  );
  const verTodos = cartao.getByRole('link', {
    name: 'Ver todos nos relatórios',
  });
  await expect(verTodos).toHaveAttribute('href', '/relatorios');
  await verTodos.click();
  await expect(page).toHaveURL('/relatorios');
});
