import { expect, test, type Page } from '@playwright/test';

const email = 'teste@example.test';
const senha = 'Senha-Provisoria-123';
const novaSenha = 'Nova-Senha-456';

async function preencherLogin(page: Page, senhaInformada = senha) {
  await page.getByLabel('E-mail', { exact: true }).fill(email);
  await page.getByLabel('Senha', { exact: true }).fill(senhaInformada);
}

test('prioriza o formulário no celular e exibe o rodapé com privacidade', async ({
  page,
}) => {
  await page.goto('/login');
  await expect(
    page.getByRole('heading', { name: 'Entre na sua conta' }),
  ).toBeVisible();
  const campoEmail = page.getByLabel('E-mail', { exact: true });
  const campoSenha = page.getByLabel('Senha', { exact: true });
  await expect(campoEmail).toBeFocused();
  await expect(campoEmail).toHaveAttribute('type', 'email');
  await expect(campoEmail).toHaveAttribute('autocomplete', 'email');
  await expect(campoSenha).toHaveAttribute('autocomplete', 'current-password');
  await expect(page.locator('.login-foto')).toBeHidden();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(
    375,
  );

  await campoSenha.focus();
  await campoSenha.dispatchEvent('keydown', {
    key: 'A',
    modifierCapsLock: true,
  });
  await expect(page.getByRole('status')).toHaveText('Caps Lock ligado.');
  await page.getByRole('button', { name: 'Mostrar senha' }).click();
  await expect(campoSenha).toHaveAttribute('type', 'text');
  await page.getByRole('button', { name: 'Ocultar senha' }).click();
  await expect(campoSenha).toHaveAttribute('type', 'password');
  await expect(page.locator('footer')).toContainText(
    '© 2026 Thiago Gonçalves Cunha',
  );

  await page.getByRole('link', { name: 'Aviso de Privacidade' }).click();
  await expect(
    page.getByRole('heading', { name: 'Dados coletados' }),
  ).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Contato' })).toBeVisible();

  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/login');
  const foto = page.getByAltText(
    'Massas, ovos e balança em uma bancada de cozinha',
  );
  await expect(foto).toBeVisible();
  await expect(foto).toHaveAttribute('src', '/cozinha-login.webp');
});

test('a rota antiga de produtos abre a página não encontrada', async ({
  page,
}) => {
  await page.goto('/catalogo/salgados-demo');
  await expect(
    page.getByRole('heading', { name: 'Página não encontrada' }),
  ).toBeVisible();
});

test('exibe erros de credencial e de limite sem repetir a mensagem da API', async ({
  page,
}) => {
  let chamadas = 0;
  await page.route('**/auth/login', async (route) => {
    chamadas += 1;
    await route.fulfill({
      status: chamadas === 1 ? 401 : 429,
      json: { message: 'Mensagem de teste da API' },
    });
  });
  await page.goto('/login');
  await preencherLogin(page);
  await page.getByLabel('Senha', { exact: true }).press('Enter');
  const erro = page.getByRole('alert');
  await expect(erro).toHaveText('E-mail ou senha incorretos');
  await expect(page.getByLabel('Senha', { exact: true })).toHaveAttribute(
    'aria-describedby',
    'erro-login',
  );
  await page.getByRole('button', { name: 'Entrar', exact: true }).click();
  await expect(erro).toHaveText(
    'Muitas tentativas seguidas. Aguarde um minuto para tentar novamente.',
  );
});

test('desabilita o envio e informa a espera para um login demorado', async ({
  page,
}) => {
  await page.clock.install();
  let liberarResposta = () => {};
  const respostaPendente = new Promise<void>((resolve) => {
    liberarResposta = resolve;
  });
  await page.route('**/auth/login', async (route) => {
    await respostaPendente;
    await route.fulfill({ status: 401, json: {} });
  });
  try {
    await page.goto('/login');
    await preencherLogin(page);
    await page.getByRole('button', { name: 'Entrar', exact: true }).click();
    const botao = page.getByRole('button', { name: 'Entrando...' });
    await expect(botao).toBeDisabled();
    await expect(botao.locator('svg')).toBeVisible();
    const espera = page.getByText(
      'O servidor está iniciando, aguarde um instante.',
    );
    await page.clock.runFor(4000);
    await expect(espera).toBeHidden();
    await page.clock.runFor(1200);
    await expect(espera).toBeVisible();
    liberarResposta();
    await expect(page.getByRole('alert')).toHaveText(
      'E-mail ou senha incorretos',
    );
    await expect(espera).toBeHidden();
    await expect(
      page.getByRole('button', { name: 'Entrar', exact: true }),
    ).toBeEnabled();
  } finally {
    liberarResposta();
  }
});

test('exige troca no primeiro acesso e libera a área interna após novo login', async ({
  page,
}) => {
  let provisoria = true;
  let chamadasProtegidas = 0;
  await page.route('**/api/**', async (route) => {
    const request = route.request();
    const caminho = new URL(request.url()).pathname.replace('/api', '');
    if (caminho === '/auth/login') {
      const entrada = request.postDataJSON() as { senha?: string };
      expect(entrada.senha).toBe(provisoria ? senha : novaSenha);
      await route.fulfill({
        json: {
          accessToken: 'token-ficticio',
          expiresIn: 3600,
          usuario: {
            id: 'teste',
            estabelecimentoId: 'demo',
            email,
            nome: 'Teste',
            perfil: 'OPERADOR',
            precisaTrocarSenha: provisoria,
          },
        },
      });
      return;
    }
    if (caminho === '/usuarios/me/senha') {
      expect(request.postDataJSON()).toEqual({
        senhaAtual: senha,
        senhaNova: novaSenha,
      });
      provisoria = false;
      await route.fulfill({ status: 204 });
      return;
    }
    chamadasProtegidas += 1;
    expect(provisoria).toBe(false);
    const dados =
      caminho === '/estabelecimentos/atual'
        ? { nome: 'Cozinha Demo', slug: 'salgados-demo' }
        : caminho.startsWith('/relatorios')
          ? { percentualMargemAlvo: '20', canais: [] }
          : { itens: [], total: 0 };
    await route.fulfill({ json: dados });
  });

  await page.goto('/login');
  await preencherLogin(page);
  await page.getByRole('button', { name: 'Entrar', exact: true }).click();
  await expect(page).toHaveURL('/trocar-senha');
  await page.goto('/ingredientes');
  await expect(page).toHaveURL('/trocar-senha');
  await expect(
    page.getByRole('heading', { name: 'Crie sua nova senha' }),
  ).toBeVisible();
  expect(chamadasProtegidas).toBe(0);

  await page.getByLabel('Senha provisória', { exact: true }).fill(senha);
  await page.getByLabel('Nova senha', { exact: true }).fill(novaSenha);
  await page
    .getByLabel('Confirme a nova senha', { exact: true })
    .fill(novaSenha);
  await page.getByRole('button', { name: 'Trocar senha' }).click();
  await expect(page).toHaveURL('/login');
  await expect(
    page.getByText('Senha atualizada. Entre com a nova senha.'),
  ).toBeVisible();
  await preencherLogin(page, novaSenha);
  await page.getByRole('button', { name: 'Entrar', exact: true }).click();
  await expect(
    page.getByRole('heading', { name: 'Visão geral' }),
  ).toBeVisible();
  await expect.poll(() => chamadasProtegidas).toBeGreaterThan(0);
});
