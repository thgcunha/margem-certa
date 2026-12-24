import {
  Boxes,
  Calculator,
  ChartNoAxesCombined,
  ChefHat,
  ChevronRight,
  LayoutDashboard,
  LogOut,
  Menu,
  PanelLeftClose,
  PanelLeftOpen,
  Settings,
  Store,
} from 'lucide-react';
import { useState } from 'react';
import { Link, NavLink, Outlet, useLocation } from 'react-router-dom';
import { useConsulta } from '../hooks/useConsulta';
import { useSessao } from '../hooks/sessao';
import type { Estabelecimento } from '../types';
import { Janela, Marca } from './ui';
import { Rodape } from './Rodape';

const links = [
  { to: '/', nome: 'Visão geral', Icone: LayoutDashboard },
  { to: '/ingredientes', nome: 'Ingredientes', Icone: Boxes },
  { to: '/receitas', nome: 'Receitas', Icone: ChefHat },
  { to: '/precificacao', nome: 'Precificação', Icone: Calculator },
  { to: '/relatorios', nome: 'Relatórios', Icone: ChartNoAxesCombined },
  { to: '/configuracoes', nome: 'Configurações', Icone: Settings },
];

function Navegacao({ fechar }: { fechar?(): void }) {
  return (
    <nav className="navegacao" aria-label="Menu principal">
      {links.map(({ to, nome, Icone }) => (
        <NavLink
          key={to}
          to={to}
          end={to === '/'}
          title={nome}
          onClick={fechar}
        >
          <Icone size={19} aria-hidden="true" />
          <span>{nome}</span>
        </NavLink>
      ))}
    </nav>
  );
}

export type ContextoGestao = ReturnType<typeof useConsulta<Estabelecimento>>;

export function Layout() {
  const { sessao, sair } = useSessao();
  const [menu, setMenu] = useState(false);
  const [compacta, setCompacta] = useState(false);
  const local = useLocation();
  const estabelecimento = useConsulta<Estabelecimento>(
    '/estabelecimentos/atual',
  );

  if (!sessao) return null;
  const iniciais = sessao.usuario.nome
    .trim()
    .split(/\s+/u)
    .slice(0, 2)
    .map((nome) => nome.charAt(0))
    .join('')
    .toUpperCase();
  const pagina = links.find(({ to }) => to === local.pathname)?.nome;

  return (
    <div className={`app ${compacta ? 'app-compacta' : ''}`}>
      <a className="pular" href="#conteudo">
        Ir para o conteúdo
      </a>
      <aside className="sidebar" aria-label="Navegação do Margem Certa">
        <Link to="/" className="link-marca">
          <Marca />
        </Link>
        <Navegacao />
      </aside>
      <div className="app-corpo">
        <header className="topo">
          <div className="topo-negocio">
            <button
              className="botao-icone menu-controle"
              type="button"
              aria-haspopup="dialog"
              aria-expanded={menu}
              onClick={() => setMenu(true)}
              aria-label="Abrir menu"
              title="Abrir menu"
            >
              <Menu size={21} aria-hidden="true" />
            </button>
            <button
              className="botao-icone menu-compacto"
              type="button"
              aria-expanded={!compacta}
              onClick={() => setCompacta((estado) => !estado)}
              aria-label={
                compacta ? 'Expandir navegação' : 'Recolher navegação'
              }
              title={compacta ? 'Expandir navegação' : 'Recolher navegação'}
            >
              {compacta ? (
                <PanelLeftOpen size={18} aria-hidden="true" />
              ) : (
                <PanelLeftClose size={18} aria-hidden="true" />
              )}
            </button>
            <div className="topo-contexto">
              <Store size={16} aria-hidden="true" />
              <span className="topo-estabelecimento">
                {estabelecimento.dados?.nome ?? 'Área de gestão'}
              </span>
              {pagina && (
                <>
                  <ChevronRight
                    size={14}
                    className="topo-separador"
                    aria-hidden="true"
                  />
                  <span className="topo-pagina">{pagina}</span>
                </>
              )}
            </div>
          </div>
          <div className="perfil">
            <span className="avatar" aria-hidden="true">
              {iniciais}
            </span>
            <div className="perfil-texto">
              <strong>{sessao.usuario.nome}</strong>
              <small>
                {sessao.usuario.perfil === 'ADMIN'
                  ? 'Administrador'
                  : 'Operador'}
              </small>
            </div>
            <button
              className="botao-icone"
              aria-label="Sair"
              title="Sair"
              type="button"
              onClick={sair}
            >
              <LogOut size={18} aria-hidden="true" />
            </button>
          </div>
        </header>
        <main id="conteudo" tabIndex={-1} className="conteudo">
          <Outlet context={estabelecimento} />
        </main>
        <Rodape />
      </div>
      {menu && (
        <Janela
          titulo="Menu principal"
          variante="drawer"
          fechar={() => setMenu(false)}
        >
          <Navegacao fechar={() => setMenu(false)} />
        </Janela>
      )}
    </div>
  );
}
