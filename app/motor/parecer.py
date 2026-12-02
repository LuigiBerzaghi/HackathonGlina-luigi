"""Parecer de compliance: APROVA, NEGA, PEDE_DOCUMENTOS ou PENDENTE — sempre com
o item da regra que justifica. Função PURA: recebe a regra combinada e os fatos,
devolve a decisão. Não toca no banco (fácil de testar e de explicar).
"""
from __future__ import annotations

from dataclasses import dataclass, field

from app.motor.regras import RegraQuinhao

NOMES_DOC = {
    "atestado_obito": "atestado de óbito",
    "certidao_registro_apostilada": "certidão de registro civil apostilada",
    "declaracao_testemunhas": "declaração de duas testemunhas",
    "identidade": "documento de identidade",
    "vinculo": "prova de vínculo com o titular",
    "residencia_fiscal": "comprovante de residência fiscal",
    "representante_legal": "documento do representante legal",
}

NOMES_SAIDA = {
    "portabilidade_propria": "portabilidade para a sua carteira",
    "portabilidade_custodiante": "portabilidade para um custodiante habilitado",
    "resgate": "resgate (com penalidade de saída antecipada)",
    "custodia_menor": "portabilidade para conta de custódia até a maioridade",
    "venda_secundario": "venda no mercado secundário (simulado, com deságio; ponte com o D-9)",
}


# Nomes curtos, para listas dentro de uma frase.
NOMES_SAIDA_CURTO = {
    "portabilidade_propria": "portabilidade para a sua carteira",
    "portabilidade_custodiante": "portabilidade para um custodiante habilitado",
    "resgate": "resgate",
    "custodia_menor": "conta de custódia até a maioridade",
    "venda_secundario": "venda no mercado secundário",
}


def _lista(itens: list[str]) -> str:
    """["a", "b", "c"] -> "a, b ou c"."""
    return itens[0] if len(itens) == 1 else ", ".join(itens[:-1]) + " ou " + itens[-1] if itens else "nenhuma"


@dataclass
class Fatos:
    identidade_verificada: bool
    docs_validos: set[str]
    docs_invalidos: set[str]
    representante_definido: bool
    revisao_status: str            # nao_exigida | pendente | concluida | dispensada
    confirmacoes: int
    confirmacoes_necessarias: int
    docs_evento_ok: bool
    recusas_guardioes: int = 0     # guardiões que discordaram do evento (tornam a revisão obrigatória)


@dataclass
class Item:
    codigo: str
    status: str                    # cumprido | faltando | bloqueio | aviso
    mensagem: str
    fontes: list[str] = field(default_factory=list)

    def como_dict(self) -> dict:
        return {"codigo": self.codigo, "status": self.status, "mensagem": self.mensagem, "fontes": self.fontes}


@dataclass
class Resultado:
    resultado: str                 # APROVA | NEGA | PEDE_DOCUMENTOS | PENDENTE
    itens: list[Item]
    saidas_permitidas: list[str]
    versoes: dict[str, str]
    explicacao: str

    @property
    def faltando(self) -> list[Item]:
        return [i for i in self.itens if i.status == "faltando"]


def nomes_jurisdicoes(fontes: list[str]) -> str:
    """["A", "B"] -> "Aurora e Bruma" (nomes fictícios, para frases; o código fica nas `fontes`)."""
    from app.dominio.rotulos import FONTES
    nomes = [FONTES.get(f, f) for f in fontes]
    return nomes[0] if len(nomes) == 1 else ", ".join(nomes[:-1]) + " e " + nomes[-1] if nomes else "—"


def _fonte(jurs: list[str], campo: str) -> str:
    return ", ".join(f"{j}·{campo}" for j in jurs)


def saidas_permitidas(regra: RegraQuinhao) -> list[str]:
    """Saídas que a regra permite. A venda no secundário é uma liquidação, como o resgate:
    vale onde o resgate vale (adulto; menor só se a regra dele permitir resgate)."""
    if regra.menor:
        saidas = ["custodia_menor"]
        if regra.menor_regra and regra.menor_regra.resgate == "permitido":
            saidas += ["resgate", "venda_secundario"]
        return saidas
    saidas = []
    if regra.recebimento_direto.valor == "permitido":
        saidas.append("portabilidade_propria")
    saidas += ["portabilidade_custodiante", "resgate", "venda_secundario"]
    return saidas


def avaliar(regra: RegraQuinhao, fatos: Fatos) -> Resultado:
    itens: list[Item] = []

    # 1. evento (já exigido no caso; aparece para o beneficiário entender)
    itens.append(Item(
        "evento_confirmado",
        "cumprido" if fatos.confirmacoes >= fatos.confirmacoes_necessarias and fatos.docs_evento_ok else "faltando",
        f"Evento confirmado por {fatos.confirmacoes} de {fatos.confirmacoes_necessarias} guardiões exigidos, "
        "com os documentos do evento aceitos.",
    ))

    # 2. identidade (facial simulado já conferido ao enviar)
    itens.append(Item(
        "identidade",
        "cumprido" if fatos.identidade_verificada else "faltando",
        f"Identidade conferida (reconhecimento facial simulado de pelo menos "
        f"{regra.facial_minimo.valor:.2f}".replace(".", ",") + ").",
        regra.facial_minimo.fontes,
    ))

    # 3. documentos exigidos (união das jurisdições envolvidas)
    for doc, fontes in regra.documentos.items():
        nome = NOMES_DOC.get(doc, doc)
        if doc in fatos.docs_invalidos and doc not in fatos.docs_validos:
            itens.append(Item(f"doc:{doc}", "bloqueio",
                              f"O documento enviado ({nome}) não tem assinatura válida do emissor. "
                              "Indício de fraude.",
                              [_fonte(fontes, "documentos")]))
        elif doc in fatos.docs_validos:
            itens.append(Item(f"doc:{doc}", "cumprido", f"Recebido, com assinatura válida: {nome}.",
                              [_fonte(fontes, "documentos")]))
        else:
            itens.append(Item(f"doc:{doc}", "faltando", f"Falta: {nome}.", [_fonte(fontes, "documentos")]))

    # 4. menor de idade
    if regra.menor:
        itens.append(Item("menor", "aviso",
                          "Beneficiário menor de idade: recebe por conta de custódia até a maioridade; "
                          "quem age é o representante legal.", [_fonte([regra.residencia], "menor")]))
        if not fatos.representante_definido:
            itens.append(Item("representante", "faltando",
                              "Falta um representante legal indicado e validado.",
                              [_fonte([regra.residencia], "menor.exige")]))

    # 5. recebimento direto
    if regra.recebimento_direto.valor == "vedado":
        opcoes = [NOMES_SAIDA_CURTO.get(x, x) for x in saidas_permitidas(regra)]
        itens.append(Item("recebimento_direto", "aviso",
                          "Pela regra da sua residência, você não pode receber as cotas na carteira pessoal. "
                          f"Opções: {_lista(opcoes)}.",
                          [_fonte(regra.recebimento_direto.fontes, "recebimento_direto")]))

    # 6. revisão humana (obrigatória pela regra OU porque um guardião discordou do evento)
    obrigatoria = regra.revisao.valor == "obrigatoria" or fatos.recusas_guardioes > 0
    revisao_ok = fatos.revisao_status == "concluida" or (
        fatos.revisao_status == "dispensada" and not obrigatoria
    )
    if fatos.recusas_guardioes > 0:
        itens.append(Item("revisao_humana", "cumprido" if revisao_ok else "faltando",
                          f"{fatos.recusas_guardioes} guardião(ões) discordou(aram) do evento: a revisão de um "
                          "analista passa a ser obrigatória e não pode ser dispensada.",
                          ["recusa_guardiao"] + [_fonte(regra.revisao.fontes, "revisao_humana")]))
    elif regra.revisao.valor == "obrigatoria":
        itens.append(Item("revisao_humana", "cumprido" if revisao_ok else "faltando",
                          "Revisão de um analista é obrigatória e não pode ser dispensada.",
                          [_fonte(regra.revisao.fontes, "revisao_humana")]))
    else:
        itens.append(Item("revisao_humana", "cumprido" if revisao_ok else "faltando",
                          "Revisão de um analista recomendada; pode ser dispensada com justificativa.",
                          [_fonte(regra.revisao.fontes, "revisao_humana")]))

    saidas = saidas_permitidas(regra)

    # decisão: NEGA > PEDE_DOCUMENTOS > PENDENTE > APROVA
    bloqueios = [i for i in itens if i.status == "bloqueio"]
    faltando_docs = [i for i in itens if i.status == "faltando" and i.codigo != "revisao_humana"]
    if bloqueios or not saidas:
        resultado = "NEGA"
    elif faltando_docs:
        resultado = "PEDE_DOCUMENTOS"
    elif not revisao_ok:
        resultado = "PENDENTE"
    else:
        resultado = "APROVA"

    return Resultado(resultado, itens, saidas, regra.versoes,
                     explicar(resultado, itens, regra, saidas, fatos.recusas_guardioes))


def explicar(resultado: str, itens: list[Item], regra: RegraQuinhao, saidas: list[str],
             recusas: int = 0) -> str:
    """A fala da Lina: o que falta, por qual regra, e o próximo passo."""
    falta = [i.mensagem for i in itens if i.status == "faltando" and i.codigo != "revisao_humana"]
    if resultado == "NEGA":
        motivo = next((i.mensagem for i in itens if i.status == "bloqueio"), "Nenhuma saída é permitida pelas regras.")
        return f"Não foi possível aprovar. {motivo} O caso segue para análise humana fora do sistema."
    if resultado == "PEDE_DOCUMENTOS":
        return "Quase lá. " + " ".join(falta) + " Envie e o parecer é refeito na hora."
    if resultado == "PENDENTE":
        if recusas:
            tipo = "obrigatória porque um guardião discordou do evento"
        elif regra.revisao.valor == "obrigatoria":
            tipo = "obrigatória pela regra de " + nomes_jurisdicoes(regra.revisao.fontes)
        else:
            tipo = "recomendada"
        return ("Seus documentos estão completos. Agora um analista precisa revisar o caso "
                f"(revisão {tipo}). Depois disso abre o prazo de contestação de {regra.prazo_dias.valor} dias.")
    opcoes = "; ".join(NOMES_SAIDA[s] for s in saidas)
    return (f"Aprovado. Começa o prazo de contestação de {regra.prazo_dias.valor} dias "
            f"(regra de {nomes_jurisdicoes(regra.prazo_dias.fontes)}). Enquanto isso, escolha: {opcoes}.")
