import { lazy, Suspense, useState } from 'react';
import {
  BrowserRouter,
  Link,
  Navigate,
  Outlet,
  Route,
  Routes,
  useOutletContext,
  useSearchParams,
} from 'react-router-dom';
import { Layout, type ContextoGestao } from './components/Layout';
import { SessaoProvider } from './hooks/SessaoProvider';
import { useSessao } from './hooks/sessao';
import { IngredientesPage } from './pages/Ingredientes';
import { LoginPage } from './pages/Login';
import { PrecificacaoPage } from './pages/Precificacao';
import { PrivacidadePage } from './pages/Privacidade';
import { ReceitasPage } from './pages/Receitas';
import { TrocaSenhaPage } from './pages/TrocaSenha';
import { VisaoGeralPage } from './pages/VisaoGeral';

const ConfiguracoesPage = lazy(async () => {
  const pagina = await import('./pages/Configuracoes');
  return { default: pagina.ConfiguracoesPage };
});
const RelatoriosPage = lazy(async () => {
  const pagina = await import('./pages/Relatorios');
  return { default: pagina.RelatoriosPage };
});

function Protegida() {
  const { sessao } = useSessao();
  if (!sessao) return <Navigate to="/login" replace />;
  if (sessao.usuario.precisaTrocarSenha)
    return <Navigate to="/trocar-senha" replace />;
  return <Layout />;
}

function EntradaPrecificacao() {
  const estabelecimento = useOutletContext<ContextoGestao>();
  const [params] = useSearchParams();
  // A seleção inicial do link vale nesta visita, sem alterar a preferência salva.
  const [canalInicial] = useState(() => params.get('canal'));
  const contexto =
    canalInicial && estabelecimento.dados
      ? {
          ...estabelecimento,
          dados: { ...estabelecimento.dados, canalPadraoId: canalInicial },
        }
      : estabelecimento;
  return <Outlet context={contexto} />;
}

export function App() {
  return (
    <BrowserRouter>
      <SessaoProvider>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/trocar-senha" element={<TrocaSenhaPage />} />
          <Route path="/privacidade" element={<PrivacidadePage />} />
          <Route element={<Protegida />}>
            <Route index element={<VisaoGeralPage />} />
            <Route path="/ingredientes" element={<IngredientesPage />} />
            <Route path="/receitas" element={<ReceitasPage />} />
            <Route path="/precificacao" element={<EntradaPrecificacao />}>
              <Route index element={<PrecificacaoPage />} />
            </Route>
            <Route
              path="/relatorios"
              element={
                <Suspense
                  fallback={
                    <p className="estado" role="status">
                      Carregando relatórios…
                    </p>
                  }
                >
                  <RelatoriosPage />
                </Suspense>
              }
            />
            <Route
              path="/configuracoes"
              element={
                <Suspense
                  fallback={
                    <p className="estado" role="status">
                      Carregando configurações…
                    </p>
                  }
                >
                  <ConfiguracoesPage />
                </Suspense>
              }
            />
          </Route>
          <Route
            path="*"
            element={
              <main className="estado">
                <h1>Página não encontrada</h1>
                <Link className="botao" to="/">
                  Ir para o início
                </Link>
              </main>
            }
          />
        </Routes>
      </SessaoProvider>
    </BrowserRouter>
  );
}
