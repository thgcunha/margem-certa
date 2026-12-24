import { Navigate } from 'react-router-dom';
import { FormularioTrocaSenha } from '../components/FormularioTrocaSenha';
import { LayoutAcesso } from '../components/LayoutAcesso';
import { useSessao } from '../hooks/sessao';

export function TrocaSenhaPage() {
  const { sessao, sair } = useSessao();
  if (!sessao) return <Navigate to="/login" replace />;
  if (!sessao.usuario.precisaTrocarSenha) return <Navigate to="/" replace />;

  return (
    <LayoutAcesso
      titulo="Crie sua nova senha"
      descricao="Troque a senha provisória para liberar o acesso ao Margem Certa. Depois, entre novamente com a nova senha."
    >
      <FormularioTrocaSenha provisoria />
      <button
        className="botao botao-fantasma login-sair"
        type="button"
        onClick={sair}
      >
        Voltar ao login
      </button>
    </LayoutAcesso>
  );
}
