import base64
import hashlib
import math
import re
from collections import OrderedDict
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from threading import Lock
from time import monotonic
from typing import Annotated
from uuid import UUID

import bcrypt
import jwt
from fastapi import APIRouter, Depends, Request, Response, Security
from fastapi.security import HTTPBearer
from sqlalchemy import func, select, update

from precifica.api.http import Email, Entrada, ErroHTTP, Nome, Senha, SenhaNova
from precifica.db import Db
from precifica.models import Perfil, Usuario

router = APIRouter(tags=["Autenticação e usuários"])
ISSUER = "precifica-api"
AUDIENCE = "precifica-web"
DURACAO_TOKEN = 3600
bearer = HTTPBearer(auto_error=False)


class Login(Entrada):
    email: Email
    senha: Senha


class NovoUsuario(Entrada):
    nome: Nome
    email: Email
    senha: SenhaNova
    perfil: Perfil = Perfil.OPERADOR


class TrocaSenha(Entrada):
    senha_atual: Senha
    senha_nova: SenhaNova


class LimiteLogin:
    def __init__(self) -> None:
        self.janelas: OrderedDict[str, tuple[float, int]] = OrderedDict()
        self.lock = Lock()

    def registrar(self, ip: str) -> None:
        with self.lock:
            agora = monotonic()
            while self.janelas and next(iter(self.janelas.values()))[0] <= agora:
                self.janelas.popitem(last=False)
            limite, total = self.janelas.get(ip, (agora + 60, 0))
            if total >= 8:
                raise ErroHTTP(
                    429,
                    "ThrottlerException: Too Many Requests",
                    headers={"Retry-After": str(math.ceil(limite - agora))},
                )
            self.janelas[ip] = (limite, total + 1)


def limitar_login(request: Request) -> None:
    # O ASGI recebe o cliente já resolvido pelo Uvicorn e sua lista de proxies confiáveis.
    request.app.state.limite_login.registrar(request.client.host if request.client else "")


def gerar_hash(senha: str) -> str:
    return bcrypt.hashpw(senha.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode("ascii")


@lru_cache(maxsize=1)
def hash_para_conta_inexistente() -> str:
    return gerar_hash("conta fictícia para verificação de tempo")


def confere_senha(senha: str, senha_hash: str) -> bool:
    return bcrypt.checkpw(senha.encode("utf-8"), senha_hash.encode("ascii"))


def versao_da_sessao(senha_hash: str) -> str:
    resumo = hashlib.sha256(senha_hash.encode("ascii")).digest()
    return base64.urlsafe_b64encode(resumo).decode("ascii").rstrip("=")


def _segredo(request: Request) -> str:
    segredo = request.app.state.settings.jwt_secret
    if segredo is None:
        raise ErroHTTP(503, "Configure JWT_SECRET para usar a autenticação.")
    return segredo.get_secret_value()


def usuario_json(usuario: Usuario) -> dict[str, str | bool]:
    return {
        "id": str(usuario.id),
        "estabelecimentoId": str(usuario.estabelecimento_id),
        "nome": usuario.nome,
        "email": usuario.email,
        "perfil": usuario.perfil.value,
        "precisaTrocarSenha": usuario.precisa_trocar_senha,
    }


def usuario_identificado(
    request: Request, db: Db, _: Annotated[object, Security(bearer)]
) -> Usuario:
    autenticacao = re.fullmatch(r"Bearer ([^\s]+)", request.headers.get("authorization", ""), re.I)
    if not autenticacao:
        raise ErroHTTP(401, "Informe um token Bearer.")
    try:
        dados = jwt.decode(
            autenticacao[1],
            _segredo(request),
            algorithms=["HS256"],
            issuer=ISSUER,
            audience=AUDIENCE,
            options={"require": ["exp"]},
        )
    except jwt.InvalidTokenError as erro:
        raise ErroHTTP(401, "Token inválido ou expirado.") from erro
    try:
        usuario_id = UUID(dados.get("sub", ""))
    except (TypeError, ValueError, AttributeError) as erro:
        raise ErroHTTP(401, "Token inválido.") from erro
    usuario = db.get(Usuario, usuario_id)
    if usuario is None or versao_da_sessao(usuario.senha_hash) != dados.get("versao"):
        raise ErroHTTP(401, "Sessão inválida.")
    return usuario


UsuarioIdentificado = Annotated[Usuario, Depends(usuario_identificado)]


def sessao_regular(usuario: UsuarioIdentificado) -> Usuario:
    if usuario.precisa_trocar_senha:
        raise ErroHTTP(403, "Troque a senha provisória para continuar.", codigo="SenhaProvisoria")
    return usuario


Sessao = Annotated[Usuario, Depends(sessao_regular)]


def somente_admin(usuario: Sessao) -> Usuario:
    if usuario.perfil != Perfil.ADMIN:
        raise ErroHTTP(403, "Esta operação exige acesso de administrador.")
    return usuario


Admin = Annotated[Usuario, Depends(somente_admin)]


@router.post("/auth/login", dependencies=[Depends(limitar_login)])
def login(entrada: Login, request: Request, db: Db) -> dict[str, object]:
    segredo = _segredo(request)
    usuario = db.scalar(select(Usuario).where(Usuario.email == entrada.email))
    senha_hash = usuario.senha_hash if usuario else hash_para_conta_inexistente()
    if not confere_senha(entrada.senha, senha_hash) or usuario is None:
        raise ErroHTTP(401, "E-mail ou senha incorretos")
    agora = datetime.now(UTC)
    token = jwt.encode(
        {
            "sub": str(usuario.id),
            "versao": versao_da_sessao(senha_hash),
            "iss": ISSUER,
            "aud": AUDIENCE,
            "iat": agora,
            "exp": agora + timedelta(seconds=DURACAO_TOKEN),
        },
        segredo,
        algorithm="HS256",
    )
    corpo = usuario_json(usuario)
    db.execute(update(Usuario).where(Usuario.id == usuario.id).values(ultimo_acesso_em=func.now()))
    db.commit()
    return {
        "accessToken": token,
        "tokenType": "Bearer",
        "expiresIn": DURACAO_TOKEN,
        "usuario": corpo,
    }


@router.get("/usuarios/me")
def perfil(usuario: Sessao) -> dict[str, str | bool]:
    return usuario_json(usuario)


@router.get("/usuarios")
def listar_usuarios(usuario: Admin, db: Db) -> list[dict[str, str | bool]]:
    registros = db.scalars(
        select(Usuario)
        .where(Usuario.estabelecimento_id == usuario.estabelecimento_id)
        .order_by(Usuario.nome, Usuario.id)
    )
    return [usuario_json(registro) for registro in registros]


@router.post("/usuarios", status_code=201)
def criar_usuario(entrada: NovoUsuario, usuario: Admin, db: Db) -> dict[str, str | bool]:
    registro = Usuario(
        estabelecimento_id=usuario.estabelecimento_id,
        nome=entrada.nome,
        email=entrada.email,
        perfil=entrada.perfil,
        precisa_trocar_senha=True,
        senha_hash=gerar_hash(entrada.senha),
    )
    db.add(registro)
    db.flush()
    corpo = usuario_json(registro)
    db.commit()
    return corpo


@router.patch("/usuarios/me/senha", status_code=204)
def trocar_senha(entrada: TrocaSenha, usuario: UsuarioIdentificado, db: Db) -> Response:
    senha_hash = usuario.senha_hash
    if not confere_senha(entrada.senha_atual, senha_hash):
        raise ErroHTTP(401, "Senha atual inválida.")
    if entrada.senha_atual == entrada.senha_nova:
        raise ErroHTTP(409, "Escolha uma senha diferente da atual.")
    # A condição protege duas trocas simultâneas com a mesma senha antiga.
    alterado = db.scalar(
        update(Usuario)
        .where(Usuario.id == usuario.id, Usuario.senha_hash == senha_hash)
        .values(senha_hash=gerar_hash(entrada.senha_nova), precisa_trocar_senha=False)
        .returning(Usuario.id)
    )
    if alterado is None:
        raise ErroHTTP(409, "A senha foi alterada em outra sessão.")
    db.commit()
    return Response(status_code=204)
