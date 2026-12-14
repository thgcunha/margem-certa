import { Link } from 'react-router-dom';

export function Rodape({
  mostrarPrivacidade = true,
}: {
  mostrarPrivacidade?: boolean;
}) {
  return (
    <footer className="rodape">
      <p>© 2026 Thiago Gonçalves Cunha</p>
      {mostrarPrivacidade && <Link to="/privacidade">Aviso de Privacidade</Link>}
    </footer>
  );
}
