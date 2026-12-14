class ErroDeDominio(ValueError):
    pass


class ValorInvalidoError(ErroDeDominio):
    pass


class PercentuaisInvalidosError(ErroDeDominio):
    pass


class UnidadeIncompativelError(ErroDeDominio):
    pass


class RendimentoInvalidoError(ErroDeDominio):
    pass


class MargemContribuicaoInvalidaError(ErroDeDominio):
    pass
