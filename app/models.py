"""Tabelas. Todo dado é FICTÍCIO e pertence a um sandbox (uma cópia por visitante)."""
from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


class Sandbox(Base):
    __tablename__ = "sandbox"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    deslocamento_segundos: Mapped[int] = mapped_column(Integer, default=0)
    # hash do IP de quem criou (com sal): serve só para limitar abuso, sem guardar o IP
    origem_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)


class Pessoa(Base):
    """Cliente (titular, beneficiário, guardião...) ou equipe da estrutura."""

    __tablename__ = "pessoa"
    __table_args__ = (UniqueConstraint("sandbox_id", "chave"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    sandbox_id: Mapped[str] = mapped_column(ForeignKey("sandbox.id"), index=True)
    chave: Mapped[str] = mapped_column(String(40))  # ex.: "sofia"
    nome: Mapped[str] = mapped_column(String(120))
    jurisdicao: Mapped[str] = mapped_column(String(8))  # residência
    data_nascimento: Mapped[date | None] = mapped_column(Date, nullable=True)
    email: Mapped[str | None] = mapped_column(String(120), nullable=True)
    telefone: Mapped[str | None] = mapped_column(String(40), nullable=True)
    # cliente | analista | executor | assessor | auditor
    tipo: Mapped[str] = mapped_column(String(20), default="cliente")


class DocumentoIndicado(Base):
    """Identificador normalizado para reconhecer a mesma pessoa dentro da cópia."""
    __tablename__ = "documento_indicado"
    __table_args__ = (UniqueConstraint("sandbox_id", "resumo"),)
    pessoa_id: Mapped[int] = mapped_column(ForeignKey("pessoa.id"), primary_key=True)
    sandbox_id: Mapped[str] = mapped_column(ForeignKey("sandbox.id"), index=True)
    resumo: Mapped[str] = mapped_column(String(64))


class CpfTitular(Base):
    """CPF fictício do titular: somente resumo, isolado por ambiente."""
    __tablename__ = "cpf_titular"
    __table_args__ = (UniqueConstraint("sandbox_id", "resumo"),)
    pessoa_id: Mapped[int] = mapped_column(ForeignKey("pessoa.id"), primary_key=True)
    sandbox_id: Mapped[str] = mapped_column(ForeignKey("sandbox.id"), index=True)
    resumo: Mapped[str] = mapped_column(String(64))


class ConvitePortal(Base):
    """Um convite fictício ativo por destinatário, somente o hash fica na base."""
    __tablename__ = "convite_portal"
    pessoa_id: Mapped[int] = mapped_column(ForeignKey("pessoa.id"), primary_key=True)
    sandbox_id: Mapped[str] = mapped_column(ForeignKey("sandbox.id"), index=True)
    resumo: Mapped[str] = mapped_column(String(64), unique=True)


class Posicao(Base):
    __tablename__ = "posicao"
    id: Mapped[int] = mapped_column(primary_key=True)
    sandbox_id: Mapped[str] = mapped_column(ForeignKey("sandbox.id"), index=True)
    titular_id: Mapped[int] = mapped_column(ForeignKey("pessoa.id"), unique=True)
    cotas: Mapped[int] = mapped_column(Integer)
    data_aplicacao: Mapped[date] = mapped_column(Date)
    ultimo_acesso: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Instrucao(Base):
    __tablename__ = "instrucao"
    __table_args__ = (UniqueConstraint("titular_id", "versao"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    sandbox_id: Mapped[str] = mapped_column(ForeignKey("sandbox.id"), index=True)
    titular_id: Mapped[int] = mapped_column(ForeignKey("pessoa.id"))
    versao: Mapped[int] = mapped_column(Integer)
    estado: Mapped[str] = mapped_column(String(20))
    observacao: Mapped[str | None] = mapped_column(Text, nullable=True)
    criada_em: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    publicada_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    lock_versao: Mapped[int] = mapped_column(Integer, default=1)
    __mapper_args__ = {"version_id_col": lock_versao}

    indicacoes: Mapped[list["Indicacao"]] = relationship(
        back_populates="instrucao", cascade="all, delete-orphan", order_by="Indicacao.id"
    )
    guardioes: Mapped[list["Guardiao"]] = relationship(
        back_populates="instrucao", cascade="all, delete-orphan", order_by="Guardiao.id"
    )


class Indicacao(Base):
    __tablename__ = "indicacao"
    id: Mapped[int] = mapped_column(primary_key=True)
    instrucao_id: Mapped[int] = mapped_column(ForeignKey("instrucao.id"), index=True)
    beneficiario_id: Mapped[int] = mapped_column(ForeignKey("pessoa.id"))
    # percentual em pontos-base: 6000 = 60,00 %
    percentual_pb: Mapped[int] = mapped_column(Integer)
    # para beneficiário menor: quem o titular indicou como representante
    representante_id: Mapped[int | None] = mapped_column(ForeignKey("pessoa.id"), nullable=True)
    observacao: Mapped[str | None] = mapped_column(Text, nullable=True)
    # canais que o titular cadastrou para avisar este beneficiário: email | sms | whatsapp
    canais: Mapped[list | None] = mapped_column(JSON, nullable=True)
    instrucao: Mapped[Instrucao] = relationship(back_populates="indicacoes")


class Guardiao(Base):
    __tablename__ = "guardiao"
    id: Mapped[int] = mapped_column(primary_key=True)
    instrucao_id: Mapped[int] = mapped_column(ForeignKey("instrucao.id"), index=True)
    pessoa_id: Mapped[int] = mapped_column(ForeignKey("pessoa.id"))
    instrucao: Mapped[Instrucao] = relationship(back_populates="guardioes")


class RegraJurisdicao(Base):
    """Uma versão das regras de uma jurisdição (o YAML inteiro, validado)."""

    __tablename__ = "regra_jurisdicao"
    __table_args__ = (UniqueConstraint("sandbox_id", "codigo", "versao"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    sandbox_id: Mapped[str] = mapped_column(ForeignKey("sandbox.id"), index=True)
    codigo: Mapped[str] = mapped_column(String(8))
    versao: Mapped[str] = mapped_column(String(40))
    vigente_desde: Mapped[date] = mapped_column(Date)
    vigente_ate: Mapped[date | None] = mapped_column(Date, nullable=True)
    conteudo: Mapped[dict] = mapped_column(JSON)


class Caso(Base):
    """O evento sucessório de um titular."""

    __tablename__ = "caso"
    id: Mapped[int] = mapped_column(primary_key=True)
    sandbox_id: Mapped[str] = mapped_column(ForeignKey("sandbox.id"), index=True)
    protocolo: Mapped[str] = mapped_column(String(20))
    titular_id: Mapped[int] = mapped_column(ForeignKey("pessoa.id"))
    instrucao_id: Mapped[int] = mapped_column(ForeignKey("instrucao.id"))  # congelada
    comunicante_id: Mapped[int] = mapped_column(ForeignKey("pessoa.id"))
    jurisdicao_obito: Mapped[str] = mapped_column(String(8))
    estado: Mapped[str] = mapped_column(String(30))
    comunicado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    confirmacoes_necessarias: Mapped[int] = mapped_column(Integer, default=2)
    lock_versao: Mapped[int] = mapped_column(Integer, default=1)
    __mapper_args__ = {"version_id_col": lock_versao}


class Confirmacao(Base):
    __tablename__ = "confirmacao"
    __table_args__ = (UniqueConstraint("caso_id", "guardiao_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    caso_id: Mapped[int] = mapped_column(ForeignKey("caso.id"), index=True)
    guardiao_id: Mapped[int] = mapped_column(ForeignKey("pessoa.id"))
    instante: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Recusa(Base):
    """Guardião que DISCORDA do evento. Cada guardião se manifesta uma vez: confirma OU recusa."""

    __tablename__ = "recusa"
    __table_args__ = (UniqueConstraint("caso_id", "guardiao_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    caso_id: Mapped[int] = mapped_column(ForeignKey("caso.id"), index=True)
    guardiao_id: Mapped[int] = mapped_column(ForeignKey("pessoa.id"))
    motivo: Mapped[str] = mapped_column(Text)  # fica só aqui (visto pelo analista), nunca na trilha
    instante: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Quinhao(Base):
    """A parte de um beneficiário dentro de um caso."""

    __tablename__ = "quinhao"
    __table_args__ = (UniqueConstraint("caso_id", "beneficiario_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    sandbox_id: Mapped[str] = mapped_column(ForeignKey("sandbox.id"), index=True)
    caso_id: Mapped[int] = mapped_column(ForeignKey("caso.id"), index=True)
    beneficiario_id: Mapped[int] = mapped_column(ForeignKey("pessoa.id"))
    representante_id: Mapped[int | None] = mapped_column(ForeignKey("pessoa.id"), nullable=True)
    percentual_pb: Mapped[int] = mapped_column(Integer)
    cotas: Mapped[int] = mapped_column(Integer)
    estado: Mapped[str] = mapped_column(String(30))
    codigo_acesso: Mapped[str] = mapped_column(String(20))
    identidade_verificada: Mapped[bool] = mapped_column(Boolean, default=False)
    # nao_exigida | pendente | concluida | dispensada
    revisao_status: Mapped[str] = mapped_column(String(20), default="nao_exigida")
    prazo_fim: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    saida_escolhida: Mapped[str | None] = mapped_column(String(40), nullable=True)
    notificado_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    codigo_usado_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    lock_versao: Mapped[int] = mapped_column(Integer, default=1)
    __mapper_args__ = {"version_id_col": lock_versao}


class BuscaAtiva(Base):
    """Beneficiário notificado que não usou o código no prazo: vai para a fila do assessor."""

    __tablename__ = "busca_ativa"
    id: Mapped[int] = mapped_column(primary_key=True)
    sandbox_id: Mapped[str] = mapped_column(ForeignKey("sandbox.id"), index=True)
    quinhao_id: Mapped[int] = mapped_column(ForeignKey("quinhao.id"), unique=True)
    estado: Mapped[str] = mapped_column(String(12), default="ABERTA")  # ABERTA | CONCLUIDA
    aberta_em: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    concluida_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    motivo_conclusao: Mapped[str | None] = mapped_column(String(30), nullable=True)


class ContatoAssessor(Base):
    """Tentativa de contato do assessor. A nota livre fica aqui; na trilha vão só canal e resultado."""

    __tablename__ = "contato_assessor"
    id: Mapped[int] = mapped_column(primary_key=True)
    sandbox_id: Mapped[str] = mapped_column(ForeignKey("sandbox.id"), index=True)
    busca_id: Mapped[int] = mapped_column(ForeignKey("busca_ativa.id"), index=True)
    assessor_id: Mapped[int] = mapped_column(ForeignKey("pessoa.id"))
    canal: Mapped[str] = mapped_column(String(20))
    resultado: Mapped[str] = mapped_column(String(30))
    nota: Mapped[str | None] = mapped_column(Text, nullable=True)
    instante: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Evidencia(Base):
    """Documento FICTÍCIO enviado. Guardamos hash e metadados, nunca o documento na trilha."""

    __tablename__ = "evidencia"
    id: Mapped[int] = mapped_column(primary_key=True)
    sandbox_id: Mapped[str] = mapped_column(ForeignKey("sandbox.id"), index=True)
    caso_id: Mapped[int] = mapped_column(ForeignKey("caso.id"), index=True)
    quinhao_id: Mapped[int | None] = mapped_column(ForeignKey("quinhao.id"), nullable=True)
    tipo: Mapped[str] = mapped_column(String(40))
    emissor: Mapped[str | None] = mapped_column(String(60), nullable=True)
    hash: Mapped[str] = mapped_column(String(64))
    assinatura_valida: Mapped[bool] = mapped_column(Boolean, default=False)
    placar_facial: Mapped[float | None] = mapped_column(Float, nullable=True)
    enviada_por_id: Mapped[int] = mapped_column(ForeignKey("pessoa.id"))
    instante: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Parecer(Base):
    __tablename__ = "parecer"
    id: Mapped[int] = mapped_column(primary_key=True)
    quinhao_id: Mapped[int] = mapped_column(ForeignKey("quinhao.id"), index=True)
    resultado: Mapped[str] = mapped_column(String(20))  # APROVA | NEGA | PEDE_DOCUMENTOS | PENDENTE
    itens: Mapped[list] = mapped_column(JSON)
    saidas_permitidas: Mapped[list] = mapped_column(JSON)
    versoes_regras: Mapped[dict] = mapped_column(JSON)
    explicacao: Mapped[str] = mapped_column(Text)
    instante: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Contestacao(Base):
    __tablename__ = "contestacao"
    id: Mapped[int] = mapped_column(primary_key=True)
    sandbox_id: Mapped[str] = mapped_column(ForeignKey("sandbox.id"), index=True)
    caso_id: Mapped[int] = mapped_column(ForeignKey("caso.id"), index=True)
    quinhao_id: Mapped[int | None] = mapped_column(ForeignKey("quinhao.id"), nullable=True)
    alcance: Mapped[str] = mapped_column(String(10))  # quinhao | caso
    autor_id: Mapped[int] = mapped_column(ForeignKey("pessoa.id"))
    motivo: Mapped[str] = mapped_column(Text)
    estado: Mapped[str] = mapped_column(String(12), default="ABERTA")  # ABERTA | DECIDIDA
    decisao: Mapped[str | None] = mapped_column(String(20), nullable=True)  # procedente | improcedente
    justificativa: Mapped[str | None] = mapped_column(Text, nullable=True)
    documento_externo: Mapped[str | None] = mapped_column(String(120), nullable=True)
    decidida_por_id: Mapped[int | None] = mapped_column(ForeignKey("pessoa.id"), nullable=True)
    aberta_em: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    decidida_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Execucao(Base):
    __tablename__ = "execucao"
    # a chave de idempotência vale por sandbox: dois visitantes podem usar a mesma (ex.: a do roteiro da demo)
    __table_args__ = (UniqueConstraint("sandbox_id", "chave_idempotencia"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    sandbox_id: Mapped[str] = mapped_column(ForeignKey("sandbox.id"), index=True)
    quinhao_id: Mapped[int] = mapped_column(ForeignKey("quinhao.id"), unique=True)  # no máximo 1
    chave_idempotencia: Mapped[str] = mapped_column(String(80))
    tipo: Mapped[str] = mapped_column(String(40))
    detalhes: Mapped[dict] = mapped_column(JSON)
    executor_id: Mapped[int] = mapped_column(ForeignKey("pessoa.id"))
    instante: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Carteira(Base):
    """Carteira no mercado secundário (espelho do que os contratos guardariam na rede de teste).

    O ÚNICO dado sobre a pessoa que iria para a rede é `aprovada` (sim/não) ligado a um endereço
    pseudônimo. O vínculo `pessoa_id` fica só aqui, no cadastro do cartório, fora da rede."""

    __tablename__ = "carteira"
    __table_args__ = (UniqueConstraint("sandbox_id", "endereco"), UniqueConstraint("sandbox_id", "rotulo"))
    id: Mapped[int] = mapped_column(primary_key=True)
    sandbox_id: Mapped[str] = mapped_column(ForeignKey("sandbox.id"), index=True)
    pessoa_id: Mapped[int | None] = mapped_column(ForeignKey("pessoa.id"), nullable=True, unique=True)
    rotulo: Mapped[str] = mapped_column(String(40))  # chave da persona, "tesouraria" ou "custodiante"
    endereco: Mapped[str] = mapped_column(String(42))
    aprovada: Mapped[bool] = mapped_column(Boolean, default=False)
    em_sucessao: Mapped[bool] = mapped_column(Boolean, default=False)
    isenta_concentracao: Mapped[bool] = mapped_column(Boolean, default=False)
    cotas: Mapped[int] = mapped_column(Integer, default=0)
    reservado: Mapped[int] = mapped_column(Integer, default=0)
    centavos: Mapped[int] = mapped_column(Integer, default=0)  # dólar de teste (tUSD)
    # a carência viaja com as cotas: guardamos o início mais recente (o que deixa mais meses faltando)
    carencia_inicio: Mapped[date | None] = mapped_column(Date, nullable=True)
    ultima_entrada: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class OfertaMercado(Base):
    """Oferta de venda. De sucessão: o cartório vende o quinhão e o dinheiro vai para o beneficiário."""

    __tablename__ = "oferta_mercado"
    id: Mapped[int] = mapped_column(primary_key=True)
    sandbox_id: Mapped[str] = mapped_column(ForeignKey("sandbox.id"), index=True)
    vendedor_id: Mapped[int] = mapped_column(ForeignKey("carteira.id"))
    recebedor_id: Mapped[int] = mapped_column(ForeignKey("carteira.id"))
    quantidade: Mapped[int] = mapped_column(Integer)
    estado: Mapped[str] = mapped_column(String(14), default="ABERTA")  # ABERTA|COMPROMETIDA|LIQUIDADA|CANCELADA
    sucessao: Mapped[bool] = mapped_column(Boolean, default=False)
    quinhao_id: Mapped[int | None] = mapped_column(ForeignKey("quinhao.id"), nullable=True, index=True)
    referencia: Mapped[str | None] = mapped_column(String(66), nullable=True)
    proposta_aceita_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    criada_em: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class PropostaMercado(Base):
    __tablename__ = "proposta_mercado"
    id: Mapped[int] = mapped_column(primary_key=True)
    sandbox_id: Mapped[str] = mapped_column(ForeignKey("sandbox.id"), index=True)
    oferta_id: Mapped[int] = mapped_column(ForeignKey("oferta_mercado.id"), index=True)
    comprador_id: Mapped[int] = mapped_column(ForeignKey("carteira.id"))
    preco_centavos: Mapped[int] = mapped_column(Integer)
    estado: Mapped[str] = mapped_column(String(12), default="PENDENTE")  # PENDENTE|ACEITA|LIQUIDADA|CANCELADA
    criada_em: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class MovimentoMercado(Base):
    """Livro de movimentos (o que a rede registraria). Só endereços (carteiras) e valores.

    `ref_sucessao` é única por sandbox: cada quinhão movimenta cotas UMA vez (como `referenciaUsada`
    no contrato). Fica preenchida só no movimento de cotas da execução de um quinhão."""

    __tablename__ = "movimento_mercado"
    __table_args__ = (UniqueConstraint("sandbox_id", "ref_sucessao"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    sandbox_id: Mapped[str] = mapped_column(ForeignKey("sandbox.id"), index=True)
    ativo: Mapped[str] = mapped_column(String(4))  # COTA | USD
    # emissao | transferencia | sucessao | resgate | liquidacao | pagamento | spread
    tipo: Mapped[str] = mapped_column(String(14))
    modo: Mapped[int] = mapped_column(Integer, default=0)
    de_id: Mapped[int | None] = mapped_column(ForeignKey("carteira.id"), nullable=True)
    para_id: Mapped[int | None] = mapped_column(ForeignKey("carteira.id"), nullable=True)
    quantidade: Mapped[int] = mapped_column(Integer)
    oferta_id: Mapped[int | None] = mapped_column(ForeignKey("oferta_mercado.id"), nullable=True)
    quinhao_id: Mapped[int | None] = mapped_column(ForeignKey("quinhao.id"), nullable=True)
    ref_sucessao: Mapped[str | None] = mapped_column(String(66), nullable=True)
    instante: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class AlertaProvaDeVida(Base):
    __tablename__ = "alerta_prova_de_vida"
    id: Mapped[int] = mapped_column(primary_key=True)
    sandbox_id: Mapped[str] = mapped_column(ForeignKey("sandbox.id"), index=True)
    titular_id: Mapped[int] = mapped_column(ForeignKey("pessoa.id"))
    estado: Mapped[str] = mapped_column(String(12), default="ABERTO")  # ABERTO | RESPONDIDO
    aberto_em: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    respondido_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Mensagem(Base):
    """Caixa de entrada simulada (e-mail, SMS, WhatsApp). Texto discreto, sem valores."""

    __tablename__ = "mensagem"
    id: Mapped[int] = mapped_column(primary_key=True)
    sandbox_id: Mapped[str] = mapped_column(ForeignKey("sandbox.id"), index=True)
    destinatario_id: Mapped[int] = mapped_column(ForeignKey("pessoa.id"), index=True)
    canal: Mapped[str] = mapped_column(String(12))
    assunto: Mapped[str] = mapped_column(String(160))
    corpo: Mapped[str] = mapped_column(Text)
    instante: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class TourProgresso(Base):
    """Onde o visitante está em cada jornada do tour guiado (POST /demo/roteiro/{jornada}/passos/{n}).

    `variaveis` guarda o que os passos anteriores produziram (id do caso, código da mensagem...), só deste
    sandbox. `em_execucao` impede que dois cliques executem o mesmo passo (ou o seguinte) ao mesmo tempo.
    """

    __tablename__ = "tour_progresso"
    __table_args__ = (UniqueConstraint("sandbox_id", "jornada"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    sandbox_id: Mapped[str] = mapped_column(ForeignKey("sandbox.id"), index=True)
    jornada: Mapped[str] = mapped_column(String(20))
    proximo: Mapped[int] = mapped_column(Integer, default=1)
    em_execucao: Mapped[int | None] = mapped_column(Integer, nullable=True)
    em_execucao_desde: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    variaveis: Mapped[dict] = mapped_column(JSON, default=dict)
    historico: Mapped[list] = mapped_column(JSON, default=list)
    atualizado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Auditoria(Base):
    """Trilha somente-inserção, encadeada por hash. Sem dados pessoais: só ids e códigos."""

    __tablename__ = "auditoria"
    seq: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    sandbox_id: Mapped[str] = mapped_column(String(36), index=True)
    caso_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    objeto: Mapped[str] = mapped_column(String(40))  # ex.: "quinhao:7"
    ator_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    papel: Mapped[str] = mapped_column(String(30))
    acao: Mapped[str] = mapped_column(String(40))
    estado_anterior: Mapped[str | None] = mapped_column(String(30), nullable=True)
    estado_novo: Mapped[str | None] = mapped_column(String(30), nullable=True)
    versoes_regras: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    detalhe: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    instante: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    hash_anterior: Mapped[str] = mapped_column(String(64))
    hash: Mapped[str] = mapped_column(String(64))


class TarefaAncora(Base):
    __tablename__ = "tarefa_ancora"
    sandbox_id: Mapped[str] = mapped_column(ForeignKey("sandbox.id", ondelete="CASCADE"), primary_key=True)
    execucao_id: Mapped[int] = mapped_column(primary_key=True)
    quinhao_id: Mapped[int | None]
    estado: Mapped[str] = mapped_column(default="fila")
    proxima: Mapped[float] = mapped_column(default=0, index=True)
    reserva: Mapped[float | None] = mapped_column(index=True)
    hash_trilha: Mapped[str | None]
    eventos: Mapped[int | None]
    bruto: Mapped[str | None]
    envio: Mapped[dict | None] = mapped_column(JSON)


class ReservaHoraAncora(Base):
    __tablename__ = "reserva_hora_ancora"
    id: Mapped[int] = mapped_column(primary_key=True)
    instante: Mapped[float] = mapped_column(index=True)


class NonceAncora(Base):
    __tablename__ = "nonce_ancora"
    carteira: Mapped[str] = mapped_column(primary_key=True)
    ultimo: Mapped[int]


class ReciboAncora(Base):
    __tablename__ = "recibo_ancora"
    evento_id: Mapped[int] = mapped_column(ForeignKey("auditoria.seq", ondelete="CASCADE"), primary_key=True)
    proxima: Mapped[float] = mapped_column(default=0, index=True)
    resultado: Mapped[dict | None] = mapped_column(JSON)
