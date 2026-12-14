import { LoaderCircle } from 'lucide-react';
import {
  useEffect,
  useRef,
  useState,
  type FormEvent,
  type KeyboardEvent,
} from 'react';
import { Navigate } from 'react-router-dom';
import { LayoutAcesso } from '../components/LayoutAcesso';
import { Campo, CampoSenha, Erro, Sucesso } from '../components/ui';
import { useSessao } from '../hooks/sessao';
import { ErroApi } from '../lib/api';
import { avisoSenhaAlterada } from '../lib/feedback';

function mensagemLogin(erro: unknown) {
  if (erro instanceof ErroApi) {
    if (erro.status === 401) return 'E-mail ou senha incorretos';
    if (erro.status === 0)
      return 'Não foi possível conectar ao servidor. Confira a conexão e tente novamente.';
    if (erro.status === 400)
      return 'Confira o e-mail e a senha e tente novamente.';
    if (erro.status === 429)
      return 'Muitas tentativas seguidas. Aguarde um minuto para tentar novamente.';
  }
  return 'Não foi possível entrar na sua conta neste momento. Tente novamente.';
}

export function LoginPage() {
  const { sessao, entrar } = useSessao();
  const [senhaAlterada] = useState(
    () => sessionStorage.getItem(avisoSenhaAlterada) === '1',
  );
  const [email, setEmail] = useState('');
  const [senha, setSenha] = useState('');
  const [ocupado, setOcupado] = useState(false);
  const [servidorLento, setServidorLento] = useState(false);
  const [capsLock, setCapsLock] = useState(false);
  const [erro, setErro] = useState<{
    mensagem: string;
    credenciais: boolean;
  }>();
  const emAndamento = useRef(false);

  useEffect(() => {
    if (senhaAlterada) sessionStorage.removeItem(avisoSenhaAlterada);
  }, [senhaAlterada]);

  useEffect(() => {
    if (!ocupado) return;
    const timer = window.setTimeout(() => setServidorLento(true), 5000);
    return () => window.clearTimeout(timer);
  }, [ocupado]);

  if (sessao)
    return (
      <Navigate
        to={sessao.usuario.precisaTrocarSenha ? '/trocar-senha' : '/'}
        replace
      />
    );

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (emAndamento.current) return;
    emAndamento.current = true;
    setErro(undefined);
    setOcupado(true);
    try {
      await entrar(email.trim(), senha);
    } catch (causa) {
      setErro({
        mensagem: mensagemLogin(causa),
        credenciais: causa instanceof ErroApi && causa.status === 401,
      });
    } finally {
      emAndamento.current = false;
      setServidorLento(false);
      setOcupado(false);
    }
  }

  function verificarCapsLock(e: KeyboardEvent<HTMLInputElement>) {
    setCapsLock(e.getModifierState('CapsLock'));
  }

  const invalidos = erro?.credenciais;
  const descricaoSenha = [invalidos && 'erro-login', capsLock && 'login-caps']
    .filter(Boolean)
    .join(' ');

  return (
    <LayoutAcesso
      titulo="Entre na sua conta"
      descricao="Descubra quanto você realmente lucra em cada produto."
    >
      {senhaAlterada && (
        <Sucesso mensagem="Senha atualizada. Entre com a nova senha." />
      )}
      <form className="pilha" onSubmit={(e) => void submit(e)}>
        <Campo titulo="E-mail">
          <input
            type="email"
            autoComplete="email"
            autoFocus
            required
            maxLength={254}
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="voce@exemplo.com"
            aria-invalid={invalidos || undefined}
            aria-describedby={invalidos ? 'erro-login' : undefined}
          />
        </Campo>
        <div className="pilha-compacta">
          <CampoSenha
            titulo="Senha"
            autoComplete="current-password"
            required
            maxLength={72}
            value={senha}
            onChange={(e) => setSenha(e.target.value)}
            placeholder="Digite sua senha"
            aria-invalid={invalidos || undefined}
            aria-describedby={descricaoSenha || undefined}
            onKeyDown={verificarCapsLock}
            onKeyUp={verificarCapsLock}
            onBlur={() => setCapsLock(false)}
          />
          {capsLock && (
            <p id="login-caps" className="login-caps" role="status">
              Caps Lock ligado.
            </p>
          )}
        </div>
        <Erro id="erro-login" mensagem={erro?.mensagem} />
        <button type="submit" className="botao" disabled={ocupado}>
          {ocupado && (
            <LoaderCircle
              className="login-spinner"
              size={18}
              aria-hidden="true"
            />
          )}
          {ocupado ? 'Entrando...' : 'Entrar'}
        </button>
        {servidorLento && (
          <p role="status" className="login-espera">
            O servidor está iniciando, aguarde um instante.
          </p>
        )}
      </form>
      <div className="login-ajuda">
        <p>
          Esqueceu a senha? Fale com o administrador do seu estabelecimento.
        </p>
      </div>
    </LayoutAcesso>
  );
}
