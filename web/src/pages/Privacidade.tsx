import { Link } from 'react-router-dom';
import { Rodape } from '../components/Rodape';

export function PrivacidadePage() {
  return (
    <main className="privacidade">
      <Link to="/login">Voltar ao login</Link>
      <h1>Aviso de Privacidade</h1>
      <p>
        Este aviso explica como o Margem Certa usa os dados das pessoas que
        acessam a plataforma.
      </p>
      <section>
        <h2>Dados coletados</h2>
        <p>
          A conta contém nome, e-mail, perfil de acesso e vínculo com o
          estabelecimento. A data do último acesso compõe os indicadores do
          estabelecimento. A senha é armazenada em forma de hash. O navegador
          guarda os dados da sessão durante o acesso. O endereço IP é usado no
          controle de tentativas de login.
        </p>
      </section>
      <section>
        <h2>Para que usamos os dados</h2>
        <p>
          Usamos esses dados para identificar sua conta, manter a sessão,
          aplicar as permissões e proteger o acesso ao seu estabelecimento.
        </p>
      </section>
      <section>
        <h2>Contato</h2>
        <p>
          Para tirar dúvidas ou fazer solicitações sobre seus dados pessoais,
          fale com o administrador do seu estabelecimento pelo canal usado para
          receber seu acesso.
        </p>
      </section>
      <Rodape mostrarPrivacidade={false} />
    </main>
  );
}
