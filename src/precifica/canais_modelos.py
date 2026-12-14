from dataclasses import dataclass

from precifica.models import TipoCanal


@dataclass(frozen=True)
class ModeloCanal:
    modelo: str
    nome: str
    tipo: TipoCanal = TipoCanal.PRESENCIAL
    taxa_pagamento: str | None = None
    taxa_entrega: str | None = None

    def para_http(self) -> dict[str, str]:
        dados = {"modelo": self.modelo, "nome": self.nome, "tipo": self.tipo.value}
        if self.taxa_pagamento is not None:
            dados["taxaPagamento"] = self.taxa_pagamento
        if self.taxa_entrega is not None:
            dados["taxaEntrega"] = self.taxa_entrega
        return dados


MODELOS = (
    ModeloCanal("BALCAO", "Balcão"),
    ModeloCanal("MAQUININHA", "Maquininha"),
    ModeloCanal("IFOOD", "iFood", TipoCanal.MARKETPLACE),
    ModeloCanal("WHATSAPP", "WhatsApp"),
    ModeloCanal("MAQUININHA_CREDITO", "Maquininha · Crédito"),
    ModeloCanal("MAQUININHA_DEBITO", "Maquininha · Débito"),
    ModeloCanal("INSTAGRAM", "Instagram / Direct"),
    ModeloCanal("TELEFONE", "Telefone"),
    ModeloCanal("ENCOMENDA", "Encomenda / Evento"),
    ModeloCanal("ATACADO", "Revenda / Atacado"),
    ModeloCanal("99FOOD", "99Food", TipoCanal.MARKETPLACE, "3.2", "4.5"),
    ModeloCanal("KEETA", "Keeta", TipoCanal.MARKETPLACE),
    ModeloCanal("RAPPI", "Rappi", TipoCanal.MARKETPLACE),
    ModeloCanal("AIQFOME", "Aiqfome", TipoCanal.MARKETPLACE),
    ModeloCanal("ANOTA_AI", "Anota AI", TipoCanal.CARDAPIO_DIGITAL),
    ModeloCanal("CARDAPIO_WEB", "Cardápio Web", TipoCanal.CARDAPIO_DIGITAL),
    ModeloCanal("SITE_PROPRIO", "Site próprio", TipoCanal.CARDAPIO_DIGITAL),
    ModeloCanal("DELIVERY_PROPRIO", "Delivery próprio", TipoCanal.ENTREGA_PROPRIA),
    ModeloCanal("PERSONALIZADO", "Canal personalizado", TipoCanal.PERSONALIZADO),
)
