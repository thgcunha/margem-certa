import { Portal } from '@headlessui/react';
import {
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  CircleAlert,
  Eye,
  EyeOff,
  Inbox,
  Search,
  CookingPot,
  X,
} from 'lucide-react';
import {
  cloneElement,
  useId,
  useLayoutEffect,
  useRef,
  useState,
  type ComponentPropsWithoutRef,
  type ReactElement,
  type ReactNode,
} from 'react';

export function Marca() {
  return (
    <div className="marca">
      <span className="marca-icone" aria-hidden="true">
        <CookingPot size={20} />
      </span>
      <span>
        Margem Certa<span className="marca-ponto">.</span>
      </span>
    </div>
  );
}

export function Cabecalho({
  titulo,
  descricao,
  acao,
}: {
  titulo: string;
  descricao?: string;
  acao?: ReactNode;
}) {
  return (
    <header className="cabecalho-pagina">
      <div>
        <h1>{titulo}</h1>
        {descricao && <p>{descricao}</p>}
      </div>
      {acao && <div className="cabecalho-acoes">{acao}</div>}
    </header>
  );
}

export function CabecalhoSecao({
  titulo,
  descricao,
  acao,
}: {
  titulo: string;
  descricao?: string;
  acao?: ReactNode;
}) {
  return (
    <div className="cabecalho-secao">
      <div>
        <h2>{titulo}</h2>
        {descricao && <p>{descricao}</p>}
      </div>
      {acao}
    </div>
  );
}

export function Metrica({
  titulo,
  valor,
  icone,
  detalhe,
  destaque = false,
}: {
  titulo: string;
  valor: ReactNode;
  icone?: ReactNode;
  detalhe?: ReactNode;
  destaque?: boolean;
}) {
  return (
    <div className={`metrica ${destaque ? 'metrica-destaque' : ''}`}>
      <div className="metrica-topo">
        {icone && (
          <span className="metrica-icone" aria-hidden="true">
            {icone}
          </span>
        )}
        <span>{titulo}</span>
      </div>
      <strong>{valor}</strong>
      {detalhe && <div className="metrica-detalhe">{detalhe}</div>}
    </div>
  );
}

export function Erro({ mensagem, id }: { mensagem?: string; id?: string }) {
  return mensagem ? (
    <p className="mensagem-erro" role="alert" id={id}>
      <CircleAlert size={18} aria-hidden="true" />
      <span>{mensagem}</span>
    </p>
  ) : null;
}

export function Sucesso({ mensagem }: { mensagem: string }) {
  return (
    <p className="mensagem-ok" role="status">
      <CheckCircle2 size={17} aria-hidden="true" />
      {mensagem}
    </p>
  );
}

export function Estado({
  carregando,
  erro,
  tentar,
  vazio,
  acaoVazio,
  children,
}: {
  carregando: boolean;
  erro?: string;
  tentar(): void;
  vazio?: string;
  acaoVazio?: ReactNode;
  children?: ReactNode;
}) {
  if (carregando)
    return (
      <div className="estado estado-carregando" role="status">
        <span className="skeleton" aria-hidden="true" />
        <span>Carregando…</span>
      </div>
    );
  if (erro)
    return (
      <div className="estado">
        <Erro mensagem={erro} />
        <button type="button" className="botao botao-sec" onClick={tentar}>
          Tentar novamente
        </button>
      </div>
    );
  if (vazio)
    return (
      <div className="estado">
        <span className="estado-icone" aria-hidden="true">
          <Inbox size={21} />
        </span>
        <p>{vazio}</p>
        {acaoVazio}
      </div>
    );
  return children;
}

export function Busca({
  valor,
  onChange,
  label,
}: {
  valor: string;
  onChange(v: string): void;
  label: string;
}) {
  const ref = useRef<HTMLInputElement>(null);
  return (
    <div className="busca">
      <Search size={17} aria-hidden="true" />
      <input
        ref={ref}
        type="search"
        aria-label={label}
        placeholder={label}
        value={valor}
        maxLength={120}
        onChange={(e) => onChange(e.target.value)}
      />
      {valor && (
        <button
          className="botao-icone botao-limpar"
          type="button"
          aria-label="Limpar pesquisa"
          title="Limpar pesquisa"
          onClick={() => {
            onChange('');
            ref.current?.focus();
          }}
        >
          <X size={16} aria-hidden="true" />
        </button>
      )}
    </div>
  );
}

export function Tabela({
  titulo,
  children,
  lista = false,
}: {
  titulo: string;
  children: ReactNode;
  lista?: boolean;
}) {
  return (
    <div
      className="tabela-scroll"
      tabIndex={0}
      role="region"
      aria-label={titulo}
    >
      <table className={lista ? 'tabela-lista' : undefined} role="table">
        <caption className="so-leitor">{titulo}</caption>
        {children}
      </table>
    </div>
  );
}

export function Paginacao({
  pagina,
  total,
  tamanho,
  mudar,
}: {
  pagina: number;
  total: number;
  tamanho: number;
  mudar(pagina: number): void;
}) {
  const paginas = Math.max(1, Math.ceil(total / tamanho));
  return (
    <footer className="paginacao">
      {paginas > 1 && (
        <span>
          {(pagina - 1) * tamanho + 1}–{Math.min(pagina * tamanho, total)} de{' '}
          {total}
        </span>
      )}
      <div>
        <button
          type="button"
          className="botao-icone"
          aria-label="Página anterior"
          disabled={pagina <= 1}
          onClick={() => mudar(pagina - 1)}
        >
          <ArrowLeft size={16} aria-hidden="true" />
        </button>
        <span>
          Página {pagina} de {paginas}
        </span>
        <button
          type="button"
          className="botao-icone"
          aria-label="Próxima página"
          disabled={pagina >= paginas}
          onClick={() => mudar(pagina + 1)}
        >
          <ArrowRight size={16} aria-hidden="true" />
        </button>
      </div>
    </footer>
  );
}

export function Campo({
  titulo,
  children,
}: {
  titulo: string;
  children: ReactElement<{ id?: string }>;
}) {
  const id = useId();
  const campoId = children.props.id ?? id;
  return (
    <div className="campo">
      <label htmlFor={campoId}>{titulo}</label>
      {cloneElement(children, { id: campoId })}
    </div>
  );
}

type SenhaProps = Omit<ComponentPropsWithoutRef<'input'>, 'id' | 'type'> & {
  titulo: string;
};

export function CampoSenha({ titulo, ...entrada }: SenhaProps) {
  const id = useId();
  const [visivel, setVisivel] = useState(false);
  return (
    <div className="campo">
      <label htmlFor={id}>{titulo}</label>
      <div className="senha">
        <input {...entrada} id={id} type={visivel ? 'text' : 'password'} />
        <button
          type="button"
          className="botao-icone"
          aria-controls={id}
          aria-label={`${visivel ? 'Ocultar' : 'Mostrar'} ${titulo.toLocaleLowerCase('pt-BR')}`}
          onClick={() => setVisivel((estado) => !estado)}
        >
          {visivel ? (
            <EyeOff size={18} aria-hidden="true" />
          ) : (
            <Eye size={18} aria-hidden="true" />
          )}
        </button>
      </div>
    </div>
  );
}

export function Janela({
  titulo,
  fechar,
  children,
  variante,
}: {
  titulo: string;
  fechar(): void;
  children: ReactNode;
  variante?: 'larga' | 'drawer';
}) {
  const tituloId = useId();
  const ref = useRef<HTMLDialogElement>(null);
  useLayoutEffect(() => {
    const elemento = ref.current;
    const origem = document.activeElement;
    elemento?.showModal();
    return () => {
      elemento?.close();
      if (
        origem instanceof HTMLElement &&
        origem.isConnected &&
        document.activeElement === document.body
      )
        origem.focus();
    };
  }, []);
  return (
    <dialog
      ref={ref}
      className={`janela ${variante ? `janela-${variante}` : ''}`}
      aria-labelledby={tituloId}
      onCancel={(e) => {
        e.preventDefault();
        fechar();
      }}
    >
      <div className="janela-cabecalho">
        <h2 id={tituloId}>{titulo}</h2>
        <button
          className="botao-icone"
          type="button"
          aria-label="Fechar"
          title="Fechar"
          onClick={fechar}
        >
          <X size={19} aria-hidden="true" />
        </button>
      </div>
      <Portal.Group target={ref}>
        <div className="janela-corpo">{children}</div>
      </Portal.Group>
    </dialog>
  );
}
