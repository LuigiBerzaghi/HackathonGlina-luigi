/* Cartório Digital — front-end demonstrativo. Dados e jurisdições são fictícios. */
(() => {
  const $ = (selector, scope = document) => scope.querySelector(selector);
  const $$ = (selector, scope = document) => [...scope.querySelectorAll(selector)];
  const storage = window.sessionStorage;
  const state = {
    sandbox: storage.getItem('cd.sandbox') || '',
    persona: storage.getItem('cd.persona') || 'pedro',
    personas: [],
    mode: storage.getItem('cd.mode') === 'sandbox' ? 'sandbox' : 'portal',
    role: storage.getItem('cd.role') || '',
    loginRole: 'citizen',
    authView: 'login',
    accountEmail: storage.getItem('cd.accountEmail') || '',
    beneficiaryRowId: 0,
    page: storage.getItem('cd.page') || 'home',
    expiresAt: storage.getItem('cd.expiresAt') || '',
    auditCase: '',
    journeys: [],
    caseId: Number(storage.getItem('cd.caseId')) || null,
    quinhaoId: Number(storage.getItem('cd.quinhaoId')) || null,
    selectedQuinhao: null,
    docs: [],
    contraste: storage.getItem('cd.contraste') === 'true',
    font: Math.max(-2,Math.min(4,Number(storage.getItem('cd.font')) || 0)),
    menuOpen: false,
    reportDeathDraft: { titular: 'antonio', reporter: '' },
    // Tour executável ("modo apresentação"): jornada atual, último passo e o sandbox de cada jornada.
    tour: (()=>{try{return JSON.parse(storage.getItem('cd.tour')||'null');}catch{return null;}})(),
    tourSandboxes: (()=>{try{return JSON.parse(storage.getItem('cd.tourSandboxes')||'{}')||{};}catch{return {};}})(),
    tourBusy: false,
    refusal: null,
  };

  const pages = [
    { id: 'home', label: 'Início', icon: '⌂', group: 'Geral' },
    { id: 'services', label: 'Todos os serviços', icon: '▦', group: 'Geral' },
    { id: 'access', label: 'Acessar com código', icon: '⌑', group: 'Para o cidadão' },
    { id: 'inbox', label: 'Caixa de entrada', icon: '✉', group: 'Para o cidadão' },
    { id: 'myShares', label: 'Meus quinhões', icon: '◫', group: 'Para o cidadão' },
    { id: 'publicBeneficiary', label: 'Acho que sou beneficiário', icon: '○', group: 'Para o cidadão' },
    { id: 'reportDeath', label: 'Comunicar falecimento', icon: '＋', group: 'Para o cidadão' },
    { id: 'protocol', label: 'Acompanhar protocolo', icon: '▤', group: 'Para o cidadão' },
    { id: 'owner', label: 'Minha sucessão', icon: '⌂', group: 'Para o titular' },
    { id: 'guardian', label: 'Confirmar ou discordar', icon: '✓', group: 'Para o guardião' },
    { id: 'contest', label: 'Contestar um caso', icon: '⚑', group: 'Para o cidadão' },
    { id: 'assessor', label: 'Busca ativa', icon: '⌕', group: 'Equipe' },
    { id: 'analyst', label: 'Análise e parecer', icon: '▤', group: 'Equipe' },
    { id: 'executor', label: 'Execução', icon: '⇢', group: 'Equipe' },
    { id: 'market', label: 'Mercado secundário', icon: '◉', group: 'Para o cidadão' },
    { id: 'audit', label: 'Auditoria e integridade', icon: '⌘', group: 'Transparência' },
    { id: 'rules', label: 'Regras por jurisdição', icon: '§', group: 'Transparência' },
    { id: 'machines', label: 'Máquinas de estados', icon: '⇄', group: 'Transparência' },
    { id: 'cases', label: 'Lista de casos', icon: '▤', group: 'Equipe' },
    { id: 'demo', label: 'Demonstração guiada', icon: '◇', group: 'Demonstração' },
    { id: 'faq', label: 'Ajuda e FAQ', icon: '?', group: 'Geral' },
  ];

  const serviceGroups = [
    { title: 'Para o cidadão', items: [
      ['access', 'Acessar com código', 'Entre no seu caso e consulte mensagens recebidas.'],
      ['inbox', 'Caixa de entrada', 'Consulte suas comunicações.'],
      ['myShares', 'Meus quinhões', 'Acompanhe etapas, documentos e pareceres.'],
      ['reportDeath', 'Comunicar falecimento', 'Envie o comunicado e receba um protocolo.'],
      ['protocol', 'Acompanhar protocolo', 'Consulte o estado do comunicado e complete documentos pendentes.'],
      ['publicBeneficiary', 'Acho que sou beneficiário', 'Deixe um contato; por segurança, a resposta é sempre igual.'],
      ['contest', 'Contestar um caso', 'Registre uma contestação dentro do prazo, se você for parte interessada.'],
      ['market', 'Mercado secundário', 'Consulte sua carteira, propostas e ofertas.'],
    ]},
    { title: 'Para o titular', items: [
      ['owner', 'Minha sucessão', 'Consulte instruções, guardiões e histórico de versões.'],
    ]},
    { title: 'Para o guardião', items: [
      ['guardian', 'Confirmar ou discordar', 'Manifeste-se sobre um evento comunicado.'],
    ]},
    { title: 'Para a equipe', items: [
      ['assessor', 'Busca ativa', 'Acompanhe pessoas que ainda não utilizaram o código.'],
      ['analyst', 'Análise e parecer', 'Revise documentos, recusas e contestações.'],
      ['executor', 'Execução', 'Consulte quinhões e condições de execução.'],
      ['cases', 'Lista de casos', 'Consulte os protocolos da equipe.'],

    ]},
    { title: 'Transparência', items: [
      ['audit', 'Auditoria e integridade', 'Consulte a trilha de eventos e verifique sua integridade.'],
      ['rules', 'Regras por jurisdição', 'Veja os parâmetros fictícios aplicados pelo motor.'],
      ['machines', 'Máquinas de estados', 'Confira as transições previstas.'],
    ]},
    { title: 'Demonstração', items: [
      ['demo', 'Ambiente de demonstração', 'Comece aqui: as jornadas passo a passo, perfis e relógio.'],
    ]},
  ];

  const PUBLIC_PAGES = new Set(['home', 'services', 'faq', 'publicBeneficiary', 'login']);
  // Quem é quem na história (cópia local para a tela de login funcionar antes de existir uma sandbox).
  // A API manda o mesmo em /demo/personas (papel, familia e tela_inicial).
  const PERSONA_INFO = {
    antonio:{nome:'António Almeida',papel:'Titular da família Almeida (Aurora)',familia:'almeida'},
    marta:{nome:'Marta Almeida',papel:'Beneficiária só da versão 1 do António',familia:'almeida'},
    sofia:{nome:'Sofia Almeida',papel:'Beneficiária, filha do António (mora em Bruma)',familia:'almeida'},
    pedro:{nome:'Pedro Almeida',papel:'Beneficiário, filho do António; comunica o falecimento',familia:'almeida'},
    helena:{nome:'Helena Almeida',papel:'Guardiã do António',familia:'almeida'},
    rui:{nome:'Rui Costa',papel:'Guardião do António',familia:'almeida'},
    joana:{nome:'Joana Prates',papel:'Ex-guardiã do António (saiu na versão 3)',familia:'almeida'},
    beatriz:{nome:'Beatriz Lemos',papel:'Guardiã do António',familia:'almeida'},
    giulia:{nome:'Giulia Moretti',papel:'Titular da família Moretti (Bruma)',familia:'moretti'},
    luca:{nome:'Luca Moretti',papel:'Beneficiário menor de idade, filho da Giulia',familia:'moretti'},
    marco:{nome:'Marco Bellini',papel:'Representante legal do Luca',familia:'moretti'},
    chiara:{nome:'Chiara Moretti',papel:'Beneficiária da versão 1 da Giulia; pode contestar',familia:'moretti'},
    paolo:{nome:'Paolo Moretti',papel:'Guardião da Giulia',familia:'moretti'},
    elena:{nome:'Elena Ricci',papel:'Guardiã da Giulia',familia:'moretti'},
    bianchi:{nome:'Dr. Bianchi',papel:'Guardião da Giulia',familia:'moretti'},
    ines:{nome:'Inês Duarte',papel:'Investidora com carteira aprovada (compra no mercado)',familia:'mercado'},
    otto:{nome:'Otto Brandt',papel:'Investidor sem cadastro (carteira não aprovada)',familia:'mercado'},
    carlos:{nome:'Carlos Lima',papel:'Assessor da estrutura (busca ativa e documentos)',familia:'equipe'},
    ana:{nome:'Ana Souza',papel:'Analista (revisão, contestação e regras)',familia:'equipe'},
    bruno:{nome:'Bruno Reis',papel:'Analista',familia:'equipe'},
    eduardo:{nome:'Eduardo Nunes',papel:'Executor (execução dos quinhões)',familia:'equipe'},
    auditoria:{nome:'Auditoria interna',papel:'Auditoria interna (trilha e invariantes)',familia:'equipe'},
  };
  const FAMILY_ORDER = ['almeida','moretti','mercado','equipe'];
  const roleInfo = {
    citizen: { label: 'Cidadão / beneficiário', description: 'Consulte comunicações, acesse seu processo de sucessão ou informe um falecimento.', keys: ['sofia','pedro','chiara','marco','luca','marta','paolo','ines','otto'], testKeys: ['sofia','pedro','marta','chiara','marco','luca','ines','otto'], pages: ['access','inbox','myShares','quinhao','simulation','publicBeneficiary','reportDeath','protocol','contest','market'], home: 'services' },
    owner: { label: 'Titular', description: 'Organize suas instruções, beneficiários e pessoas de confiança.', keys: ['antonio','giulia'], testKeys: ['antonio','giulia'], pages: ['owner'], home: 'owner' },
    guardian: { label: 'Guardião', description: 'Acompanhe solicitações de confirmação e registre sua manifestação.', keys: ['helena','rui','joana','beatriz','paolo','elena','bianchi'], testKeys: ['helena','rui','beatriz','joana','paolo','elena','bianchi'], pages: ['guardian','protocol'], home: 'guardian' }
  };
  const activeRole = () => roleInfo[state.role] && state.sandbox ? roleInfo[state.role] : null;
  const allowedPage = page => page === 'demo' || (state.mode === 'sandbox' && state.sandbox) ||
    PUBLIC_PAGES.has(page) && (page !== 'publicBeneficiary' || !activeRole() || state.role === 'citizen') ||
    Boolean(activeRole()?.pages.includes(page));
  const visibleService = id => id !== 'demo' && allowedPage(id) && (state.mode === 'sandbox' || Boolean(activeRole()) || id === 'publicBeneficiary');
  const profileHome = () => activeRole()?.home || 'home';
  const SANDBOX_BOOTSTRAP_PAGES = new Set(['access', 'reportDeath']);
  const REPORT_DEATH_SOURCES = {
    antonio: ['pedro', 'carlos'],
    giulia: ['paolo', 'carlos'],
  };
  const OWNERS = ['antonio','giulia'];

  // Ícones vetoriais originais, sem dependência de fontes ou CDN.
  const shapes = {
    user: '<circle cx="12" cy="7" r="3"/><path d="M5 21v-3a7 7 0 0 1 14 0v3"/>',
    owner: '<rect x="3" y="7" width="18" height="14" rx="2"/><path d="M8 7V5a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2M3 13h18M10 13v2h4v-2"/>',
    shield: '<path d="M12 2 3 6v6c0 5 4 8 9 10 5-2 9-5 9-10V6z"/><path d="m8 12 3 3 5-6"/>',
    file: '<path d="M6 3h8l4 4v14H6zM14 3v5h4M9 12h6M9 16h6"/>',
    mail: '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="m3 7 9 6 9-6"/>',
    clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l4 2"/>',
    key: '<circle cx="8" cy="8" r="5"/><path d="m12 12 8 8m-4-4 3-3m-1 5 3-3"/>',
    home: '<path d="m3 10 9-7 9 7M5 9v12h14V9M10 21v-7h4v7"/>',
    grid: '<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>',
    flag: '<path d="M5 22V3m0 1c5-4 9 4 15 0v11c-6 4-10-4-15 0"/>',
    search: '<circle cx="10" cy="10" r="6"/><path d="m15 15 6 6"/>',
    arrow: '<path d="M4 12h16m-7-7 7 7-7 7"/>',
    help: '<circle cx="12" cy="12" r="9"/><path d="M9 9a3 3 0 1 1 4 3c-1 1-1 2-1 3m0 3h.01"/>',
    flow: '<rect x="2" y="4" width="7" height="6" rx="1.5"/><rect x="15" y="4" width="7" height="6" rx="1.5"/><rect x="8.5" y="15" width="7" height="6" rx="1.5"/><path d="M9 7h6M5.5 10v2.5h6.5V15M18.5 10v2.5H12"/>',
    list: '<path d="M9 6h12M9 12h12M9 18h12M4 6h.01M4 12h.01M4 18h.01"/>',
    market: '<path d="M3 17l5-5 4 4 8-8M14 8h6v6"/>',
    play: '<circle cx="12" cy="12" r="9"/><path d="m10 8 6 4-6 4z"/>',
    inbox: '<path d="M3 13h5l1 3h6l1-3h5M5 5h14l2 8v6H3v-6z"/>',
    copy: '<rect x="8" y="8" width="13" height="13" rx="2"/><path d="M16 8V5a2 2 0 0 0-2-2H5a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h3"/>',
  };
  const glyph = name => '<svg class="portal-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + (shapes[name] || shapes.file) + '</svg>';
  const iconFor = page => glyph(({home:'home', services:'grid', access:'key', inbox:'inbox', myShares:'owner', quinhao:'owner', simulation:'owner', publicBeneficiary:'user', reportDeath:'file', owner:'owner', guardian:'shield', contest:'flag', assessor:'search', analyst:'file', executor:'arrow', market:'market', audit:'shield', rules:'file', machines:'flow', cases:'list', demo:'play', faq:'help', protocol:'clock'})[page]);
  const personaInfo = key => { const p = state.personas.find(x => x.chave === key); const base = PERSONA_INFO[key] || {}; return { nome: p?.nome || base.nome || key, papel: p?.papel || base.papel || '', familia: p?.familia || base.familia || (p && p.tipo !== 'cliente' ? 'equipe' : ''), tela: p?.tela_inicial || '' }; };
  const personName = (key) => key ? personaInfo(key).nome : '—';
  const cleanName = name => String(name || '').replace(/\s*\([^)]*\)\s*$/, '');
  // A rota /demo/documentos acrescenta assinatura_confere apenas para exibição.
  // Essa propriedade não pertence ao conteúdo assinado e deve ser removida antes do envio.
  const cleanDoc = doc => { if (!doc) return doc; const { assinatura_confere, ...signed } = doc; return signed; };
  // Pessoas agrupadas por família (para nenhum seletor misturar as histórias).
  function byFamily(keys) {
    const groups = {};
    for (const k of keys) { const f = personaInfo(k).familia || 'outros'; (groups[f] ||= []).push(k); }
    return [...FAMILY_ORDER, 'outros'].filter(f => groups[f]?.length).map(f => [f, groups[f]]);
  }
  const familyName = f => rotulo('familias', f);
  const personaOptions = () => byFamily(state.personas.map(p => p.chave)).map(([f, keys]) => `<optgroup label="${esc(familyName(f))}">${keys.map(k => `<option value="${esc(k)}" ${state.persona === k ? 'selected' : ''}>${esc(cleanName(personName(k)))}</option>`).join('')}</optgroup>`).join('');
  const shortRole = key => { const papel = personaInfo(key).papel; return papel.split(/[;(]/)[0].trim() || papel; };
  const fmtUsd = value => Number(value || 0).toLocaleString('pt-BR', { style: 'currency', currency: 'USD', maximumFractionDigits: 2 });
  const fmtNum = value => Number(value || 0).toLocaleString('pt-BR');
  const fmtDec = (value, casas = 2) => Number(value || 0).toLocaleString('pt-BR', { minimumFractionDigits: casas, maximumFractionDigits: casas });
  const fmtPct = value => Number(value || 0).toLocaleString('pt-BR', { maximumFractionDigits: 2 }) + '%';
  const fmtDate = value => value ? new Date(value).toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' }) : '—';
  const fmtDay = value => { if (!value) return '—'; const m = String(value).match(/^(\d{4})-(\d{2})-(\d{2})/); return m ? `${m[3]}/${m[2]}/${m[1]}` : fmtDate(value); };
  const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const shortHash = value => { const v = String(value || ''); return v.length > 14 ? v.slice(0, 6) + '…' + v.slice(-4) : v; };
  const isHashLike = value => /^0x[0-9a-fA-F]{12,}$/.test(String(value || '')) || /^[0-9a-f]{32,}$/.test(String(value || ''));
  const copyChip = value => `<span class="copy-chip"><code title="${esc(value)}">${esc(shortHash(value))}</code><button type="button" class="copy-button" data-action="copy:${esc(value)}" aria-label="Copiar ${esc(shortHash(value))}">${glyph('copy')}</button></span>`;

  // Rótulos em português para tudo o que a API devolve como código. A cópia local abaixo é a de
  // GET /api/demo/rotulos; quando há sandbox, o front busca a versão do servidor (que prevalece).
  const ROTULOS_BASE = {"estados":{"instrucao":{"RASCUNHO":"Rascunho","VIGENTE":"Vigente","SUBSTITUIDA":"Substituída","REVOGADA":"Revogada"},"caso":{"COMUNICADO":"Comunicado (documentos do evento pendentes)","AGUARDANDO_CONFIRMACOES":"Aguardando confirmações","EVENTO_CONFIRMADO":"Evento confirmado","EM_PARTILHA":"Em partilha","SUSPENSO":"Suspenso por contestação","ANALISE_HUMANA":"Em análise humana","ENCERRADO":"Encerrado","REVOGADO":"Revogado (prova de vida)","ARQUIVADO":"Arquivado"},"quinhao":{"LOCALIZANDO":"Localizando o beneficiário","NOTIFICADO":"Beneficiário avisado","EM_VERIFICACAO":"Verificando a identidade","EM_ANALISE":"Em análise","PEDE_DOCUMENTOS":"Documentos pendentes","EM_REVISAO":"Em revisão por analista","NEGADO":"Negado","PRAZO_CONTESTACAO":"Prazo de contestação","PRONTO":"Pronto para execução","EXECUTADO":"Executado","CONTESTADO":"Contestado","REVOGADO":"Revogado (prova de vida)"},"contestacao":{"ABERTA":"Aberta","DECIDIDA":"Decidida"},"busca_ativa":{"ABERTA":"Aberta","CONCLUIDA":"Concluída"},"alerta_prova_de_vida":{"ABERTO":"Aberto","RESPONDIDO":"Respondido"},"oferta":{"ABERTA":"Aberta","COMPROMETIDA":"Proposta aceita (aguarda a execução)","LIQUIDADA":"Liquidada","CANCELADA":"Cancelada"},"proposta":{"PENDENTE":"Pendente","ACEITA":"Aceita","LIQUIDADA":"Liquidada","CANCELADA":"Cancelada"}},"acoes":{"publicar":"Instrução publicada","substituir":"Instrução substituída por nova versão","revogar":"Revogado","comunicar_evento":"Falecimento comunicado","aceitar_documentos_evento":"Documentos do evento aceitos","confirmar":"Guardião confirmou o evento","confirmar_evento":"Evento confirmado pelos guardiões","recusar_evento":"Guardião discordou do evento","impasse":"Impasse: confirmações impossíveis, caso vai para análise humana","arquivar":"Caso arquivado pela analista","abrir_partilha":"Partilha aberta","suspender":"Caso suspenso por contestação","retomar":"Caso retomado","encerrar":"Caso encerrado","criar_quinhao":"Quinhão criado","notificar":"Beneficiário avisado","usar_codigo":"Código de acesso usado","verificar_identidade":"Identidade verificada","analisar":"Análise iniciada","emitir_parecer":"Parecer emitido","enviar_documento":"Documento enviado","concluir_revisao":"Revisão concluída pela analista","dispensar_revisao":"Revisão dispensada pela analista","negar":"Negado pela analista","escolher_saida":"Forma de recebimento escolhida","expirar_prazo":"Prazo de contestação terminou","executar":"Quinhão executado","contestar":"Contestação registrada","decidir_contestacao":"Contestação decidida pela analista","decidir_procedente":"Contestação procedente","retomar_analise":"Análise retomada","retomar_notificacao":"Aviso ao beneficiário retomado","alerta_prova_de_vida":"Pedido de prova de vida (inatividade)","prova_de_vida":"Titular provou que está vivo","abrir_busca_ativa":"Busca ativa aberta pelo assessor","registrar_contato":"Contato do assessor registrado","concluir_busca_ativa":"Busca ativa concluída","aprovar_carteira":"Carteira aprovada na lista","bloquear_carteira":"Carteira do titular bloqueada para a sucessão","desbloquear_carteira":"Carteira do titular desbloqueada","ofertar":"Cotas postas à venda","propor":"Proposta de compra","aceitar_proposta":"Proposta aceita","cancelar_oferta":"Oferta cancelada","cancelar_proposta":"Proposta cancelada","liquidar":"Venda liquidada","mover_cota":"Movimento de cotas","mover_usd":"Movimento de dólares de teste","cadastrar_regra":"Regra de jurisdição cadastrada","ancorar_trilha":"Hash da trilha ancorado na rede de teste","criar_sandbox":"Sandbox de demonstração criado","avancar_relogio_demo":"Relógio da demo adiantado","voltar_relogio_demo":"Relógio da demo voltou ao presente","simular_adulteracao_demo":"Adulteração simulada (demonstração)"},"prefixos_acao":{"recusado:":"Tentativa recusada: "},"acoes_da_api":{"publicar_instrucao":"publicar instrução","revogar_instrucao":"revogar instrução","provar_vida":"provar que está vivo","comunicar_evento":"comunicar falecimento","enviar_documento_evento":"enviar documento do evento","confirmar_evento":"confirmar o evento","recusar_evento":"discordar do evento","arquivar_caso":"arquivar o caso","contestar":"contestar","decidir_contestacao":"decidir contestação","acessar":"entrar com o código","enviar_identidade":"enviar identidade","enviar_documento":"enviar documento","escolher_saida":"escolher a forma de recebimento","revisar":"revisar o quinhão","executar":"executar o quinhão","registrar_contato":"registrar contato","ancorar_trilha":"ancorar a trilha","cadastrar_regra":"cadastrar regra","transferir_cotas":"transferir cotas","ofertar":"pôr cotas à venda","propor":"fazer proposta","aceitar_proposta":"aceitar proposta","liquidar":"liquidar a venda","cancelar_oferta":"cancelar oferta","cancelar_proposta":"cancelar proposta","definir_aprovacao":"aprovar ou reprovar carteira","avancar_relogio":"adiantar o relógio","voltar_relogio":"voltar o relógio","verificar_inatividade":"verificar inatividade","busca_ativa":"atualizar a busca ativa","teste":"ação de teste"},"documentos":{"atestado_obito":"Atestado de óbito","certidao_registro_apostilada":"Certidão de registro apostilada","declaracao_testemunhas":"Declaração de testemunhas","identidade":"Documento de identidade","vinculo":"Prova de vínculo com o titular","residencia_fiscal":"Comprovante de residência fiscal","representante_legal":"Documento de representante legal"},"saidas":{"portabilidade_propria":"Portabilidade para a carteira própria","portabilidade_custodiante":"Portabilidade para um custodiante habilitado","resgate":"Resgate (com penalidade de saída antecipada)","venda_secundario":"Venda no mercado secundário","custodia_menor":"Conta de custódia até a maioridade"},"condicoes_execucao":{"caso_em_partilha":"Caso em partilha","evento_confirmado":"Evento confirmado pelos guardiões","parecer_aprova":"Parecer aprovado","revisao_concluida":"Revisão humana concluída","prazo_vencido":"Prazo de contestação vencido","sem_contestacao_aberta":"Sem contestação aberta","saida_escolhida":"Forma de recebimento escolhida","menor_em_custodia":"Menor só em custódia","regras_de_transferencia":"Regras de transferência do mercado"},"itens_parecer":{"evento_confirmado":"Evento confirmado","identidade":"Identidade","menor":"Beneficiário menor de idade","representante":"Representante legal","recebimento_direto":"Recebimento na carteira própria","revisao_humana":"Revisão humana"},"status_item_parecer":{"cumprido":"Cumprido","faltando":"Pendente","bloqueio":"Bloqueado","aviso":"Atenção"},"resultados_parecer":{"APROVA":"Aprovado","PEDE_DOCUMENTOS":"Pede documentos","PENDENTE":"Pendente de revisão","NEGA":"Negado"},"papeis_trilha":{"titular":"Titular","beneficiario":"Beneficiário","guardiao":"Guardião","parte_interessada":"Parte interessada","cliente":"Cliente","assessor":"Assessor","analista":"Analista","executor":"Executor","auditor":"Auditoria","gestor":"Gestora da lista de carteiras","cartorio":"Cartório","estrutura":"Estrutura Lina Global","sistema":"Sistema","tentativa":"Tentativa"},"canais":{"email":"E-mail","sms":"SMS","whatsapp":"WhatsApp","telefone":"Telefone","presencial":"Presencial","carta":"Carta"},"resultados_contato":{"localizado":"Falei com a pessoa","sem_resposta":"Sem resposta","dados_desatualizados":"Contato desatualizado"},"movimentos_mercado":{"emissao":"Emissão","transferencia":"Transferência","sucessao":"Transferência por sucessão","resgate":"Resgate","liquidacao":"Liquidação de venda","pagamento":"Pagamento","spread":"Spread da estrutura"},"jurisdicoes":{"A":"Aurora (fictícia)","B":"Bruma (fictícia)","C":"Cora (fictícia)"},"campos_execucao":{"saida":"Forma de recebimento","nome":"Forma de recebimento","cotas":"Cotas","bruto_usd":"Valor bruto das cotas (cotação de tela)","tarifa_usd":"Tarifa","carencia_restante_meses":"Carência que falta (meses)","penalidade_percentual":"Penalidade de saída antecipada","penalidade_usd":"Penalidade","penalidade_residual_percentual":"Penalidade que faltava","liquido_usd":"Valor líquido recebido","cotacao_tela_usd":"Cotação de tela por cota","piso_usd":"Piso (valor de resgate de hoje)","preco_referencia_usd":"Preço de referência por cota","preco_por_cota_usd":"Preço por cota (proposta aceita)","desagio_percentual":"Deságio sobre a cotação de tela","desagio_usd":"Deságio total","spread_percentual":"Spread da estrutura","spread_usd":"Spread da estrutura","bruto_venda_usd":"Valor bruto da venda","explicacao":"Como a conta foi feita","comprador":"Carteira de quem comprou","recebedor":"Carteira que recebeu os dólares","de":"Carteira de origem","para":"Carteira de destino","cotas_queimadas":"Cotas resgatadas","movimento":"Movimento na carteira","oferta_id":"Oferta (id interno)","proposta_id":"Proposta (id interno)","movimento_id":"Movimento (id interno)","referencia":"Referência da sucessão (hash)"},"revisao":{"obrigatoria":"Revisão obrigatória","recomendada":"Revisão recomendada","nao_exigida":"Revisão não exigida"},"fontes":{"recusa_guardiao":"discordância de um guardião","A":"Aurora","B":"Bruma","C":"Cora"},"familias":{"almeida":"Família Almeida","moretti":"Família Moretti","mercado":"Investidores do mercado","equipe":"Equipe da estrutura"}};
  let R = ROTULOS_BASE;
  let rotulosCarregados = false;
  const humanize = s => String(s ?? '').replaceAll('_', ' ').toLowerCase().replace(/^\S/, m => m.toUpperCase());
  function rotulo(grupo, chave) {
    if (chave == null || chave === '') return '—';
    const k = String(chave);
    if (grupo === 'acoes') {
      if (k.startsWith('recusado:')) { const resto = k.slice(9); return (R.prefixos_acao?.['recusado:'] || 'Tentativa recusada: ') + (R.acoes_da_api?.[resto] || (R.acoes?.[resto] || humanize(resto)).toLowerCase()); }
      return R.acoes?.[k] || humanize(k);
    }
    if (grupo === 'itens_parecer' && k.startsWith('doc:')) return R.documentos?.[k.slice(4)] || humanize(k.slice(4));
    if (grupo.startsWith('estados.')) return R.estados?.[grupo.slice(8)]?.[k] || humanize(k);
    if (grupo === 'jurisdicao') return (R.jurisdicoes?.[k] || k).replace(' (fictícia)', '');
    return R[grupo]?.[k] || humanize(k);
  }
  const est = (maquina, codigo) => rotulo('estados.' + maquina, codigo);
  const jurName = code => rotulo('jurisdicao', code);
  const fontesText = fontes => (fontes || []).map(f => rotulo('fontes', String(f).split('·')[0])).join(', ');
  async function loadRotulos() {
    if (rotulosCarregados) return;
    try { const r = await api('/demo/rotulos', { noSandbox: true, noPersona: true }); if (r && typeof r === 'object') { R = { ...ROTULOS_BASE, ...r }; rotulosCarregados = true; } } catch { /* a cópia local continua valendo */ }
  }
  // Mantido para compatibilidade: busca o código em todos os grupos de rótulos.
  const titleCase = s => { const k = String(s ?? ''); for (const m of ['quinhao','caso','instrucao','oferta','proposta','contestacao']) if (R.estados?.[m]?.[k]) return R.estados[m][k]; for (const g of ['acoes','documentos','saidas','condicoes_execucao','status_item_parecer','resultados_parecer','canais','movimentos_mercado','papeis_trilha']) if (R[g]?.[k.toLowerCase()] || R[g]?.[k]) return R[g][k.toLowerCase()] || R[g][k]; return humanize(k); };
  const badge = (text, kind = '') => `<span class="pill ${kind}">${esc(text)}</span>`;
  const button = (text, action, kind = 'dark', extra = '') => `<button type="button" class="button button-${kind}" data-action="${esc(action)}" ${extra}>${text}</button>`;
  const emptyState = (title, text, action = '', label = '', icon = 'inbox') => `<div class="empty-state"><div class="empty-icon">${glyph(icon)}</div><p class="empty-title">${esc(title)}</p><p>${esc(text)}</p>${action ? button(esc(label), action, 'dark') : ''}</div>`;
  const isPublicPage = page => PUBLIC_PAGES.has(page);
  const canBootstrapPage = page => SANDBOX_BOOTSTRAP_PAGES.has(page);
  const reportSourcesFor = titular => REPORT_DEATH_SOURCES[titular] || [];

  // Nomes das regras que a API cita quando recusa algo ("regra": código estável).
  const REGRAS = { facial_minimo:'Semelhança facial mínima da jurisdição', confirmacao_unica:'Cada guardião confirma uma única vez', guardiao_ja_se_manifestou:'Cada guardião se manifesta uma única vez', instrucao_congelada:'Instrução congelada depois do evento', condicoes_execucao:'Condições para executar o quinhão', segregacao:'Segregação de funções', prazo_contestacao:'Prazo de contestação', menor:'Menor de idade nunca age sozinho', menor_representante:'Menor precisa de representante legal', saida_permitida:'Formas de recebimento permitidas pelo parecer', soma_100:'Os percentuais somam 100%', tres_guardioes:'Três guardiões distintos', guardiao_nao_beneficiario:'Guardião não pode ser beneficiário', beneficiario_duplicado:'Beneficiário repetido', autenticidade:'Assinatura do documento', revisao_obrigatoria:'Revisão humana obrigatória', revogacao_apos_execucao:'Prova de vida depois de uma execução', caso_unico:'Um caso aberto por titular', documento_pertinente:'Documento pertinente ao caso', nome_completo:'Nome completo', data_nascimento:'Data de nascimento', regra_yaml:'Formato da regra (YAML)', regra_formato:'Formato da regra', trilha_integra:'Trilha íntegra', recusa_guardiao:'Discordância de guardião', motivo_codigo:'Motivo em código curto' };
  const MERCADO_REGRAS = { remetente_nao_aprovado:'Carteira de origem não aprovada', destinatario_nao_aprovado:'Carteira de destino não aprovada', pausado:'Mercado pausado', carteira_em_sucessao:'Carteira em sucessão (só o cartório movimenta)', permanencia_minima:'Prazo mínimo de permanência', saldo_insuficiente:'Saldo livre insuficiente', limite_concentracao:'Limite de concentração', quantidade_invalida:'Quantidade inválida', referencia_ja_usada:'Referência de sucessão já usada', sem_caso_de_sucessao:'Sem caso de sucessão aberto', referencia_invalida:'Referência inválida', preco_abaixo_do_piso:'Preço abaixo do piso', preco_acima_da_tela:'Preço acima da cotação de tela', cotacao_desatualizada:'Cotação desatualizada', oferta_indisponivel:'Oferta indisponível', proposta_indisponivel:'Proposta indisponível', mesma_carteira:'Mesma carteira nas duas pontas', saldo_moeda_insuficiente:'Saldo em dólares insuficiente', valor_menor_que_custos:'Valor menor que os custos', somente_parte:'Só as partes da negociação' };
  function ruleName(code) {
    if (!code) return '';
    const c = String(code);
    if (c.startsWith('mercado:')) return 'Mercado — ' + (MERCADO_REGRAS[c.slice(8)] || humanize(c.slice(8)));
    return REGRAS[c] || humanize(c);
  }

  async function api(path, options = {}) {
    const headers = { ...(options.headers || {}) };
    if (state.sandbox && options.noSandbox !== true && !headers['X-Sandbox']) headers['X-Sandbox'] = state.sandbox;
    if (state.persona && options.noPersona !== true && !headers['X-Persona']) headers['X-Persona'] = state.persona;
    if (options.body !== undefined) headers['Content-Type'] = 'application/json';
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), options.timeout || 20000);
    let response, text;
    try {
      response = await fetch(`/api${path}`, {
        method: options.method || 'GET', headers, signal: controller.signal,
        body: options.body === undefined ? undefined : JSON.stringify(options.body),
      });
      text = await response.text();
    } catch (error) {
      if (error.name === 'AbortError') throw new Error('O servidor demorou a responder. Confira o estado da operação antes de tentar novamente.');
      throw new Error('Sem conexão com o servidor. Confira sua internet e tente de novo.');
    } finally {
      clearTimeout(timeout);
    }
    let data = null;
    try { data = text ? JSON.parse(text) : null; } catch { data = { mensagem: text }; }
    if (!response.ok) {
      const err = new Error(data?.mensagem || data?.detail || `Não foi possível concluir a operação (${response.status}).`);
      err.status = response.status; err.data = data; throw err;
    }
    return data;
  }

  // Avisos: os de sucesso somem sozinhos; os de erro ficam na tela até a pessoa fechar (×).
  function toast(message, type = '') {
    const host = $('#toastRegion');
    const node = document.createElement('div');
    node.className = `toast ${type}`;
    node.setAttribute('role', type === 'error' ? 'alert' : 'status');
    const text = document.createElement('span');
    text.textContent = message;
    node.appendChild(text);
    if (type === 'error') {
      const close = document.createElement('button');
      close.type = 'button'; close.className = 'toast-close'; close.textContent = '×';
      close.setAttribute('aria-label', 'Fechar aviso');
      close.addEventListener('click', () => node.remove());
      node.appendChild(close);
    }
    host.appendChild(node);
    if (type !== 'error') window.setTimeout(() => node.remove(), 4800);
  }

  // Cartão "Por que não deu": recusas (409/422) explicadas na própria tela, com a regra e o que falta.
  function refusalHtml(r) {
    if (!r) return '';
    const pend = (r.pendentes || []).map(p => `<li>${esc(rotulo('condicoes_execucao', p))}</li>`).join('');
    const regra = r.regra ? `<p class="refusal-rule"><strong>Regra:</strong> ${esc(ruleName(r.regra))}${r.fontes?.length ? ` · ${esc(fontesText(r.fontes))}` : ''}${r.codigo_bloqueio ? ` · código de bloqueio ${esc(r.codigo_bloqueio)} (o mesmo do contrato)` : ''}</p>` : '';
    return `<div class="refusal-card" role="alert" tabindex="-1" id="refusalCard"><div class="refusal-head"><span class="refusal-icon" aria-hidden="true">✋</span><div><strong>Por que não deu</strong><p>${esc(r.mensagem)}</p></div><button type="button" class="toast-close" data-action="closeRefusal" aria-label="Fechar explicação">×</button></div>${regra}${pend ? `<div class="refusal-pending"><strong>O que ainda falta</strong><ul>${pend}</ul></div>` : ''}<p class="help-text">A tentativa ficou registrada na trilha de auditoria. Nada foi alterado.</p></div>`;
  }
  function showRefusal(error) {
    const d = error.data || {};
    state.refusal = { page: state.page, mensagem: error.message, regra: d.regra, pendentes: d.pendentes, codigo_bloqueio: d.codigo_bloqueio, fontes: d.fontes };
    const slot = $('#refusalSlot');
    if (slot) { slot.innerHTML = refusalHtml(state.refusal); const card = $('#refusalCard'); if (card) { card.scrollIntoView?.({ behavior: 'smooth', block: 'center' }); card.focus?.({ preventScroll: true }); } }
  }
  function explainError(error) {
    if (error.status === 410 && state.sandbox) { recoverExpiredSandbox().catch(e => toast(e.message, 'error')); return; }
    if ([409, 422].includes(error.status) && error.data && error.data.erro !== 'dados_invalidos') {
      showRefusal(error);
      if (!$('#refusalSlot')) toast(error.message, 'error');
      return;
    }
    toast(error.message || 'Ocorreu um erro inesperado.', 'error');
  }
  function saveState() {
    storage.setItem('cd.page',state.page);
    storage.setItem('cd.tour',JSON.stringify(state.tour||null));
    storage.setItem('cd.tourSandboxes',JSON.stringify(state.tourSandboxes||{}));
    storage.setItem('cd.expiresAt',state.expiresAt||'');
    storage.setItem('cd.accountEmail', state.accountEmail);
    storage.setItem('cd.mode', state.mode);
    storage.setItem('cd.role', state.role);
    storage.setItem('cd.sandbox', state.sandbox || '');
    storage.setItem('cd.persona', state.persona || 'pedro');
    storage.setItem('cd.caseId', state.caseId || '');
    storage.setItem('cd.quinhaoId', state.quinhaoId || '');
  }

  async function createSandbox(quiet = false, targetPage = 'demo', shouldRender = true) {
    try {
      const data = await api('/demo/sandbox', { method: 'POST', noSandbox: true, noPersona: true });
      adoptSandbox(data.sandbox, data.personas || [], data.expira_em || '');
      state.page = targetPage;
      state.tour = null;
      saveState();
      updateHeader();
      loadRotulos().then(updateHeader).catch(() => {});
      if (!quiet) toast('Sua sandbox foi criada. Os dados desta sessão são fictícios.', 'success');
      if (shouldRender) await render();
      return true;
    } catch (error) { explainError(error); return false; }
  }
  function adoptSandbox(id, personas, expiresAt) {
    state.sandbox = id;
    state.expiresAt = expiresAt || ''; state.auditCase = '';
    if (personas?.length) state.personas = personas;
    if (!state.personas.some(p => p.chave === state.persona)) state.persona = 'pedro';
    state.caseId = null;
    state.quinhaoId = null;
    state.docs = [];
    state.refusal = null;
    state.reportDeathDraft = { titular: 'antonio', reporter: '' };
  }

  let recoveringSandbox=false;
  async function recoverExpiredSandbox() {
    if(recoveringSandbox)return;
    recoveringSandbox=true;
    const previous={mode:state.mode,role:state.role,persona:state.persona,accountEmail:state.accountEmail};
    state.sandbox='';state.expiresAt='';state.caseId=null;state.quinhaoId=null;state.tour=null;saveState();
    try {
      if(await createSandbox(true,previous.mode==='sandbox'?'demo':'home',false)){
        Object.assign(state,previous);
        if(!state.personas.some(p=>p.chave===state.persona))state.persona='pedro';
        state.page=previous.mode==='sandbox'?'demo':profileHome();
        toast('A sessão anterior expirou. Um novo ambiente foi criado; a operação anterior não foi repetida.','info');
      }else{state.mode='portal';state.role='';state.accountEmail='';state.page='home';}
      saveState();await render();
    }finally{recoveringSandbox=false;}
  }
  const teamPages={assessor:'carlos',analyst:'ana',executor:'eduardo',audit:'auditoria',cases:'ana'};
  const pageRoles={assessor:'assessor',analyst:'analista',executor:'executor',audit:'auditor',cases:'analista'};
  // No sandbox, telas de um papel específico trocam sozinhas para quem pode vê-las (e avisam).
  function alignTeamPersona(){
    if(state.mode!=='sandbox')return;
    if(teamPages[state.page]){
      const p=state.personas.find(x=>x.chave===state.persona);
      if(p?.tipo!==pageRoles[state.page]&&state.personas.some(x=>x.chave===teamPages[state.page]))state.persona=teamPages[state.page];
      return;
    }
    if(state.page==='owner'&&!OWNERS.includes(state.persona)&&state.personas.some(x=>x.chave==='antonio')){
      state.persona='antonio';
      toast('“Minha sucessão” é a tela do titular: mostrando como António Almeida.','info');
    }
  }
  async function enterDemo() {
    state.mode = 'sandbox'; state.role = ''; state.accountEmail = '';
    if (!state.sandbox) {
      if (!await createSandbox(true, 'demo')) { state.mode = 'portal'; saveState(); return; }
      toast(`Sua cópia das duas famílias está pronta. Você começa vendo como ${cleanName(personName(state.persona))}; troque a pessoa em “Você está vendo como” ou use “Comece aqui”.`, 'info');
      return;
    }
    state.page = 'demo'; saveState(); await render();
  }

  async function openLogin(role = 'citizen', target = '') {
    if (!roleInfo[role]) return;
    state.loginRole = role; state.loginTarget = target; state.authView = 'login'; state.accountEmail = '';
    state.mode = 'portal'; state.role = ''; state.page = 'login';
    saveState(); await render();
  }

  async function openPage(page) {
    if (!page) return;
    state.menuOpen = false;
    $('#mobileMenu').classList.add('hidden');
    $('#menuToggle').setAttribute('aria-expanded', 'false');
    if (page === 'demo') return enterDemo();
    if (!allowedPage(page)) {
      if (!activeRole() && state.mode === 'portal') {
        if (['access','reportDeath','protocol','myShares','inbox','contest','market'].includes(page)) return openLogin('citizen', page);
        if (page === 'owner') return openLogin('owner', page);
        if (page === 'guardian') return openLogin('guardian', page);
      }
      toast('Este serviço não está disponível para o perfil atual.', 'error');
      return;
    }
    state.page = page; saveState(); await render();
  }

  const isTestAccount = email => String(email || '').startsWith('teste:');
  async function loadSession() {
    if (!state.sandbox) { state.role='';state.accountEmail='';state.mode='portal';if(!PUBLIC_PAGES.has(state.page)||state.page==='login')state.page='home';restoreHash();updateHeader(); await render(); return; }
    try {
      state.personas = await api('/demo/personas', { noPersona: true });
      await loadRotulos();
      if (!state.personas.some(p => p.chave === state.persona)) { state.persona = 'pedro'; state.role = ''; }
      if (state.mode === 'portal' && activeRole()) {
        const account = isTestAccount(state.accountEmail) ? { role: state.role, key: state.accountEmail.slice(6) } : readAccounts()[state.accountEmail];
        if (!account || account.role!==state.role || account.key!==state.persona || !activeRole().keys.includes(state.persona)) {state.role='';state.accountEmail='';saveState();}
      }
      if (!allowedPage(state.page) || state.page==='login' || (['quinhao','simulation'].includes(state.page)&&!state.quinhaoId)) state.page=state.mode==='sandbox'?'demo':profileHome();
      restoreHash();updateHeader(); await render();
    } catch (error) {
      if(error.status===410){await recoverExpiredSandbox();return;}
      state.expiresAt=''; state.sandbox = ''; state.personas = []; state.caseId = null; state.quinhaoId = null; state.mode = 'portal'; state.role = ''; state.accountEmail=''; state.page = 'home'; state.tour = null; saveState();
      updateHeader(); await render();
      toast('A sandbox anterior não está mais disponível. Crie uma nova para continuar.', 'error');
    }
  }

  function updateHeader() {
    const control = $('#personaControl');
    const ribbon = $('#demoRibbon');
    const inSandbox = Boolean(state.sandbox) && state.mode === 'sandbox';
    control.classList.toggle('hidden', !inSandbox);
    ribbon.hidden = true;
    const app = appMode();
    document.body.classList.toggle('app-mode', app);
    const sidebar = $('#appSidebar'); if (sidebar) sidebar.hidden = !app;
    const avatar = $('#sideAvatar'); if (avatar) avatar.textContent = app ? initials(personName(state.persona)) : '';
    const account = $('#sideAccount'); if (account) { account.hidden = !app || inSandbox; account.innerHTML = app && !inSandbox ? `<strong>${esc(cleanName(personName(state.persona)))}</strong>` : ''; }
    $('#portalAccount').hidden = state.mode === 'sandbox' || !activeRole();
    $('#portalAccount').textContent = activeRole() ? cleanName(personName(state.persona)) + ' · ' + activeRole().label : '';
    $('#exitPortal').hidden = !activeRole() && state.mode !== 'sandbox';
    $('#enterPortal').hidden = Boolean(activeRole()) || state.mode === 'sandbox';
    $('#sandboxEntry').textContent = state.mode === 'sandbox' ? 'Demonstração' : 'Entrar no sandbox';
    $$('footer [data-page]').forEach(el => { el.hidden = !allowedPage(el.dataset.page) || (el.dataset.page === 'demo' && state.mode !== 'sandbox'); });
    $$('[data-sandbox-only]').forEach(el=>{el.hidden=state.mode!=='sandbox';});
    $$('[data-portal-only]').forEach(el=>{el.hidden=state.mode==='sandbox';});
    $$('footer [data-footer-group]').forEach(group=>{group.hidden=!$$('[data-page]',group).some(link=>!link.hidden);});
    if (state.sandbox) {
      $('#personaSelect').innerHTML = personaOptions();
      $('#sandboxLabel').textContent = personaInfo(state.persona).papel || (activeRole()?.label || '');
    }
    $$('.nav-link').forEach(el => {const active=el.dataset.page===state.page;el.classList.toggle('active',active);if(active)el.setAttribute('aria-current','page');else el.removeAttribute('aria-current');});
  }

  const GROUP_KICKER = {'Geral':'Portal de serviços','Para o cidadão':'Para o cidadão','Para o titular':'Para o titular','Para o guardião':'Para o guardião','Equipe':'Equipe da estrutura','Transparência':'Transparência','Demonstração':'Demonstração'};
  const kickerFor = page => GROUP_KICKER[pages.find(p => p.id === ({quinhao:'myShares',simulation:'myShares'}[page] || page))?.group] || 'Portal de serviços';
  // Telas que cada pessoa realmente usa na história (o resto fica em "Outras telas").
  const PERSONA_PAGES = {
    antonio:['owner'], giulia:['owner'],
    pedro:['reportDeath','protocol','inbox','access','myShares'], carlos:['assessor','reportDeath','cases'], paolo:['guardian','reportDeath','protocol','inbox'],
    sofia:['access','inbox','myShares','market'], marta:['access','inbox','myShares','contest'], luca:['access','inbox','myShares'], marco:['access','inbox','myShares'], chiara:['contest','inbox','access'],
    helena:['guardian','protocol'], rui:['guardian','protocol'], joana:['guardian','protocol'], beatriz:['guardian','protocol'], elena:['guardian','protocol'], bianchi:['guardian','protocol'],
    ines:['market'], otto:['market'], ana:['analyst','rules','cases'], bruno:['analyst','rules','cases'], eduardo:['executor','cases'], auditoria:['audit','machines','cases'],
  };
  const appMode = () => Boolean(state.sandbox) && (state.mode === 'sandbox' || Boolean(activeRole()));
  const initials = name => cleanName(name).replace(/^Dr\.\s*/,'').split(/\s+/).filter(Boolean).slice(0,2).map(w=>w[0]).join('').toUpperCase();
  const navPageFor = page => ({quinhao:'myShares',simulation:'myShares',login:'home'}[page] || page);
  function navButton(p, selected) {
    const on = navPageFor(selected) === p.id;
    return `<button data-page="${p.id}" class="nav-item${on ? ' active' : ''}" ${on ? 'aria-current="page"' : ''}><span class="nav-ico">${iconFor(p.id)}</span><span>${esc(p.label)}</span></button>`;
  }
  function renderAppNav(selected = state.page) {
    const nav = $('#appNav'); if (!nav) return;
    if (!appMode()) { nav.innerHTML = ''; return; }
    const groups = ['Para o cidadão', 'Para o titular', 'Para o guardião', 'Equipe', 'Transparência', 'Geral'];
    if (state.mode !== 'sandbox') {
      const mine = pages.filter(p => activeRole().pages.includes(p.id));
      nav.innerHTML = `<div class="nav-section"><p class="nav-title">Sua área</p>${mine.map(p => navButton(p, selected)).join('')}</div><div class="nav-section"><p class="nav-title">Portal</p>${pages.filter(p => ['home','services','faq'].includes(p.id)).map(p => navButton(p, selected)).join('')}</div>`;
      return;
    }
    const mineIds = PERSONA_PAGES[state.persona] || [];
    const mine = mineIds.map(id => pages.find(p => p.id === id)).filter(Boolean);
    const rest = groups.map(g => [g, pages.filter(p => p.group === g && p.id !== 'demo' && !mineIds.includes(p.id))]).filter(([, l]) => l.length);
    const restOpen = !mineIds.includes(navPageFor(selected)) && selected !== 'demo';
    nav.innerHTML = `<div class="nav-section">${navButton(pages.find(p => p.id === 'demo'), selected)}</div>
      ${mine.length ? `<div class="nav-section"><p class="nav-title">Telas de ${esc(cleanName(personName(state.persona)).split(' ')[0])}</p>${mine.map(p => navButton(p, selected)).join('')}</div>` : ''}
      <details class="nav-section nav-more" ${restOpen ? 'open' : ''}><summary class="nav-title">Todas as telas</summary>${rest.map(([g, l]) => `<p class="nav-sub">${esc(g)}</p>${l.map(p => navButton(p, selected)).join('')}`).join('')}</details>`;
  }
  function shell(title, description, content, selected = state.page, kicker = '') {
    const groups = ['Geral', 'Para o cidadão', 'Para o titular', 'Para o guardião', 'Equipe', 'Transparência', 'Demonstração'];
    const visible = group => pages.filter(p => p.group === group && (p.id !== 'demo' || state.mode === 'sandbox') && allowedPage(p.id));
    // No celular o menu lateral vira um seletor "Ir para…".
    const jump = appMode() ? `<div class="side-jump"><label for="sideJump">Ir para…</label><select id="sideJump">${groups.map(group => { const items = visible(group); return items.length ? `<optgroup label="${esc(group)}">${items.map(p => `<option value="${p.id}" ${navPageFor(selected) === p.id ? 'selected' : ''}>${esc(p.label)}</option>`).join('')}</optgroup>` : ''; }).join('')}</select></div>` : '';
    const refusal = state.refusal && state.refusal.page === state.page ? refusalHtml(state.refusal) : '';
    renderAppNav(selected);
    const who = state.mode === 'sandbox' && state.sandbox ? `<span class="topbar-who">${esc(cleanName(personName(state.persona)))}</span>` : '';
    return `<div class="page-wrap${appMode() ? ' in-app' : ''}">${jump}<header class="topbar"><div class="topbar-copy"><p class="topbar-kicker">${esc(kicker || kickerFor(selected))}${who ? ' · ' + who : ''}</p><h1>${esc(title)}</h1>${description ? `<p class="topbar-desc">${esc(description)}</p>` : ''}</div></header><div id="refusalSlot" aria-live="assertive">${refusal}</div><div class="page-body">${content}</div></div>`;
  }

  // Itens do parecer: o que falta fica à vista; o que já foi cumprido fica recolhido.
  function foldItems(itens, kinds, withSource = true) {
    const row = item => `<div class="data-row"><span>${esc(item.mensagem || rotulo('itens_parecer', item.codigo))}${withSource && item.fontes?.length ? `<small class="data-detail">Regra de ${esc(fontesText(item.fontes))}</small>` : ''}</span><strong>${badge(rotulo('status_item_parecer', item.status), kinds[item.status] || 'muted')}</strong></div>`;
    const ok = itens.filter(i => i.status === 'cumprido'), other = itens.filter(i => i.status !== 'cumprido');
    return `<div class="data-list">${other.map(row).join('')}</div>${ok.length ? `<details class="fold"><summary>${ok.length} ${ok.length === 1 ? 'exigência cumprida' : 'exigências cumpridas'}</summary><div class="data-list">${ok.map(row).join('')}</div></details>` : ''}`;
  }
  // Grades de layout (as telas usam duas colunas quando há espaço).
  const cols = (main, aside, cls = '') => `<div class="cols ${cls}"><div class="col-main">${main}</div><aside class="col-side">${aside}</aside></div>`;
  const grid = (items, n = 2, cls = '') => `<div class="grid grid-${n} ${cls}">${items.join('')}</div>`;

  // As três jornadas do roteiro (as mesmas de GET /demo/roteiro), para a página inicial funcionar sem API.
  const JOURNEYS_HOME = [
    ['sofia', 'Sofia não sabia de nada', 'António morre. A filha Sofia, que não sabia do investimento, é avisada com discrição, prova quem é, entende o parecer e vende no mercado secundário.'],
    ['moretti', 'Luca é menor e a tia contesta', 'Luca, de 16 anos, só recebe em custódia, pelo pai. A tia Chiara, beneficiária da versão antiga, contesta e o caso inteiro é suspenso.'],
    ['extras', 'Alarme falso e país novo ao vivo', 'Inatividade só pede prova de vida, guardiões discordam e a Jurisdição Cora entra sem reprogramar nada.'],
  ];
  const journeyCards = (list, compact = false) => `<div class="journey-grid">${list.map(([id, titulo, resumo]) => `<article class="journey-card"><div class="journey-icon">${glyph('play')}</div><h3>${esc(titulo)}</h3><p>${esc(resumo)}</p>${button(`${glyph('play')} Assistir passo a passo`, 'tourStart:' + id, compact ? 'outline' : 'dark')}</article>`).join('')}</div>`;

  function renderLanding() {
    if (state.mode === 'sandbox' && state.sandbox) {
      const shortcuts = [['demo','Comece aqui','As três jornadas contadas clique a clique, com o servidor executando cada passo.'],['services','Catálogo de serviços','Explore todas as etapas e papéis.'],['reportDeath','Comunicar falecimento','Abra um processo de exemplo.'],['audit','Auditoria','Confira registros e integridade.']];
      return shell('Início do sandbox','Ambiente de testes isolado. Explore as jornadas das famílias Almeida e Moretti.', '<div class="service-grid service-grid-quick">'+shortcuts.map(([id,title,desc])=>'<button class="service-card" data-page="'+id+'"><span class="service-icon">'+iconFor(id)+'</span><span><h3>'+title+'</h3><p>'+desc+'</p><span class="card-arrow">Acessar →</span></span></button>').join('')+'</div>','home','Demonstração');
    }
    if (activeRole()) {
      return shell('Início · '+activeRole().label,'Acompanhe suas solicitações e acesse os serviços disponíveis.', '<div class="card"><h2>Bem-vindo, '+esc(cleanName(personName(state.persona)))+'</h2><p>Consulte sua área de atendimento.</p><div class="form-actions">'+button('Acessar meus serviços','services','dark')+button('Ir para minha área',profileHome(),'outline')+'</div></div>','home');
    }
    const roles = [['citizen','user','Sou cidadão / beneficiário'],['owner','owner','Sou titular'],['guardian','shield','Sou guardião']];
    // Prazos: só os que vêm das regras fictícias (nada de estimativa inventada).
    const steps = [['file','Comunicação','Protocolo na hora','Quem comunica envia o atestado; Bruma pede também a certidão apostilada.'],['shield','Confirmação','2 de 3 guardiões','3 de 3 em Cora. Quem comunicou não confirma o próprio evento.'],['search','Verificação e análise','Identidade e documentos','Revisão humana obrigatória em Bruma, para menores e quando um guardião discorda.'],['clock','Contestação','15 ou 30 dias','15 dias em Aurora, 30 em Bruma, 45 em Cora. Contestação suspende a execução.'],['arrow','Conclusão','Só com tudo cumprido','Portabilidade, resgate, custódia ou venda no mercado secundário, conforme a regra.']];
    return `<section class="portal-hero"><div class="container portal-hero-inner"><div class="portal-hero-copy"><div class="eyebrow">Portal de sucessão digital · demonstração</div><h1>Proteja o futuro.<br>Acompanhe cada etapa.</h1><p>Um caminho claro para registrar beneficiários, comunicar um falecimento e acompanhar processos de sucessão.</p><button class="portal-try" data-action="startDemo">${glyph('play')} Experimentar agora — sem cadastro <span aria-hidden="true">→</span></button><h2>Ou entre como</h2><div class="portal-role-grid">${roles.map(([id,icon,label]) => `<button class="portal-role" data-action="login:${id}">${glyph(icon)}<span>${label}</span><span class="role-arrow" aria-hidden="true">›</span></button>`).join('')}</div><button class="portal-report" data-action="login:citizen:reportDeath">${glyph('file')} Comunicar falecimento <span aria-hidden="true">→</span></button><p class="portal-test-note">Todas as entradas têm <strong>contas de teste prontas</strong>: um clique, sem e-mail nem senha.</p></div><div class="portal-hero-art" aria-hidden="true"><svg viewBox="0 0 400 330" fill="none"><rect x="78" y="38" width="244" height="255" rx="28" fill="#e5eeeb" opacity=".12"/><rect x="112" y="69" width="176" height="192" rx="16" fill="#e9f3ee" opacity=".95"/><path d="M144 113h112M144 139h82M144 165h96M144 191h60" stroke="#557b76" stroke-width="7" stroke-linecap="round"/><circle cx="283" cy="228" r="64" fill="#e6b94d"/><path d="M283 184l-34 14v27c0 22 16 35 34 43 18-8 34-21 34-43v-27z" fill="#123f44"/><path d="m267 225 11 11 23-25" stroke="white" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"/><circle cx="87" cy="254" r="26" fill="#fff" opacity=".12"/><path d="M54 81h36M72 63v36" stroke="#e6b94d" stroke-width="3" stroke-linecap="round"/></svg></div></div></section>

      <section class="section start-here" id="comeceAqui"><div class="container"><div class="section-head"><div><div class="section-kicker">Comece aqui</div><h2>Veja a demonstração contar a história</h2><p>Escolha uma jornada: o servidor executa cada passo com as regras de verdade, e a tela mostra o que aconteceu, inclusive as recusas.</p></div></div>${journeyCards(JOURNEYS_HOME)}</div></section>
      <section class="section portal-journey"><div class="container"><div class="section-head"><div><div class="section-kicker">Entenda o processo</div><h2>Como funciona</h2><p>Cinco etapas. Os prazos são os das regras fictícias de Aurora, Bruma e Cora.</p></div></div><div class="portal-steps">${steps.map(([icon,title,prazo,desc],i)=>`<article><div class="step-icon">${glyph(icon)}<span>${i+1}</span></div><h3>${title}</h3><span class="step-time">${prazo}</span><p>${desc}</p></article>`).join('')}</div><div class="notice warning mt-16"><span class="notice-icon">ⓘ</span><div><strong>Trilha auditável e revisão humana.</strong> O registro não substitui a legislação nem a análise jurídica. Casos de menores, conflitos e documentos pendentes passam por uma pessoa da equipe.</div></div></div></section>`;
  }

  const profileNames = Object.fromEntries(Object.entries(PERSONA_INFO).map(([k, v]) => [k, v.nome]));
  const normalizeEmail = value => String(value || '').trim().toLowerCase();
  const testEmail = value => /^[^\s@]+@(?:[^\s@]+\.test|exemplo\.ficticio)$/.test(value);
  function readAccounts() {
    try { const data = JSON.parse(window.localStorage.getItem('cd.accounts.v1') || '{}'); return data && typeof data === 'object' && !Array.isArray(data) ? data : {}; } catch { return {}; }
  }
  async function passwordDigest(password, salt) {
    if (!window.crypto?.subtle) throw new Error('Para criar ou acessar uma conta, utilize HTTPS ou localhost.');
    const enc = new TextEncoder();
    const key = await window.crypto.subtle.importKey('raw',enc.encode(password),'PBKDF2',false,['deriveBits']);
    const bits = await window.crypto.subtle.deriveBits({name:'PBKDF2',hash:'SHA-256',salt:enc.encode(salt),iterations:210000},key,256);
    return Array.from(new Uint8Array(bits),x=>x.toString(16).padStart(2,'0')).join('');
  }
  async function registerAccount(email,password,confirmation,key,role) {
    email = normalizeEmail(email);
    if (!testEmail(email)) throw new Error('Utilize um endereço de teste, por exemplo usuario@cartorio.test.');
    if (password.length < 8 || password.length > 128) throw new Error('A senha deve ter entre 8 e 128 caracteres.');
    if (password !== confirmation) throw new Error('As senhas não coincidem.');
    if (!roleInfo[role]?.keys.includes(key)) throw new Error('Escolha qual convite você está aceitando.');
    const accounts = readAccounts();
    if (Object.hasOwn(accounts,email)) throw new Error('Este e-mail já possui cadastro. Entre com sua senha.');
    const salt = Array.from(window.crypto.getRandomValues(new Uint8Array(16)),x=>x.toString(16).padStart(2,'0')).join('');
    const account = {role,key,salt,digest:await passwordDigest(password,salt)};
    accounts[email] = account;
    window.localStorage.setItem('cd.accounts.v1',JSON.stringify(accounts));
    return account;
  }
  async function authenticateAccount(email,password,role) {
    const account = readAccounts()[normalizeEmail(email)];
    if (!account || !roleInfo[role]?.keys.includes(account.key) || account.role !== role || await passwordDigest(password,account.salt) !== account.digest)
      throw new Error('E-mail, senha ou perfil incorretos.');
    return account;
  }
  const TEAM_ICON = { carlos: 'search', ana: 'file', bruno: 'file', eduardo: 'arrow', auditoria: 'shield' };
  const avatar = key => TEAM_ICON[key] ? `<span class="avatar avatar-team" aria-hidden="true">${glyph(TEAM_ICON[key])}</span>` : `<span class="avatar" aria-hidden="true">${esc(cleanName(personName(key)).split(' ').filter(w => /^\p{L}/u.test(w)).slice(0,2).map(w=>w[0].toUpperCase()).join(''))}</span>`;
  function renderLogin() {
    const role = roleInfo[state.loginRole] || roleInfo.citizen;
    const registering = state.authView === 'register';
    const reporting = state.loginTarget === 'reportDeath';
    const keys = reporting ? ['pedro','paolo'] : role.keys;
    const testKeys = reporting ? ['pedro','paolo'] : role.testKeys;
    const testList = byFamily(testKeys).map(([f, ks]) => `<div class="test-family"><h3>${esc(familyName(f))}</h3>${ks.map(k => `<button type="button" class="test-account" data-action="testLogin:${state.loginRole}:${k}">${avatar(k)}<span><strong>${esc(cleanName(personName(k)))}</strong><small>${esc(personaInfo(k).papel)}</small></span><span class="role-arrow" aria-hidden="true">›</span></button>`).join('')}</div>`).join('');
    const invites = byFamily(keys).map(([f, ks]) => `<fieldset class="invite-group"><legend>${esc(familyName(f))}</legend>${ks.map(k => `<label class="invite-option"><input type="radio" name="persona" value="${k}" required><span><strong>${esc(cleanName(personName(k)))}</strong><small>${esc(personaInfo(k).papel)}</small></span></label>`).join('')}</fieldset>`).join('');
    const ownForm = `<form data-form="${registering?'portalRegister':'portalLogin'}"><div class="field"><label for="loginEmail">E-mail</label><input id="loginEmail" name="email" type="email" required maxlength="160" autocomplete="username" placeholder="usuario@cartorio.test"></div><div class="field mt-12"><label for="loginPassword">Senha</label><input id="loginPassword" name="password" type="password" required minlength="8" maxlength="128" autocomplete="${registering?'new-password':'current-password'}" placeholder="Mínimo de 8 caracteres"></div>${registering?`<div class="field mt-12"><label for="confirmPassword">Confirmar senha</label><input id="confirmPassword" name="confirmation" type="password" required minlength="8" maxlength="128" autocomplete="new-password"></div><div class="field mt-12"><span class="field-label">Convite que você está aceitando</span><small>Num sistema real, o convite chega por e-mail quando o titular indica você. Na demonstração, escolha qual pessoa fictícia você é.</small><div class="invite-list">${invites}</div></div>`:''}<div class="form-actions"><button type="submit" class="button button-dark button-block">${registering?'Criar conta':'Entrar no portal'} ${glyph('arrow')}</button></div></form><div class="login-switch"><span>${registering?'Já tem uma conta?':'Ainda não tem uma conta?'}</span> <button class="portal-link" data-action="authView:${registering?'login':'register'}">${registering?'Entrar':'Criar conta'}</button></div><p class="help-text mt-12">Acesso local de teste: e-mail terminado em .test e uma senha exclusiva, sem dados pessoais. Não há recuperação de senha.</p>`;
    return `<section class="portal-login"><div class="container login-layout"><div><div class="section-kicker">Acesso ao portal</div><h1>${esc(reporting ? 'Comunicar falecimento' : role.label)}</h1><p>${esc(reporting ? 'Quem comunica precisa ter a documentação do evento. Entre como uma das pessoas abaixo.' : role.description)}</p><div class="notice"><div><strong>Demonstração sem cadastro</strong><br>Use uma conta de teste pronta: um clique e você entra como a pessoa fictícia escolhida. Não insira dados reais.</div></div><button class="portal-link mt-16" data-page="home">← Voltar para a página inicial</button></div><div class="card login-card"><div class="login-tabs" role="group" aria-label="Perfil de acesso">${Object.entries(roleInfo).map(([id,r])=>`<button type="button" data-action="login:${id}${reporting && id==='citizen' ? ':reportDeath' : ''}" aria-pressed="${state.loginRole===id}" class="${state.loginRole===id?'selected':''}">${esc(r.label)}</button>`).join('')}</div><h2>Entrar com conta de teste</h2><p class="muted small">Sem e-mail e sem senha. Escolha quem você quer ser:</p><div class="test-accounts">${testList}</div><details class="login-own" ${registering ? 'open' : ''}><summary>${registering ? 'Criar conta com e-mail (opcional)' : 'Entrar com e-mail e senha (opcional)'}</summary>${ownForm}</details></div></div></section>`;
  }

  function renderServices() {
    if (!activeRole() && state.mode !== 'sandbox') {
      const entries = Object.entries(roleInfo).map(([id,r]) => `<button class="service-list-item" data-action="login:${id}"><span class="service-list-icon">${glyph(id==='guardian'?'shield':id==='owner'?'owner':'user')}</span><span class="service-list-copy"><strong>${esc(r.label)}</strong><small>${esc(r.description)}</small></span><span class="service-list-arrow">›</span></button>`).join('');
      return shell('Serviços disponíveis','Escolha seu perfil para acessar os serviços do portal. Há contas de teste prontas, sem cadastro.',`<div class="card"><div class="service-list">${entries}<button class="service-list-item" data-action="login:citizen:reportDeath"><span class="service-list-icon">${glyph('file')}</span><span class="service-list-copy"><strong>Comunicar falecimento</strong><small>Inicie um comunicado e acompanhe seu protocolo.</small></span><span class="service-list-arrow">›</span></button><button class="service-list-item" data-action="startDemo"><span class="service-list-icon">${glyph('play')}</span><span class="service-list-copy"><strong>Experimentar a demonstração</strong><small>Sem cadastro: as três jornadas, passo a passo.</small></span><span class="service-list-arrow">›</span></button></div></div>`,'services');
    }
    const content = serviceGroups.map(group => ({...group, items: group.items.filter(([id]) => visibleService(id) || (id === 'demo' && state.mode === 'sandbox'))})).filter(group => group.items.length).map(group => `<div class="service-category"><h2>${esc(group.title)}</h2><div class="service-list">${group.items.map(([id,title,desc]) => `<button class="service-list-item" data-page="${id}"><span class="service-list-icon">${iconFor(id)}</span><span class="service-list-copy"><strong>${esc(title)}</strong><small>${esc(desc)}</small></span><span class="service-list-arrow">›</span></button>`).join('')}</div></div>`).join('');
    return shell(activeRole() ? 'Olá, ' + cleanName(personName(state.persona)) : 'Serviços disponíveis', activeRole() ? 'Seu perfil: ' + activeRole().label + '. Selecione um dos seus serviços.' : 'Encontre o serviço desejado e acompanhe cada etapa em um só lugar.', `<div class="card">${content}</div>`, 'services');
  }

  function renderFaq() {
    if (state.mode !== 'sandbox') {
      const questions = [
        ['Quanto tempo leva o processo?','Depende das regras aplicáveis. Nas regras fictícias desta demonstração, a contestação dura 15 dias em Aurora, 30 em Bruma e 45 em Cora; a busca ativa começa depois de 7 dias sem resposta ao aviso. As demais etapas dependem de quem precisa agir (guardiões, beneficiário, analista). Pendências e disputas prolongam o processo.'],
        ['Como é confirmado o falecimento?','O atestado e os documentos exigidos são conferidos. Dois de três guardiões distintos (três de três em Cora) precisam confirmar; quem comunicou não pode confirmar o próprio evento. Se um guardião discordar, a revisão humana passa a ser obrigatória.'],
        ['Como funciona a contestação?','Aurora prevê 15 dias e Bruma 30 dias nas regras deste ambiente. O motor combina as regras e aplica a mais exigente; uma contestação pode suspender o quinhão ou o caso inteiro. Quem decide é uma pessoa da equipe, citando um documento externo.'],
        ['E se o beneficiário for menor de idade?','Deve ser indicado um representante legal maior de idade. A análise exige comprovação do vínculo e da representação; o menor recebe em conta de custódia até a maioridade.'],
        ['O patrimônio é transferido automaticamente?','Não. Inatividade apenas gera alerta de prova de vida. Transferência exige identidade, documentos, confirmações, parecer, prazo e autorização de execução.'],
        ['O que acontece se ninguém responder?','Após sete dias sem resposta ao aviso, o assessor inicia a busca ativa por outros canais.'],
        ['Como meus dados são protegidos?','O processo registra ações e versões numa trilha auditável, sem dados pessoais. Não envie dados reais neste ambiente de teste. O registro não substitui decisões legais nem a revisão humana.']
      ];
      return shell('Ajuda e perguntas frequentes','Entenda os prazos, requisitos e medidas de segurança.', '<div class="card">'+questions.map(([q,a],i)=>'<details class="faq-item" '+(i===0?'open':'')+'><summary>'+esc(q)+'</summary><p>'+esc(a)+'</p></details>').join('')+'</div>','faq','Central de ajuda');
    }
    const content = `<div class="card"><details class="faq-item" open><summary>Este é um cartório real?</summary><p>Não. Este é um protótipo educacional. Pessoas, documentos, jurisdições e valores são fictícios. Nenhum serviço real de registro, inventário ou transferência é prestado aqui.</p></details><details class="faq-item"><summary>O que é uma sandbox?</summary><p>É uma cópia isolada de demonstração com dados de exemplo. Cada visitante recebe uma sandbox própria, que expira em 24 horas.</p></details><details class="faq-item"><summary>Por que o seletor “Você está vendo como” tem tanta gente?</summary><p>Na demonstração você pode ver o sistema pelos olhos de cada pessoa da história: titulares, beneficiários, guardiões, investidores e a equipe. O seletor separa as famílias Almeida e Moretti, os investidores e a equipe.</p></details><details class="faq-item"><summary>Por que preciso de um código de acesso?</summary><p>O código simula uma forma de localizar o caso sem expor informações patrimoniais em mensagens. A mensagem de demonstração não informa valores ou detalhes da sucessão.</p></details><details class="faq-item"><summary>O que acontece quando um falecimento é comunicado?</summary><p>O comunicado abre um caso, mas não transfere cotas. O evento precisa das confirmações previstas, seguido das etapas de identidade, documentos, análise, prazo de contestação e execução.</p></details><details class="faq-item"><summary>Uma assinatura válida significa que tenho direito ao quinhão?</summary><p>Não. A assinatura demonstra a autenticidade do documento dentro da simulação. O direito ao quinhão depende das demais verificações e regras aplicáveis no cenário fictício.</p></details><details class="faq-item"><summary>O sistema transfere algo quando o titular fica inativo?</summary><p>Não. A inatividade gera um pedido de prova de vida. Ela nunca transfere patrimônio automaticamente.</p></details><details class="faq-item"><summary>Como funciona a auditoria?</summary><p>Cada evento é registrado em uma trilha encadeada por hash. A tela de auditoria recalcula a cadeia e confere invariantes do sistema.</p></details></div>`;
    return shell('Ajuda e perguntas frequentes', 'Informações importantes para utilizar o ambiente de demonstração.', content, 'faq', 'Central de ajuda');
  }

  async function renderReportDeath() {
    const titulares = state.personas.filter(p => OWNERS.includes(p.chave) && (state.mode === 'sandbox' || reportSourcesFor(p.chave).includes(state.persona)));
    if (!titulares.length) return shell('Comunicar falecimento', 'Não há documento de evento disponível para este perfil.', '<div class="card"><p>O comunicante precisa ter acesso à documentação do evento. Entre em contato com o atendimento se necessário.</p>'+button('Voltar aos serviços','services','outline')+'</div>', 'reportDeath');
    const selectedTitular = titulares.some(p => p.chave === state.reportDeathDraft?.titular) ? state.reportDeathDraft.titular : (titulares[0]?.chave || 'antonio');
    const reporterChoices = reportSourcesFor(selectedTitular).filter(k => state.mode === 'sandbox' || k === state.persona);
    const selectedReporter = reporterChoices.includes(state.reportDeathDraft?.reporter)
      ? state.reportDeathDraft.reporter
      : (reporterChoices.includes(state.persona) ? state.persona : reporterChoices[0]);
    const docs = selectedReporter ? await api('/demo/documentos', { headers: { 'X-Persona': selectedReporter } }) : [];
    const eventDocs = docs.filter(doc => doc.sobre === selectedTitular && ['atestado_obito','certidao_registro_apostilada','declaracao_testemunhas'].includes(doc.tipo));
    state.docs = eventDocs;
    state.reportDeathDraft = { titular: selectedTitular, reporter: selectedReporter || '' };
    const docLabel = d => `${rotulo('documentos', d.tipo)} · emitido em ${issuerPlace(d.emissor)}`;
    const docOptions = eventDocs.length
      ? eventDocs.map((d, i) => ({d,i})).filter(x => x.d.tipo === 'atestado_obito').map(({d,i}) => `<option value="${i}" ${i === 0 ? 'selected' : ''}>${esc(docLabel(d))}${d.assinatura_confere ? '' : ' · assinatura inválida'}</option>`).join('')
      : '<option value="">Nenhum documento disponível para este titular</option>';
    const extraEventDocs = eventDocs.map((d, i) => ({ d, i })).filter(x => x.d.tipo !== 'atestado_obito').map(x => `<label><input type="checkbox" name="eventExtraDocs" value="${x.i}" ${x.d.tipo === 'certidao_registro_apostilada' ? 'checked' : ''}> ${esc(docLabel(x.d))}${x.d.assinatura_confere ? '' : ' (assinatura inválida)'}</label>`).join('');
    const titularJur = selectedTitular === 'giulia' ? 'B' : 'A';
    const formCard = `<div class="card"><div class="card-head"><div><h2>Dados do evento</h2><p>Preencha os dados para criar um protocolo.</p></div></div>
      <form data-form="reportDeath"><div class="form-grid"><div class="field"><label for="deceased">Titular relacionado ao evento</label><select id="deceased" name="titular">${titulares.map(p => `<option value="${p.chave}" ${p.chave === selectedTitular ? 'selected' : ''}>${esc(p.nome)}</option>`).join('')}</select><small>Selecione o titular a quem o comunicado se refere.</small></div><div class="field"><label for="deathJur">Jurisdição do registro do óbito</label><select id="deathJur" name="jurisdicao_obito">${['A','B','C'].map(j => `<option value="${j}" ${j === titularJur ? 'selected' : ''}>${esc(rotulo('jurisdicoes', j))}</option>`).join('')}</select><small>Onde o óbito foi registrado.</small></div>
      <div class="field full"><label for="eventReporter">Quem está enviando os documentos</label><select id="eventReporter" name="eventReporter">${reporterChoices.map(chave => `<option value="${chave}" ${chave === selectedReporter ? 'selected' : ''}>${esc(cleanName(personName(chave)))}</option>`).join('')}</select><small>Usamos os documentos fictícios desta pessoa para preencher o comunicado.</small></div>
      <div class="field full"><label for="eventDoc">Documento principal do evento</label><select id="eventDoc" name="documentIndex" ${eventDocs.length ? '' : 'disabled'}>${docOptions}</select><small>A validade da assinatura será conferida pela API.</small></div>
      <div class="field full"><span class="field-label">Documentos complementares</span><div class="checkbox-row">${extraEventDocs || '<span class="muted small">Não há documentos complementares disponíveis para esta combinação.</span>'}</div><small>Bruma pede também a certidão de registro apostilada.</small></div>
      <div class="field full"><span class="field-label">Informações de segurança</span><label class="checkbox-row"><input type="checkbox" name="confirmFiction" required> Confirmo que os documentos selecionados correspondem ao evento informado e que não estou inserindo dados reais neste ambiente de teste.</label></div></div>
      <div class="form-actions"><button class="button button-dark" type="submit" ${eventDocs.length ? '' : 'disabled'}>Enviar comunicado</button></div></form></div>`;
    const afterSteps = [['file','Protocolo na hora','O caso é aberto com os documentos enviados.'],['shield','Guardiões confirmam','2 de 3 em Aurora e Bruma; 3 de 3 em Cora. Quem comunica não confirma.'],['mail','Beneficiários são avisados','Com discrição: a mensagem não revela valores.'],['search','Verificação e parecer','Identidade, documentos e, quando a regra exige, revisão humana.']];
    const content = cols(formCard, `<div class="notice warning"><span class="notice-icon">!</span><div><strong>Nada é transferido agora.</strong> O comunicado só abre o caso.</div></div><div class="card"><h2>O que acontece depois</h2><ol class="steps-mini">${afterSteps.map(([ic,t,d])=>`<li><span class="nav-ico">${glyph(ic)}</span><div><strong>${t}</strong><small>${d}</small></div></li>`).join('')}</ol></div>
      ${state.caseId ? `<div class="card"><div class="flex-between"><div><h2>Último protocolo</h2><p class="muted small">Registrado nesta sessão.</p></div>${badge(`Caso #${state.caseId}`, 'success')}</div>${button('Acompanhar protocolo', 'protocol', 'outline')}</div>` : ''}`, 'sticky');
    return shell('Comunicar um falecimento', 'Envie um comunicado e receba um protocolo para acompanhar as próximas etapas.', content, 'reportDeath');
  }
  // "registro-civil-B" -> "Bruma": o emissor fictício termina com a jurisdição.
  const issuerPlace = emissor => { const m = String(emissor || '').match(/-([A-C])$/); return m ? jurName(m[1]) : 'jurisdição fictícia'; };

  const todayIso = () => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')}`; };
  const NOME_COMPLETO = /^[\p{L}]+(?:[ '’.-][\p{L}]+)*\.?$/u;
  function validatePublicContact(nome, data) {
    const n = String(nome || '').trim().replace(/\s+/g, ' ');
    if (n.length < 5 || n.split(' ').length < 2 || !NOME_COMPLETO.test(n)) return ['nome', 'Informe o nome completo, só com letras (por exemplo, Maria da Silva).'];
    const m = String(data || '').match(/^(\d{4})-(\d{2})-(\d{2})$/);
    if (!m || data < '1900-01-01' || data > todayIso()) return ['data_nascimento', `Informe uma data de nascimento entre 01/01/1900 e hoje.`];
    return null;
  }
  async function renderPublicBeneficiary() {
    const content = `<div class="card"><p class="card-subtitle">Se alguém indicou você em uma instrução de sucessão, o contato acontece pelos canais cadastrados por essa pessoa.</p><div class="notice"><span class="notice-icon">ⓘ</span><div>Não use dados pessoais reais: esta consulta é simulada, não armazena os dados e não envia mensagens. Em um serviço real, o contato usaria os canais do titular. Nunca confirme patrimônio a desconhecidos.</div></div><form data-form="publicBeneficiary" class="mt-20" novalidate><div class="form-grid"><div class="field full"><label for="publicName">Nome completo</label><input id="publicName" name="nome" type="text" required minlength="5" maxlength="180" autocomplete="name" placeholder="Digite seu nome completo" aria-describedby="publicNameHelp"><small id="publicNameHelp">Nome e sobrenome, só com letras.</small></div><div class="field"><label for="publicDob">Data de nascimento</label><input id="publicDob" name="data_nascimento" type="date" required min="1900-01-01" max="${todayIso()}" autocomplete="bday"></div></div><p class="form-error" id="publicError" role="alert" hidden></p><div class="form-actions"><button class="button button-dark" type="submit">Enviar contato</button></div></form></div><div class="card"><h2>Já recebeu um código?</h2><p class="muted small">Acesse o portal com o código enviado pelo titular pelos canais cadastrados.</p>${button('Acessar com código', 'access', 'outline')}</div>`;
    return shell('Acho que sou beneficiário', 'Simule a solicitação usando apenas dados fictícios. A resposta será sempre a mesma, por segurança.', content, 'publicBeneficiary');
  }

  function messageCodeButton(m) {
    const code=String(m.corpo||'').match(/\b[0-9A-F]{2}-?[0-9A-F]{4}\b/i)?.[0];
    return code?button('Usar código da mensagem','useCode:'+code.toUpperCase(),'outline'):'';
  }
  async function renderAccess() {
    let messages = [];
    try { messages = await api('/caixa-de-entrada'); } catch (e) { if (e.status !== 403) throw e; }
    const cards = messages.length ? messages.map(m => `<article class="message-card"><div class="message-top"><strong>${esc(rotulo('canais', m.canal))} · ${esc(m.assunto || 'Mensagem recebida')}</strong><time>${fmtDate(m.instante)}</time></div><div class="message-body">${esc(m.corpo)}</div>${messageCodeButton(m)}</article>`).join('') : `<div class="empty-state"><div class="empty-icon">${glyph('mail')}</div><p class="empty-title">Nenhuma mensagem nesta caixa</p><p>${state.mode==='sandbox'?'Troque para Sofia ou Marco depois que os guardiões confirmarem o evento (ou use “Comece aqui”).':'Você receberá uma comunicação quando houver uma atualização relacionada ao seu perfil.'}</p>${button('Ver a demonstração guiada', 'demo', 'outline')}</div>`;
    const codeCard = `<div class="card code-card"><p class="section-label">Passo 1 de 2</p><h2>Digite o código da mensagem</h2><p class="muted small">Chegou por e-mail, SMS ou WhatsApp. Depois dele, você confirma a identidade.</p><form data-form="access"><div class="field"><label for="accessCode">Código de acesso</label><input id="accessCode" name="codigo" class="code-box" type="text" required minlength="6" maxlength="7" pattern="[0-9A-Fa-f]{2}-?[0-9A-Fa-f]{4}" placeholder="6C-E8BE" autocomplete="one-time-code" aria-describedby="accessHelp"></div><p class="help-text mt-12" id="accessHelp">Seis letras e números, com ou sem hífen (ex.: 6C-E8BE). ${state.mode==='sandbox'?'O código é fictício.':'Não o compartilhe.'}</p><div class="form-actions"><button type="submit" class="button button-dark" style="width:100%">Entrar no caso</button></div></form></div>`;
    const content = cols(codeCard, `<div class="card"><div class="card-head"><div><h2>Mensagens recebidas</h2><p>Use o botão da mensagem para preencher o código.</p></div>${badge(`${messages.length} ${messages.length === 1 ? 'mensagem' : 'mensagens'}`, 'info')}</div>${cards}</div>`, 'even');
    return shell('Acessar com código', 'Use o código recebido para entrar em seu caso com segurança.', content, 'access');
  }

  async function renderInbox() {
    const messages = await api('/caixa-de-entrada');
    const content = `<div class="card"><div class="card-head"><div><h2>Mensagens recebidas</h2><p>Para ${esc(cleanName(personName(state.persona)))}</p></div>${badge(`${messages.length} ${messages.length === 1 ? 'mensagem' : 'mensagens'}`, 'info')}</div>${messages.length ? messages.map(m => `<article class="message-card"><div class="message-top"><strong>${esc(rotulo('canais', m.canal))}</strong><time>${fmtDate(m.instante)}</time></div><div class="message-body"><strong>${esc(m.assunto || 'Comunicação Cartório Digital')}</strong><p>${esc(m.corpo)}</p></div>${messageCodeButton(m)}</article>`).join('') : emptyState('Sua caixa está vazia', 'Ainda não há comunicações destinadas a este perfil nesta sandbox.', 'access', 'Tenho um código', 'mail')}</div>`;
    return shell('Caixa de entrada', 'As mensagens nunca mostram valores nem o nome do titular: isso só aparece depois da verificação de identidade.', cols(content, `<div class="card"><p class="section-label">Recebeu um código?</p><h2>Entre no seu caso</h2><p class="muted small">O código abre o caso; a identidade libera os detalhes.</p>${button(glyph('key') + ' Usar código de acesso', 'access', 'dark', 'style="width:100%"')}</div>`, 'sticky'), 'inbox');
  }

  const shareTitle = q => q.titular ? `Sucessão de ${q.titular}` : 'Uma sucessão em seu nome';
  async function renderMyShares() {
    const items = await api('/meus-quinhoes');
    if (!items.length) return shell('Meus quinhões', 'Acompanhe seu processo, documentos e próximas etapas.', `<div class="card">${emptyState('Nenhum quinhão localizado', 'Use o código recebido por mensagem para acessar seu caso. O portal não revela informações antes da confirmação de identidade.', 'access', 'Acessar com código', 'key')}</div>`, 'myShares');
    const cards = await Promise.all(items.map(async item => {
      let q = null; try { q = await api(`/quinhoes/${item.id}`); } catch (e) { return `<div class="card"><h2>Quinhão ${item.id}</h2><p>${esc(e.message)}</p></div>`; }
      const actions = q.identidade_verificada ? button('Ver detalhes do quinhão', `openQuinhao:${q.id}`, 'dark') : button('Continuar verificação', `openQuinhao:${q.id}`, 'dark');
      return `<div class="card"><div class="card-head"><div><h2>${esc(shareTitle(q))}</h2><p>Protocolo ${esc(q.protocolo || '—')}${q.titular ? '' : ' · o nome do titular aparece depois da verificação de identidade'}</p></div>${badge(est('quinhao', q.estado), 'warning')}</div>${q.identidade_verificada ? `<div class="kpis mb-12"><div class="kpi"><span>Valor bruto</span><strong>${fmtUsd(q.valor_usd)}</strong></div><div class="kpi"><span>Cotas</span><strong>${fmtNum(q.cotas)}</strong></div></div>` : '<div class="data-row"><span>Identidade</span><strong>Pendente</strong></div>'}<div class="data-row"><span>Beneficiário</span><strong>${esc(cleanName(personName(q.beneficiario)))}${q.representante ? ` · representado por ${esc(cleanName(personName(q.representante)))}` : ''}</strong></div><div class="form-actions">${actions}</div></div>`;
    }));
    const howSteps = [['key','Código da mensagem','Abre o caso, sem revelar valores.'],['user','Identidade','Documento e verificação facial simulada.'],['search','Parecer','O motor confere cada exigência; às vezes uma analista revisa.'],['arrow','Sua escolha','Só entre as opções que a regra permite.'],['shield','Execução','Depois do prazo de contestação, com tudo cumprido.']];
    const how = `<div class="card"><h2>Como funciona</h2><ol class="steps-mini">${howSteps.map(([ic,t,d])=>`<li><span class="nav-ico">${glyph(ic)}</span><div><strong>${t}</strong><small>${d}</small></div></li>`).join('')}</ol></div>`;
    return shell('Meus quinhões', 'Cada quinhão é a parte de uma sucessão que cabe a você.', cards.length === 1 ? cols(cards[0], how) : grid(cards, 2, 'stretch'), 'myShares');
  }

  // Linha do tempo do quinhão: rótulos das ações; tentativas recusadas aparecem explicadas.
  function shareTimeline(q) {
    if (!q.linha_do_tempo?.length) return `<div class="timeline"><div class="timeline-item current"><span class="timeline-node"></span><div><strong>${esc(est('quinhao', q.estado))}</strong><small>Estado atual do quinhão</small></div></div></div>`;
    let executado = false;
    const items = q.linha_do_tempo.map((t, i) => {
      const recusa = String(t.acao).startsWith('recusado:');
      const resto = recusa ? String(t.acao).slice(9) : '';
      let nota = '';
      if (recusa) nota = resto === 'executar' ? (executado ? 'Proteção contra execução duplicada: nada foi executado de novo.' : 'Bloqueado: ainda faltavam condições (por exemplo, o prazo de contestação).') : 'A tentativa ficou registrada e nada mudou.';
      if (t.acao === 'executar') executado = true;
      const mov = t.de && t.para ? `${esc(est('quinhao', t.de))} → ${esc(est('quinhao', t.para))} · ` : t.para ? `${esc(est('quinhao', t.para))} · ` : '';
      return `<div class="timeline-item ${recusa ? 'refused' : i === q.linha_do_tempo.length - 1 ? 'current' : 'done'}"><span class="timeline-node"></span><div><strong>${esc(rotulo('acoes', t.acao))}</strong><small>${mov}${fmtDate(t.instante)}</small>${nota ? `<small class="timeline-note">${esc(nota)}</small>` : ''}</div></div>`;
    });
    return `<div class="timeline">${items.join('')}</div>`;
  }

  async function renderQuinhao(id) {
    const q = await api(`/quinhoes/${id}`);
    state.selectedQuinhao = q;
    const prazo = q.prazo_fim ? fmtDate(q.prazo_fim) : 'Começa quando o parecer aprovar';
    const details = q.identidade_verificada ? `<div class="kpis"><div class="kpi accent"><span>Valor bruto demonstrativo</span><strong>${fmtUsd(q.valor_usd)}</strong><small>${fmtNum(q.cotas)} cotas</small></div><div class="kpi"><span>Participação</span><strong>${fmtNum(q.percentual)}%</strong></div><div class="kpi"><span>Etapa atual</span><strong>${esc(est('quinhao', q.estado))}</strong></div><div class="kpi"><span>Fim do prazo de contestação</span><strong>${esc(prazo)}</strong></div></div>` : '';
    let identityPanel = '';
    if (!q.identidade_verificada) identityPanel = await renderIdentityForm(id);
    else if (!['EXECUTADO','NEGADO','REVOGADO'].includes(q.estado)) {
      const docs = await api('/demo/documentos'); state.docs = docs;
      const missingTypes = (q.parecer?.itens || []).filter(item => item.status === 'faltando' && String(item.codigo || '').startsWith('doc:')).map(item => String(item.codigo).slice(4));
      const pendingDocs = docs.map((d,i) => ({d,i})).filter(x => missingTypes.includes(x.d.tipo) && x.d.assinatura_confere);
      identityPanel = pendingDocs.length ? `<div class="card"><div class="card-head"><div><h2>Documentos e pendências</h2><p>Envie somente os documentos que ainda estiverem pendentes.</p></div>${badge('Identidade verificada', 'success')}</div>${pendingDocs.length ? `<div class="service-list">${pendingDocs.map(x => `<div class="service-list-item"><span class="service-list-icon">${glyph('file')}</span><span class="service-list-copy"><strong>${esc(rotulo('documentos', x.d.tipo))}</strong><small>Emitido em ${esc(issuerPlace(x.d.emissor))} · assinatura válida</small></span>${button('Enviar', `sendDocument:${id}:${x.i}`, 'outline')}</div>`).join('')}</div>` : `<div class="notice success"><span class="notice-icon">✓</span><div>Não há documentos pendentes nesta etapa. Aguarde a análise ou consulte seu parecer.</div></div>`}<p class="help-text mt-12">A autenticidade do documento não substitui a análise do direito ao quinhão.</p></div>` : '';
    }
    const statusKind = {cumprido:'success',faltando:'warning',aviso:'info',bloqueio:'danger',negado:'danger'};
    const parecer = q.parecer ? `<div class="card"><div class="card-head"><div><h2>Parecer do quinhão</h2><p>O que o motor de regras conferiu, item por item, e de qual regra vem cada exigência.</p></div>${badge(rotulo('resultados_parecer', q.parecer.resultado), q.parecer.resultado === 'APROVA' ? 'success' : 'warning')}</div>${q.parecer.explicacao ? `<p class="lead-small">${esc(q.parecer.explicacao)}</p>` : ''}${foldItems(q.parecer.itens || [], statusKind)}${q.instrucao_do_titular ? `<div class="notice mt-16"><span class="notice-icon">♡</span><div><strong>Recado do titular</strong><br>${esc(q.instrucao_do_titular)}</div></div>` : ''}</div>` : '';
    const open = !q.execucao && ['PRAZO_CONTESTACAO','PRONTO'].includes(q.estado);
    let selection = '';
    if (q.parecer?.resultado === 'APROVA' && open) {
      selection = q.saida_escolhida
        ? `<div class="card choice-done"><div class="card-head"><div><h2>Sua escolha: ${esc(rotulo('saidas', q.saida_escolhida))}</h2><p>${q.saida_escolhida === 'venda_secundario' ? 'O cartório pôs o seu quinhão à venda no mercado secundário. Aceite uma proposta abaixo; a venda só liquida quando o executor executar o quinhão, depois do prazo de contestação.' : 'A execução acontece depois do prazo de contestação, quando todas as condições estiverem cumpridas.'}</p></div>${badge('Escolha registrada', 'success')}</div>${button('Rever escolha', `loadSimulation:${id}`, 'outline')}</div>`
        : '';
    }
    const execution = q.execucao ? renderReceipt(q.execucao) : '';
    const myWallet = state.personas.find(p => p.chave === state.persona)?.carteira?.endereco;
    const offer = q.oferta_no_mercado && !q.execucao ? renderOffer(q.oferta_no_mercado, myWallet, true) : '';
    const pendingDocs = identityPanel.includes('sendDocument:');
    const ns = (kind, icon, title, text, action = '') => `<div class="next-step ${kind}"><span class="ns-icon">${glyph(icon)}</span><div><strong>${esc(title)}</strong><p>${esc(text)}</p></div>${action}</div>`;
    const offerOpen = q.oferta_no_mercado && !q.execucao;
    const propostas = (q.oferta_no_mercado?.propostas || []).filter(x => x.estado === 'PENDENTE').length;
    let nextStep;
    if (q.execucao) nextStep = ns('done', 'shield', 'Quinhão executado', 'Tudo cumprido: o recibo abaixo mostra o que você recebeu e a conta.');
    else if (!q.identidade_verificada) nextStep = ns('', 'key', 'Agora: confirme sua identidade', 'Envie o documento e a verificação facial simulada. Só depois disso aparecem o nome do titular e os valores.');
    else if (pendingDocs) nextStep = ns('', 'file', 'Agora: envie os documentos pendentes', 'O parecer só avança quando os documentos exigidos pelas regras forem recebidos.');
    else if (['EM_ANALISE','EM_REVISAO','EM_VERIFICACAO'].includes(q.estado)) nextStep = ns('wait', 'search', 'Aguarde: análise em andamento', q.estado === 'EM_REVISAO' ? 'Uma analista da equipe revisa o parecer antes de liberar a escolha.' : 'O motor de regras está conferindo seus documentos.');
    else if (['NEGADO','REVOGADO','CONTESTADO'].includes(q.estado)) nextStep = ns('wait', 'clock', est('quinhao', q.estado), q.estado === 'CONTESTADO' ? 'Uma contestação suspendeu o caso. Nada é executado até a analista decidir.' : 'Este quinhão não segue para execução.');
    else if (open && q.parecer?.resultado === 'APROVA' && !q.saida_escolhida) nextStep = ns('', 'arrow', 'Agora: escolha como receber', 'Compare as opções permitidas pelas regras do seu caso, com a conta de cada uma.', button('Comparar opções', `loadSimulation:${id}`, 'primary'));
    else if (offerOpen && propostas) nextStep = ns('', 'market', 'Agora: responda à proposta de compra', `Há ${propostas} ${propostas === 1 ? 'proposta' : 'propostas'} para o seu quinhão. A venda só liquida na execução.`);
    else if (q.saida_escolhida) nextStep = ns('wait', 'clock', 'Aguarde a execução', `Sua escolha: ${rotulo('saidas', q.saida_escolhida)}. O executor só age depois do prazo de contestação (${prazo}).`);
    else nextStep = ns('wait', 'clock', est('quinhao', q.estado), 'Acompanhe o andamento ao lado.');
    const head = `<div class="share-head"><div><p class="section-label">Protocolo ${esc(q.protocolo || '—')} · quinhão ${esc(q.id)}</p><h2>${esc(shareTitle(q))}</h2>${q.titular ? '' : '<p class="muted small">O nome do titular aparece depois da verificação de identidade.</p>'}</div>${badge(est('quinhao', q.estado), q.execucao ? 'success' : 'info')}</div>`;
    const side = `<div class="card"><h2>Andamento</h2><div class="mt-16">${shareTimeline(q)}</div></div>${q.identidade_verificada&&q.comprovante?renderDossier(q):''}`;
    const content = `${nextStep}${details}${cols(`${identityPanel}${execution}${selection}${offer}${parecer}`, side)}<div class="form-actions">${button('Voltar para meus quinhões', 'myShares', 'outline')}</div>`;
    return shell(shareTitle(q), q.titular ? '' : 'O nome do titular aparece depois da verificação de identidade.', content, 'myShares', `Protocolo ${q.protocolo || '—'} · quinhão ${q.id}`);
  }

  function renderDossier(q){
    const d=q.comprovante||{}, p=q.parecer||{};
    const versions=Object.entries(p.versoes_regras||{}).map(([k,v])=>k+' · '+v).join(' / ')||'Ainda sem parecer';
    const rows=[['Protocolo',q.protocolo],['Quinhão',q.id],['Estado',est('quinhao',q.estado)],['Instrução congelada','v'+d.instrucao_versao],['Versões normativas',versions],['Gerado em',fmtDate(d.gerado_em)],['Hash da instrução',d.instrucao_hash],['Último evento do quinhão',d.ultimo_evento?'#'+d.ultimo_evento.seq:'—'],['Hash do evento',d.ultimo_evento?.hash]];
    return '<details class="card dossier"><summary>Comprovante do processo</summary><p class="muted small mt-12">Resumo demonstrativo, não é certidão, título de propriedade ou autorização jurídica. Os hashes identificam registros, não comprovam sozinhos a integridade da cadeia.</p><div class="data-list">'+rows.map(([k,v])=>'<div class="data-row"><span>'+k+'</span><strong class="hash">'+esc(/hash/i.test(k)&&v?shortHash(v):(v??'—'))+'</strong></div>').join('')+'</div>'+button('Imprimir / salvar em PDF','printDossier','outline')+'</details>';
  }
  async function renderIdentityForm(id) {
    const docs = await api('/demo/documentos'); state.docs = docs;
    const identityDocs = docs.map((d,i) => ({d,i})).filter(x => x.d.tipo === 'identidade');
    const otherDocs = docs.map((d,i) => ({d,i})).filter(x => x.d.tipo !== 'identidade');
    return `<div class="card"><div class="card-head"><div><h2>Confirme sua identidade</h2><p>Selecione o documento de identidade e conclua a verificação disponível neste ambiente de teste.</p></div>${badge('Em andamento', 'warning')}</div>
      <form data-form="identity" data-id="${id}"><div class="field"><label for="identityDoc">Documento de identidade</label><select id="identityDoc" name="identityIndex">${identityDocs.map(x => `<option value="${x.i}">${esc(rotulo('documentos', x.d.tipo))} · emitido em ${esc(issuerPlace(x.d.emissor))}</option>`).join('')}</select></div>
      <div class="field mt-16"><label for="facialScore">Semelhança facial simulada: <strong id="facialValue">0,95</strong></label><input id="facialScore" name="facialScore" type="range" min="0.5" max="1" step="0.01" value="0.95"><small>Use 0,80 para ver uma recusa por pontuação insuficiente. O valor não representa biometria real.</small></div>
      <div class="field mt-16"><span class="field-label">Documentos adicionais disponíveis</span><div class="checkbox-row">${otherDocs.map(x => `<label><input type="checkbox" name="otherDocs" value="${x.i}" ${(x.d.tipo==='vinculo'||(state.persona==='marco'&&x.d.tipo==='representante_legal')) ? 'checked' : ''}>${esc(rotulo('documentos', x.d.tipo))}</label>`).join('')}</div></div>
      <div class="form-actions"><button type="submit" class="button button-dark">Enviar identidade e documentos</button></div></form><p class="help-text mt-12">Uma assinatura válida confirma a autenticidade do documento, não a existência de direito à herança.</p></div>`;
  }

  async function renderSimulation(id) {
    const [q, sim] = await Promise.all([api(`/quinhoes/${id}`), api(`/quinhoes/${id}/simulacao`)]);
    const canChoose = q.parecer?.resultado === 'APROVA' && ['PRAZO_CONTESTACAO','PRONTO'].includes(q.estado) && !q.execucao;
    const optionList = Array.isArray(sim) ? sim : (sim.saidas || sim.opcoes || sim.saidas_permitidas || []);
    const rows = optionList.map(item => {
      const k = typeof item === 'string' ? item : item.saida || item.tipo || item.chave;
      const amount = typeof item === 'object' ? (item.valor_hoje_usd ?? item.liquido_usd ?? item.bruto_usd) : null;
      const explanation = typeof item === 'object' ? item.explicacao : 'Opção apresentada pelo motor de regras.';
      const recebe = typeof item === 'object' && item.recebe === 'cotas' ? 'em cotas, valor de hoje' : 'valor de referência';
      return `<label class="choice-option"><input type="radio" name="saida" value="${esc(k)}" ${k===q.saida_escolhida?'checked':''} ${canChoose?'required':'disabled'}><span><strong>${esc(rotulo('saidas', k))}</strong>${String(explanation||'').length > 200 ? `<small>${esc(String(explanation).split(/(?<=\.)\s/)[0])}</small><details class="fold-plain small-details"><summary>Ver a conta completa</summary><small>${esc(explanation)}</small></details>` : `<small>${esc(explanation)}</small>`}</span><span class="choice-price">${amount == null ? '' : fmtUsd(amount)}<small>${amount == null ? '' : recebe}</small></span></label>`;
    }).join('');
    const content = `<div class="card"><div class="card-head"><div><h2>Simulação de opções</h2><p>Compare as alternativas liberadas pelo motor para este quinhão.</p></div>${badge(`${optionList.length} ${optionList.length === 1 ? 'opção' : 'opções'}`, 'info')}</div><form data-form="choice" data-id="${id}"><div class="service-list">${rows || '<p class="muted">Nenhuma forma de recebimento permitida no estado atual.</p>'}</div><div class="form-actions"><button class="button button-dark" type="submit" ${!rows||!canChoose?'disabled':''}>${q.saida_escolhida?'Atualizar escolha':'Confirmar escolha'}</button>${button('Voltar ao quinhão', 'openQuinhao:' + id, 'outline')}</div></form><p class="help-text mt-12">${canChoose?(q.saida_escolhida?'A opção marcada é sua escolha registrada.':'Selecione explicitamente a forma de recebimento desejada.'):'A escolha não pode ser alterada nesta etapa.'} O resultado é demonstrativo. A escolha registrada não executa a transferência automaticamente.</p></div>`;
    const side = `<div class="card"><p class="section-label">Seu quinhão</p><div class="kpis"><div class="kpi accent"><span>Valor bruto</span><strong>${fmtUsd(q.valor_usd)}</strong><small>${fmtNum(q.cotas)} cotas</small></div></div><div class="data-list mt-12"><div class="data-row"><span>Etapa</span><strong>${esc(est('quinhao', q.estado))}</strong></div><div class="data-row"><span>Fim do prazo de contestação</span><strong>${esc(q.prazo_fim ? fmtDate(q.prazo_fim) : '—')}</strong></div></div><p class="help-text mt-12">Só aparecem as opções que as regras da sua jurisdição permitem. Nada é transferido ao escolher: o executor age depois do prazo.</p></div>`;
    return shell('O que fazer com suas cotas', shareTitle(q), cols(content, side, 'sticky'), 'myShares');
  }

  // Recibo da execução: o valor recebido em destaque, a conta em poucas linhas e o detalhe técnico recolhido.
  function renderReceipt(ex) {
    const d = ex.detalhes || {};
    const tipo = ex.tipo;
    const mov = d.movimento || {};
    let total, rows = [];
    if (tipo === 'venda_secundario') {
      total = `<span>Você recebeu</span><strong>${fmtUsd(d.liquido_usd)}</strong><small>em dólares de teste, na sua carteira</small>`;
      rows = [[`${fmtNum(d.cotas)} cotas × ${fmtUsd(d.preco_por_cota_usd)} por cota`, fmtUsd(d.bruto_venda_usd)], ['− Spread da estrutura', fmtUsd(d.spread_usd)], ['− Tarifa', fmtUsd(d.tarifa_usd)], ['= Valor líquido', `<strong>${fmtUsd(d.liquido_usd)}</strong>`, true], ['Cotação de tela', `${fmtUsd(d.cotacao_tela_usd)} por cota · deságio de ${fmtPct(d.desagio_percentual)}`], ['Comprador', d.comprador ? `Carteira aprovada ${copyChip(d.comprador)}` : '—', true]];
    } else if (tipo === 'resgate') {
      total = `<span>Você recebeu</span><strong>${fmtUsd(d.liquido_usd)}</strong><small>resgate em dólares de teste</small>`;
      rows = [[`${fmtNum(d.cotas)} cotas a ${fmtUsd(d.bruto_usd / Math.max(1, d.cotas))}`, fmtUsd(d.bruto_usd)], [`− Penalidade de saída antecipada (${fmtPct(d.penalidade_percentual)})`, fmtUsd(d.penalidade_usd)], ['− Tarifa', fmtUsd(d.tarifa_usd)], ['= Valor líquido', `<strong>${fmtUsd(d.liquido_usd)}</strong>`, true]];
      if (mov.recebedor) rows.push(['Carteira que recebeu', copyChip(mov.recebedor), true]);
    } else {
      total = `<span>${tipo === 'custodia_menor' ? 'Cotas na conta de custódia' : 'Você recebeu'}</span><strong>${fmtNum(d.cotas)} cotas</strong><small>valem ${fmtUsd(d.bruto_usd)} hoje</small>`;
      rows = [['Tarifa', fmtUsd(d.tarifa_usd)], ['Carência herdada', `${fmtNum(d.carencia_restante_meses)} meses`]];
      if (mov.para) rows.push(['Carteira de destino', copyChip(mov.para), true]);
    }
    rows.push(['Data', fmtDate(ex.instante)]);
    const technical = Object.fromEntries(Object.entries(d).filter(([k]) => k !== 'explicacao'));
    return `<div class="card receipt"><div class="card-head"><div><h2>Resultado da execução</h2><p>${esc(rotulo('saidas', tipo))}</p></div>${badge('Executado', 'success')}</div><div class="receipt-total">${total}</div><div class="data-list">${rows.map(([k, v, html]) => `<div class="data-row"><span>${esc(k)}</span><strong>${html ? v : esc(v)}</strong></div>`).join('')}</div>${d.explicacao ? `<p class="help-text mt-12">${esc(d.explicacao)}</p>` : ''}<details class="tech-details"><summary>Detalhe técnico completo</summary>${renderDetails(technical)}</details></div>`;
  }
  function detailValue(k, v) {
    if (typeof v === 'boolean') return esc(v ? 'Sim' : 'Não');
    if (isHashLike(v)) return copyChip(v);
    if (k === 'saida' || k === 'tipo') return esc(rotulo('saidas', v));
    if (k.endsWith('_usd') && typeof v === 'number') return esc(fmtUsd(v));
    if (k.endsWith('_percentual') && typeof v === 'number') return esc(fmtPct(v));
    if (typeof v === 'number') return esc(fmtNum(v));
    return esc(v);
  }
  function renderDetails(obj){
    return '<div class="data-list">'+Object.entries(obj||{}).map(([k,v])=>{
      if(v==null)return '';
      if(typeof v==='object')return '<details><summary>'+esc(rotulo('campos_execucao',k))+'</summary>'+renderDetails(v)+'</details>';
      return '<div class="data-row"><span>'+esc(rotulo('campos_execucao',k))+'</span><strong>'+detailValue(k,v)+'</strong></div>';
    }).join('')+'</div>';
  }

  async function renderOwner() {
    const data = await api('/titular/sucessao');
    const current = data.historico?.find(v => v.estado === 'VIGENTE');
    const indications = current?.indicacoes || [];
    const draft = indications.length ? indications : [{beneficiario:'',percentual:100}];
    const selectedGuards = current?.guardioes || [];
    state.beneficiaryRowId = 0;
    const versions = (data.historico || []).map(v => `<div class="data-row"><span>v${v.versao} · ${(v.indicacoes || []).map(i => `${esc(cleanName(personName(i.beneficiario)))} ${fmtNum(i.percentual)}%`).join(' · ')}${v.publicada_em ? `<small class="data-detail">Publicada em ${fmtDate(v.publicada_em)}</small>` : ''}</span>${badge(est('instrucao', v.estado), v.estado === 'VIGENTE' ? 'success' : 'muted')}</div>`).join('');
    // "Estou bem": a API diz quando pode (pode_provar_vida). Depois de uma execução, explica por que não.
    let alert = '';
    if (data.pode_provar_vida) {
      alert = `<div class="notice warning"><span class="notice-icon">!</span><div><strong>${data.caso_ativo?'Existe um caso sucessório aberto em seu nome':'Confirmação de rotina necessária'}</strong><br>${data.caso_ativo?'Protocolo '+esc(data.caso_ativo.protocolo||('#'+data.caso_ativo.id))+' · '+esc(est('caso', data.caso_ativo.estado))+'. Se você está vivo, registre a prova de vida: o caso é revogado e nada é transferido.':'A inatividade nunca transfere patrimônio. Confirme que está bem para encerrar o alerta.'}</div><div>${button('Estou bem — confirmar', 'proofOfLife', 'dark')}</div></div>`;
    } else if (data.caso_ativo) {
      alert = `<div class="notice"><span class="notice-icon">ⓘ</span><div><strong>Caso sucessório em andamento</strong><br>Protocolo ${esc(data.caso_ativo.protocolo||('#'+data.caso_ativo.id))} · ${esc(est('caso', data.caso_ativo.estado))}. Um quinhão deste caso já foi executado, então a prova de vida pelo portal não está mais disponível: desfazer exige um processo com a equipe da estrutura.</div></div>`;
    }
    const me = personaInfo(state.persona);
    const sameFamily = p => !me.familia || personaInfo(p.chave).familia === me.familia;
    const candidates = state.personas.filter(p => p.tipo === 'cliente' && p.chave !== state.persona && !OWNERS.includes(p.chave) && (sameFamily(p) || selectedGuards.includes(p.chave)));
    const frozen = data.instrucao_congelada;
    const creating = !current;
    const guardOptions = candidates.filter(p => p.idade >= 18).map(p => `<label class="guard-option"><input type="checkbox" name="guardioes" value="${esc(p.chave)}" ${selectedGuards.includes(p.chave)?'checked':''}><span><strong>${esc(cleanName(p.nome))}</strong><small>${esc(shortRole(p.chave))}</small></span></label>`).join('');
    const kpiRow = `<div class="kpis"><div class="kpi accent"><span>Valor da posição</span><strong>${fmtUsd(data.posicao.valor_usd)}</strong><small>${fmtNum(data.posicao.cotas)} cotas</small></div><div class="kpi"><span>Instrução vigente</span><strong>${current ? 'Versão ' + current.versao : 'Nenhuma'}</strong></div><div class="kpi"><span>Beneficiários</span><strong>${indications.length}</strong></div><div class="kpi"><span>Guardiões</span><strong>${selectedGuards.length}</strong></div></div>`;
    const todayCard = `<div class="card"><div class="card-head"><div><h2>Sua sucessão hoje</h2><p>${current ? `Versão ${current.versao} · soma ${fmtNum(indications.reduce((a,i)=>a+Number(i.percentual),0))}%` : 'Você não tem uma instrução de sucessão vigente. Ninguém recebe nada por ela até você criar uma.'}</p></div>${badge(current ? est('instrucao', current.estado) : 'Sem sucessão', current ? 'success' : 'warning')}</div>${indications.map(i => `<div class="data-row"><span>${esc(cleanName(personName(i.beneficiario)))}${i.representante ? `<small class="representative-summary">Representante: ${esc(cleanName(personName(i.representante)))}</small>` : ''}</span><strong>${fmtNum(i.percentual)}%</strong></div>`).join('')}${current ? `<div class="data-row"><span>Guardiões</span><strong>${(current.guardioes || []).map(personName).map(cleanName).map(esc).join(', ')}</strong></div>` : ''}${current && !frozen ? `<div class="form-actions">${button('Cancelar sucessão', 'revokeInstruction', 'danger')}</div><p class="help-text">Cancelar revoga a instrução vigente. O histórico continua guardado e você pode criar outra quando quiser.</p>` : ''}</div>`;
    const histCard = `<div class="card"><div class="card-head"><div><h2>Histórico de versões</h2><p>As versões anteriores permanecem disponíveis para consulta.</p></div></div>${versions || '<p class="muted small">Nenhuma versão publicada.</p>'}</div>`;
    const formCard = `<div class="card" id="instructionCard"><div class="card-head"><div><h2>${creating ? 'Criar sucessão' : 'Alterar sucessão (nova versão)'}</h2><p>${creating ? 'Indique quem recebe e quanto, e escolha três pessoas de confiança para confirmar o evento.' : 'A versão atual continua no histórico; a nova passa a valer quando você salvar.'}</p></div></div>${frozen ? `<div class="notice warning"><span class="notice-icon">!</span><div><strong>Instrução congelada.</strong> Há um caso aberto: a versão vigente no evento é a que vale, e nenhuma alteração entra até o caso terminar.</div></div>` : ''}<form ${frozen ? 'hidden' : ''} data-form="newInstruction"><fieldset class="instruction-fields" ${frozen?'disabled':''}><legend class="form-step">1. Quem recebe</legend><div id="beneficiaryRows">${draft.map(item=>beneficiaryRow(item)).join('')}</div><button type="button" class="button button-outline mt-12" data-action="addBeneficiary">+ Adicionar beneficiário</button><div class="notice mt-16" id="percentNotice" role="status">Soma dos percentuais: ${fmtNum(draft.reduce((n,i)=>n+Number(i.percentual),0))}%.</div></fieldset>
      <fieldset class="instruction-fields mt-16" ${frozen?'disabled':''}><legend class="form-step">2. Pessoas de confiança (guardiões)</legend><p class="muted small">Escolha <strong>três</strong>. Elas confirmam o falecimento (2 de 3 bastam em Aurora e Bruma) e não podem ser beneficiárias. Aparecem só pessoas do seu círculo (${esc(familyName(me.familia))}).</p><div class="guard-grid" id="guardGrid">${guardOptions}</div><p class="help-text" id="guardCount" role="status"></p></fieldset>
      <fieldset class="instruction-fields mt-16" ${frozen?'disabled':''}><legend class="form-step">3. Observação desta versão (opcional)</legend><div class="field"><label for="instructionNote">Por que você está criando ou mudando a sucessão</label><input id="instructionNote" name="observacao" type="text" maxlength="500" value="${esc(current?.observacao || '')}" placeholder="Ex.: incluí meu filho Pedro"></div></fieldset>
      <div class="form-actions"><button class="button button-dark" type="submit" ${frozen?'disabled':''}>${creating ? 'Criar sucessão' : 'Salvar nova versão'}</button></div></form></div>`;
    const content = `${alert}${kpiRow}${cols(formCard, todayCard + histCard)}`;
    const ownerSwitch = state.mode === 'sandbox' ? `<div class="owner-switch" role="group" aria-label="Ver como titular">${OWNERS.map(k => `<button type="button" class="${state.persona === k ? 'selected' : ''}" aria-pressed="${state.persona === k}" data-action="ownerAs:${k}">${esc(cleanName(personName(k)))}</button>`).join('')}</div>` : '';
    return shell('Minha sucessão', `Olá, ${cleanName(personName(data.titular))}. Quem recebe, quanto, e quem confirma o evento.`, content, 'owner');
  }

  function beneficiaryOptions(selected, adultOnly = false) {
    const me = personaInfo(state.persona);
    // Só o círculo do titular (as famílias da história não se misturam); fora do sandbox, todos os clientes.
    const people = state.personas.filter(p=>p.tipo==='cliente' && p.chave!==state.persona && !OWNERS.includes(p.chave) && (!adultOnly || p.idade>=18) && (!me.familia || personaInfo(p.chave).familia===me.familia || p.chave===selected));
    return '<option value="">Selecione uma pessoa</option>'+people.map(p=>`<option value="${esc(p.chave)}" ${p.chave===selected?'selected':''}>${esc(cleanName(p.nome))}${!adultOnly && p.idade<18?' (menor de idade)':''}</option>`).join('');
  }
  function beneficiaryRow(item = {}) {
    const id = ++state.beneficiaryRowId;
    const minor = state.personas.find(p=>p.chave===item.beneficiario)?.idade < 18;
    const canais = item.canais || ['email','sms'];
    return `<div class="beneficiary-row" data-beneficiary-row><div class="beneficiary-row-head"><strong data-row-title>Beneficiário</strong><button type="button" class="button button-danger button-small" data-action="removeBeneficiary">Remover</button></div><div class="form-grid beneficiary-main"><div class="field"><label for="beneficiary-${id}">Nome</label><select id="beneficiary-${id}" name="beneficiary" required>${beneficiaryOptions(item.beneficiario)}</select></div><div class="field"><label for="percent-${id}">Percentual (%)</label><input id="percent-${id}" name="percent" type="number" min="0.01" max="100" step="0.01" inputmode="decimal" value="${esc(item.percentual ?? '')}" required></div><div class="field full" data-representative-field ${minor||item.representante?'':'hidden'}><label for="representative-${id}">Representante legal ${minor?'(obrigatório)':''}</label><select id="representative-${id}" name="representative" ${minor?'required':''}>${beneficiaryOptions(item.representante,true)}</select><small>Um adulto, diferente do beneficiário. A representação é comprovada no processo.</small></div></div><details class="beneficiary-extra" ${item.observacao && !item.beneficiario ? 'open' : ''}><summary>Recado e canais de aviso</summary><div class="form-grid"><div class="field full"><label for="note-${id}">Recado para esta pessoa (opcional)</label><textarea id="note-${id}" name="individualNote" maxlength="500" rows="2" placeholder="Só ela lê, e só depois de provar quem é.">${esc(item.observacao||'')}</textarea></div><div class="field full"><span class="field-label" id="channels-${id}">Por onde avisar</span><div class="checkbox-row" role="group" aria-labelledby="channels-${id}">${['email','sms','whatsapp'].map(c=>`<label><input type="checkbox" name="channel" value="${c}" ${canais.includes(c)?'checked':''}>${esc(rotulo('canais', c))}</label>`).join('')}</div></div></div></details></div>`;
  }
  function updateBeneficiaryRows() {
    const rows = $$('[data-beneficiary-row]');
    let points = 0;
    const chosen = [];
    rows.forEach((row, i)=>{
      const key = $('[name="beneficiary"]',row).value;
      if (key) chosen.push(key);
      const minor = state.personas.find(p=>p.chave===key)?.idade < 18;
      const field = $('[data-representative-field]',row), select = $('[name="representative"]',row);
      field.hidden = !minor && !select.value;
      select.required = minor;
      $('label',field).textContent = 'Representante legal'+(minor?' (obrigatório)':'');
      $('[data-action="removeBeneficiary"]',row).disabled = rows.length<=1;
      const title = $('[data-row-title]', row); if (title) title.textContent = `Beneficiário ${i + 1}`;
      points += Math.round(Number($('[name="percent"]',row).value||0)*100);
    });
    const notice = $('#percentNotice');
    if(notice) { notice.textContent='Soma dos percentuais: '+(points/100).toLocaleString('pt-BR')+'%. '+(points===10000?'Tudo certo.':'A soma precisa ser 100%.'); notice.classList.toggle('warning',points!==10000); }
    updateGuardians(chosen);
  }
  // Guardião não pode ser beneficiário e são exatamente três: a tela já impede o erro antes de enviar.
  function updateGuardians(chosen = $$('[name="beneficiary"]').map(s => s.value).filter(Boolean)) {
    const boxes = $$('#guardGrid input[name="guardioes"]');
    if (!boxes.length) return;
    boxes.forEach(b => { if (chosen.includes(b.value)) b.checked = false; });
    const marked = boxes.filter(b => b.checked).length;
    boxes.forEach(b => { const blocked = chosen.includes(b.value); b.disabled = blocked || (!b.checked && marked >= 3); b.closest('label')?.classList.toggle('is-disabled', b.disabled); b.title = blocked ? 'É beneficiário nesta versão' : ''; });
    const count = $('#guardCount'); if (count) count.textContent = `${marked} de 3 selecionados${marked === 3 ? ' — tudo certo.' : '.'}${chosen.length ? ' Beneficiários aparecem desativados.' : ''}`;
  }
  function validateIndications(indications, guards, people) {
    if (!indications.length) throw new Error('Indique ao menos um beneficiário.');
    const keys = indications.map(i=>i.beneficiario);
    if (keys.some(k=>!k) || new Set(keys).size!==keys.length) throw new Error('Escolha beneficiários diferentes.');
    if (indications.some(i=>!Number.isFinite(i.percentual)||i.percentual<=0||Math.abs(i.percentual*100-Math.round(i.percentual*100))>1e-6)||indications.reduce((n,i)=>n+Math.round(i.percentual*100),0)!==10000) throw new Error('Os percentuais positivos devem somar exatamente 100%.');
    if (guards.length!==3 || new Set(guards).size!==3) throw new Error('Selecione três guardiões distintos.');
    if (guards.some(g=>keys.includes(g))) throw new Error('Guardiões não podem ser beneficiários da mesma instrução.');
    if (guards.some(g=>people.find(p=>p.chave===g)?.idade<18)) throw new Error('Guardiões devem ser maiores de idade.');
    for(const i of indications) {
      const b=people.find(p=>p.chave===i.beneficiario), r=people.find(p=>p.chave===i.representante);
      if(b?.idade<18 && !i.representante) throw new Error('Indique um representante legal para '+b.nome+'.');
      if(i.representante && (!r || r.idade<18 || r.chave===i.beneficiario)) throw new Error('O representante precisa ser outra pessoa, maior de idade.');
      if(!i.canais.length) throw new Error('Selecione ao menos um canal para cada beneficiário.');
    }
    return indications;
  }

  async function renderCasePage(page) {
    const guardianView = page === 'guardian';
    const title = guardianView ? 'Confirmação de falecimento' : 'Acompanhar protocolo';
    const description = guardianView
      ? 'Consulte o evento e manifeste-se somente quando estiver autorizado.'
      : 'Consulte o andamento do comunicado, as pendências e as próximas etapas.';
    const all = await api('/meus-casos');
    const cases = guardianView ? all.filter(c => c.sou_guardiao || c.sou_comunicante) : all;
    if (!cases.length) return shell(title, description,
      '<div class="card">' + emptyState('Nenhum protocolo disponível neste perfil', state.mode==='sandbox'?'Alterne para o comunicante, um guardião da instrução congelada ou o assessor para acompanhar um caso existente.':'Você ainda não possui protocolos vinculados ao seu perfil. Acompanhe as atualizações pelo portal.', state.mode==='sandbox'?'demo':'services', state.mode==='sandbox'?'Ver a demonstração guiada':'Meus serviços', 'clock') + '</div>', page);
    const c = cases.find(item => item.id === state.caseId) || cases[0];
    state.caseId = c.id;
    saveState();
    const selector = cases.length > 1 ? '<div class="card"><div class="field"><label for="caseSelect">Protocolo</label><select id="caseSelect">' +
      cases.map(item => '<option value="' + item.id + '"' + (item.id === c.id ? ' selected' : '') + '>' + esc(item.protocolo + ' · ' + item.titular) + '</option>').join('') + '</select></div></div>' : '';
    const missing = c.documentos_evento_faltando || [];
    const progress = Math.min(100, c.confirmacoes.feitas / Math.max(1, c.confirmacoes.necessarias) * 100);
    const manifestation = c.sou_comunicante ? 'Comunicante — não pode confirmar' : !c.sou_guardiao ? 'Não é guardião' :
      ({ pendente: 'Pendente', confirmou: 'Confirmou', discordou: 'Discordou' }[c.minha_manifestacao] || 'Não disponível');
    const summary = '<div class="card"><div class="card-head"><div><h2>' + esc(c.protocolo + ' · ' + c.titular) + '</h2><p>Óbito registrado em ' + esc(rotulo('jurisdicoes', c.jurisdicao_obito)) + ' · instrução v' + esc(c.instrucao_congelada_versao) + ' (a vigente no evento)</p></div>' + badge(est('caso', c.estado), c.estado === 'COMUNICADO' ? 'warning' : 'info') + '</div>' +
      '<div class="data-row"><span>Confirmações</span><strong>' + c.confirmacoes.feitas + ' de ' + c.confirmacoes.necessarias + ' necessárias</strong></div>' +
      '<div class="data-row"><span>Discordâncias</span><strong>' + c.recusas.feitas + '</strong></div>' +
      '<div class="data-row"><span>Sua manifestação</span><strong>' + esc(manifestation) + '</strong></div>' +
      (c.prazo_contestacao?.ate_brasilia ? '<div class="data-row"><span>Prazo de contestação</span><strong>Até ' + esc(c.prazo_contestacao.ate_brasilia) + '</strong></div>' : '') +
      (Array.isArray(c.quinhoes) && c.quinhoes.length ? '<p class="section-label mt-16">Quinhões do caso</p>' + c.quinhoes.map(q => '<div class="data-row"><span>' + esc(cleanName(personName(q.beneficiario))) + (q.percentual != null ? ' · ' + fmtNum(q.percentual) + '%' : '') + '</span>' + badge(est('quinhao', q.estado), q.estado === 'EXECUTADO' ? 'success' : 'info') + '</div>').join('') : '') +
      '<div class="progress-track mt-12" role="progressbar" aria-label="Confirmações recebidas" aria-valuemin="0" aria-valuemax="100" aria-valuenow="' + Math.round(progress) + '"><span style="width:' + progress + '%"></span></div></div>';
    let documents = '<div class="card"><h2>Documentos do evento</h2>';
    if (missing.length) {
      documents += '<div class="notice warning mt-16"><div><strong>Documentação pendente</strong><br>Os guardiões só podem se manifestar após a aceitação de todos os documentos exigidos.</div></div><div class="data-list mt-12">' +
        missing.map(tipo => '<div class="data-row"><span>' + esc(rotulo('documentos', tipo)) + '</span>' + badge('Pendente', 'warning') + '</div>').join('') + '</div>';
      if (c.pode_enviar_documentos_evento) {
        const docs = await api('/demo/documentos');
        state.docs = docs.filter(d => d.sobre === c.titular_chave && missing.includes(d.tipo) && d.assinatura_confere);
        documents += state.docs.length ? '<div class="service-list mt-16">' + state.docs.map((d,i) =>
          '<div class="service-list-item"><span class="service-list-icon">' + glyph('file') + '</span><span class="service-list-copy"><strong>' + esc(rotulo('documentos', d.tipo)) + '</strong><small>Emitido em ' + esc(issuerPlace(d.emissor)) + (state.mode==='sandbox'?' · documento fictício com assinatura válida':' · assinatura conferida') + '</small></span>' + button('Enviar documento', 'completeEvent:' + c.id + ':' + i, 'dark') + '</div>').join('') + '</div>' :
          '<p class="help-text mt-16">Não há documentos válidos disponíveis para estas pendências. '+(state.mode==='sandbox'?'Consulte Carlos Lima (assessor) para verificar se possui o documento.':'Entre em contato com o atendimento para obter orientações.')+' O caso permanece bloqueado até a regularização.</p>';
        if (state.mode === 'sandbox' && state.persona !== 'carlos' && state.personas.some(p => p.chave === 'carlos')) documents += '<div class="form-actions">' + button('Acompanhar como Carlos (assessor)', 'caseAssessor', 'outline') + '</div>';
      } else documents += '<p class="help-text mt-12">Somente o comunicante ou um assessor pode complementar os documentos.</p>';
    } else documents += '<div class="notice success mt-16"><div><strong>Documentos exigidos aceitos.</strong><br>Nenhuma pendência documental do evento.</div></div>';
    documents += '</div>';
    let next = '';
    if (guardianView && c.pode_manifestar) {
      next = '<div class="card decision-card"><p class="section-label">Sua decisão</p><h2>O falecimento de ' + esc(cleanName(c.titular)) + ' aconteceu?</h2><p class="muted small">Você é guardião desta instrução. Cada guardião se manifesta uma única vez, e a ação fica registrada na trilha de auditoria.</p>' +
        button(glyph('shield') + ' Confirmo o falecimento', 'confirmEvent:' + c.id, 'dark', 'style="width:100%"') +
        '<details class="discord"><summary>Tenho dúvida: quero discordar</summary><form data-form="guardianRefusal" data-id="'+c.id+'" class="refusal-form"><div class="field"><label for="refusalReason">Motivo da discordância</label><textarea id="refusalReason" name="motivo" required maxlength="1000" rows="3" placeholder="Explique por que acredita que o titular está vivo."></textarea><small>Uma pessoa da equipe vai analisar. Nada é transferido enquanto isso.</small></div><button type="submit" class="button button-danger" style="width:100%">Registrar discordância</button></form></details></div>';
    } else {
      let message = c.sou_comunicante ? 'Você registrou este comunicado. Por segregação de funções, não pode confirmá-lo nem discordar dele como guardião.' :
        c.minha_manifestacao === 'confirmou' || c.minha_manifestacao === 'discordou' ? 'Sua manifestação já foi registrada. Não é possível repetir a ação.' :
        !c.sou_guardiao ? 'Só os guardiões escolhidos pelo titular confirmam o falecimento. Este perfil não é guardião desta instrução.' :
        c.estado === 'COMUNICADO' ? 'Aguarde a validação dos documentos para registrar sua manifestação.' :
        c.estado === 'AGUARDANDO_CONFIRMACOES' ? 'Acesse a área dos guardiões para registrar sua manifestação.' : 'Este caso não está mais na etapa de confirmação.';
      if (!guardianView && c.estado === 'AGUARDANDO_CONFIRMACOES' && !c.pode_manifestar) message += ' Aguarde as manifestações dos guardiões autorizados.';
      next = '<div class="card"><p class="section-label">Próxima etapa</p><p>' + esc(message) + '</p><div class="form-actions">' +
        (guardianView ? button('Acompanhar protocolo', 'protocol', 'outline') : c.pode_manifestar ? button('Registrar manifestação', 'guardian', 'dark') : '') +
        (state.mode === 'sandbox' ? button('Ver a demonstração guiada', 'demo', 'outline') : '') + '</div></div>';
    }
    return shell(title, description, cols(selector + summary + documents, next, 'sticky'), page);
  }

  async function renderGuardian() {
    return renderCasePage('guardian');
  }

  async function renderContest() {
    let c = null;
    const ownCases = await api('/meus-casos');
    const ownShares=await api('/meus-quinhoes').catch(e=>{if(e.status===403)return [];throw e;});
    const shares=await Promise.all(ownShares.map(item=>api('/quinhoes/'+item.id)));
    for(const q of shares){
      if(q.identidade_verificada&&q.caso_id&&!ownCases.some(c=>c.id===q.caso_id)){
        const linked=await api('/casos/'+q.caso_id).catch(e=>{if([403,404].includes(e.status))return null;throw e;});
        if(linked)ownCases.push(linked);
      }
    }
    if (state.caseId) {
      try { c = await api('/casos/' + state.caseId); }
      catch (e) { if (![403,404].includes(e.status)) throw e; }
    }
    if (!c && ownCases.length) c=ownCases[0];
    if (c) { state.caseId = c.id; saveState(); }
    const listed = '<div class="card"><h2>Casos vinculados</h2>'+ (ownCases.length?ownCases.map(item=>'<div class="data-row"><span>'+esc(item.protocolo)+' · '+esc(item.titular)+'<small class="data-detail">'+esc(est('caso', item.estado))+'</small></span>'+(item.id===c?.id?badge('Selecionado','info'):button('Consultar','selectContest:'+item.id,'outline'))+'</div>').join(''):'<p class="muted small">Nenhum protocolo vinculado a este perfil. Se você é parte de um caso, informe o número abaixo.</p>')+'</div>';
    const lookup = '<div class="card"><h2>Localizar outro caso</h2><p class="muted small">Informe o número do caso. O sistema verifica sua relação com ele.</p><form data-form="findContest"><div class="field"><label for="contestCase">Número do caso</label><input id="contestCase" name="caseId" type="number" min="1" step="1" required></div><div class="form-actions"><button type="submit" class="button button-dark">Consultar caso</button></div></form></div>';
    if (!c) return shell('Contestar um caso', 'Registre uma contestação e acompanhe o tratamento pela equipe responsável.', `<div class="card">${emptyState('Nenhum caso disponível', 'O caso aparecerá aqui depois que um evento for comunicado e você for parte dele.', 'reportDeath', 'Comunicar falecimento', 'flag')}</div>` + lookup, 'contest');
    const pz = c.prazo_contestacao || {};
    const prazo = pz.ate_brasilia ? `Até ${pz.ate_brasilia}` : pz.aberto ? 'O prazo de cada quinhão começa quando o parecer dele aprova.' : 'Fora do prazo de contestação.';
    const minhas = (c.contestacoes || []).filter(x => x.minha);
    const mine = minhas.length ? `<div class="card"><h2>${minhas.length > 1 ? 'Suas contestações' : 'Sua contestação'}</h2>${minhas.map(x => `<div class="data-row"><span>Contestação #${x.id} · registrada em ${fmtDate(x.aberta_em)}<small class="data-detail">${x.estado === 'ABERTA' ? 'Aguardando a decisão da analista. A regra de ' + esc(fontesText(c.contestacao_alcance?.fontes)) + ' suspende ' + (x.alcance === 'caso' ? 'o caso inteiro' : 'o quinhão contestado') + ' enquanto isso.' : 'Decidida: ' + esc(x.decisao === 'procedente' ? 'procedente' : 'improcedente') + (x.decidida_em ? ' em ' + fmtDate(x.decidida_em) : '') + '.'}</small></span>${badge(est('contestacao', x.estado), x.estado === 'ABERTA' ? 'warning' : 'success')}</div>`).join('')}</div>` : '';
    const alcance = c.contestacao_alcance?.valor === 'caso' ? 'o caso inteiro' : 'só o quinhão contestado';
    let formCard;
    if (c.pode_contestar) {
      formCard = `<div class="card"><h2>O que você contesta e por quê</h2><p class="muted small">Pela regra de ${esc(fontesText(c.contestacao_alcance?.fontes) || 'aplicável')}, uma contestação suspende <strong>${esc(alcance)}</strong> até a decisão.</p><form data-form="contest"><div class="field mt-12"><label for="contestReason">Motivo da contestação</label><textarea id="contestReason" name="motivo" required maxlength="1500" placeholder="Descreva, de forma objetiva, o motivo da contestação."></textarea></div><div class="form-actions"><button type="submit" class="button button-dark">Enviar contestação</button></div></form><p class="help-text mt-12">A decisão continua com quem tem autoridade para decidir. O sistema registra e aplica a regra.</p></div>`;
    } else {
      const why = !c.sou_parte ? 'Só partes interessadas (beneficiários de qualquer versão ou seus representantes) podem contestar.' : minhas.some(x => x.estado === 'ABERTA') ? 'Sua contestação está aberta; aguarde a decisão.' : c.estado !== 'EM_PARTILHA' ? `O caso está “${est('caso', c.estado)}” e não aceita contestação agora.` : 'O prazo de contestação terminou.';
      formCard = `<div class="card"><h2>Nova contestação</h2><div class="notice"><span class="notice-icon">ⓘ</span><div>${esc(why)}</div></div></div>`;
    }
    const head = `<div class="card"><div class="card-head"><div><h2>${esc(c.protocolo)} · ${esc(c.titular)}</h2><p>Versão aplicada: v${c.instrucao_congelada_versao} (a vigente no evento)</p></div>${badge(est('caso', c.estado), 'info')}</div><div class="data-row"><span>Prazo de contestação</span><strong>${esc(prazo)}</strong></div><div class="data-row"><span>Se houver contestação, fica suspenso</span><strong>${c.contestacao_alcance?.valor === 'caso' ? 'O caso inteiro' : 'Só o quinhão contestado'}</strong></div></div>`;
    const others = ownCases.length > 1 ? listed : '';
    return shell('Contestar um caso', 'Quem é parte do caso pode contestar dentro do prazo. Quem decide é uma analista, citando um documento externo.', cols(head + mine + formCard, others + `<details class="card"><summary>Localizar outro caso pelo número</summary>${lookup.replace('<div class="card"><h2>Localizar outro caso</h2>','<div class="mt-12">')}</details>`, 'sticky'), 'contest');
  }

  async function renderAssessor() {
    const rows = await api('/assessor/fila');
    const content = rows.length ? rows.map(row => `<div class="card"><div class="card-head"><div><h2>${esc(cleanName(personName(row.beneficiario)))} · ${esc(row.protocolo)}</h2><p>Falar com: ${esc(cleanName(row.falar_com.nome))}${row.falar_com.e_representante ? ' (representante legal)' : ''}</p></div>${badge(`${row.dias_sem_resposta ?? '—'} dias sem resposta`, 'warning')}</div><div class="cols inner"><div class="col-main"><div class="data-row"><span>E-mail</span><strong>${esc(row.falar_com.email||'—')}</strong></div><div class="data-row"><span>Telefone</span><strong>${esc(row.falar_com.telefone||'—')}</strong></div><div class="data-row"><span>Canais que o titular cadastrou</span><strong>${(row.canais_ja_usados || []).map(c => esc(rotulo('canais', c))).join(', ') || '—'}</strong></div><p class="section-label mt-16">Histórico de tentativas</p><div class="data-list">${(row.tentativas||[]).map(t=>`<div class="data-row"><span>${esc(rotulo('canais', t.canal))} · ${fmtDate(t.instante)}<small class="data-detail">${esc(t.nota||'')}</small></span><strong>${esc(rotulo('resultados_contato', t.resultado))}</strong></div>`).join('')||'<p class="muted small">Nenhuma tentativa registrada.</p>'}</div></div><aside class="col-side decision-box"><p class="section-label">Registrar contato</p><form data-form="contact" data-id="${row.quinhao_id}"><div class="form-grid one"><div class="field"><label for="canal-${row.quinhao_id}">Canal de contato</label><select id="canal-${row.quinhao_id}" name="canal">${['telefone','email','whatsapp','sms','presencial','carta'].map(c => `<option value="${c}">${esc(rotulo('canais', c))}</option>`).join('')}</select></div><div class="field"><label for="resultado-${row.quinhao_id}">Resultado</label><select id="resultado-${row.quinhao_id}" name="resultado">${['localizado','sem_resposta','dados_desatualizados'].map(c => `<option value="${c}">${esc(rotulo('resultados_contato', c))}</option>`).join('')}</select></div><div class="field full"><label for="nota-${row.quinhao_id}">Nota (opcional)</label><input id="nota-${row.quinhao_id}" name="nota" type="text" maxlength="500" placeholder="Registro interno, não incluído na trilha"></div></div><div class="decision-buttons"><button type="submit" class="button button-dark">Registrar contato</button></div></form></aside></div></div>`).join('') : `<div class="card">${emptyState('Nenhuma busca ativa pendente', 'A lista recebe beneficiários que não usaram o código depois de 7 dias.', '', '', 'search')}${button('Atualizar busca ativa', 'runActiveSearch', 'outline')}</div>`;
    return shell('Busca ativa', 'Beneficiários que não usaram o código em 7 dias. Cada tentativa de contato fica registrada.', content, 'assessor');
  }

  const statusKindItem = {cumprido:'success',faltando:'warning',aviso:'info',bloqueio:'danger'};
  function versionDiff(c) {
    const people = [...new Set(c.versoes.flatMap(v => v.indicacoes.map(i => i.beneficiario)))];
    const head = `<tr><th scope="col">Pessoa</th>${c.versoes.map(v => `<th scope="col">v${v.versao}${v.versao === c.versao_congelada ? ' <span class="pill info">vigente no evento</span>' : ''}</th>`).join('')}</tr>`;
    const rows = people.map(k => { const cells = c.versoes.map(v => { const i = v.indicacoes.find(x => x.beneficiario === k); return i ? `${fmtNum(i.percentual)}%${i.representante ? ` <small>(rep. ${esc(cleanName(personName(i.representante)))})</small>` : ''}` : '—'; }); const changed = new Set(cells).size > 1; return `<tr class="${changed ? 'changed' : ''}${k === c.autor ? ' author' : ''}"><th scope="row">${esc(cleanName(personName(k)))}${k === c.autor ? ' <small>(quem contesta)</small>' : ''}</th>${cells.map(x => `<td>${x}</td>`).join('')}</tr>`; }).join('');
    const guards = `<tr><th scope="row">Guardiões</th>${c.versoes.map(v => `<td>${v.guardioes.map(personName).map(cleanName).map(esc).join(', ')}</td>`).join('')}</tr>`;
    return `<div class="table-wrap mt-12" tabindex="0" role="region" aria-label="Comparação das versões da instrução"><table class="diff-table"><thead>${head}</thead><tbody>${rows}${guards}</tbody></table></div>`;
  }
  async function renderAnalyst() {
    const data = await api('/analista/fila');
    const reviews = (data.revisoes || []).map(item => `<div class="card"><div class="card-head"><div><h2>${esc(cleanName(personName(item.beneficiario)))} · ${esc(item.protocolo || 'quinhão #' + item.quinhao_id)}</h2><p>${item.titular ? 'Sucessão de ' + esc(item.titular) + ' · ' : ''}quinhão #${item.quinhao_id}${item.cotas ? ' · ' + fmtNum(item.cotas) + ' cotas (' + fmtNum(item.percentual) + '%)' : ''}${item.representante ? ' · representado por ' + esc(cleanName(personName(item.representante))) : ''}</p></div>${badge(rotulo('revisao', item.revisao), item.revisao === 'obrigatoria' ? 'warning' : 'info')}</div><p class="muted small">Por que há revisão: ${esc(fontesText(item.fontes) ? 'regra de ' + fontesText(item.fontes) : 'regra aplicável')}.</p><div class="cols inner"><div class="col-main">${item.parecer ? `<p class="section-label">O que o motor conferiu</p>${foldItems(item.parecer.itens || [], statusKindItem, false)}` : ''}${item.documentos?.length ? `<p class="section-label mt-16">Documentos recebidos</p><div class="data-list">${item.documentos.map(d => `<div class="data-row"><span>${esc(rotulo('documentos', d.tipo))}${d.placar_facial != null ? `<small class="data-detail">Semelhança facial simulada ${fmtDec(d.placar_facial)}</small>` : ''}</span><strong>${badge(d.assinatura_valida ? 'Assinatura válida' : 'Assinatura inválida', d.assinatura_valida ? 'success' : 'danger')}</strong></div>`).join('')}</div>` : ''}${item.tem_recado_do_titular ? '<p class="help-text mt-12">O titular deixou um recado para este beneficiário. É privado: só o beneficiário lê, depois de provar quem é.</p>' : ''}</div><aside class="col-side decision-box"><p class="section-label">Sua decisão</p><form data-form="review" data-id="${item.quinhao_id}"><div class="field"><label for="just-${item.quinhao_id}">Justificativa</label><textarea id="just-${item.quinhao_id}" name="justificativa" required maxlength="1500" rows="4" placeholder="Registre os pontos analisados."></textarea><small>Fica na trilha de auditoria com o seu nome.</small></div><div class="decision-buttons"><button type="submit" name="decisao" value="concluir" class="button button-dark">Concluir revisão (aprovar)</button>${item.pode_dispensar ? '<button type="submit" name="decisao" value="dispensar" class="button button-outline">Dispensar com justificativa</button>' : ''}<button type="submit" name="decisao" value="negar" class="button button-danger">Negar</button></div></form></aside></div></div>`).join('');
    const contests = (data.contestacoes || []).map(item => `<div class="card"><div class="card-head"><div><h2>Contestação #${item.id} · ${esc(item.protocolo || 'caso #' + item.caso_id)}</h2><p>${item.titular ? 'Sucessão de ' + esc(item.titular) + ' · ' : ''}contestada por ${esc(cleanName(personName(item.autor)))}${item.aberta_em ? ' em ' + fmtDate(item.aberta_em) : ''} · suspende ${item.alcance === 'caso' ? 'o caso inteiro' : 'um quinhão'}</p></div>${badge('Aberta', 'warning')}</div><div class="cols inner"><div class="col-main"><p class="section-label">Motivo</p><blockquote class="quote">${esc(item.motivo)}</blockquote>${item.versoes?.length ? `<p class="section-label mt-16">O que mudou entre as versões da instrução</p><p class="muted small">${esc(cleanName(personName(item.autor)))} aparece na${item.autor_nas_versoes?.length > 1 ? 's versões' : ' versão'} ${item.autor_nas_versoes?.map(v => 'v' + v).join(' e ') || '—'}. A versão que vale é a vigente no evento (v${item.versao_congelada}).</p>${versionDiff(item)}` : ''}</div><aside class="col-side decision-box"><p class="section-label">Sua decisão</p><form data-form="decision" data-id="${item.id}"><div class="form-grid one"><div class="field"><label for="dec-${item.id}">Decisão</label><select id="dec-${item.id}" name="decisao"><option value="improcedente">Improcedente (o caso retoma)</option><option value="procedente">Procedente (o quinhão contestado é negado)</option></select></div><div class="field"><label for="ext-${item.id}">Documento externo de referência</label><input id="ext-${item.id}" name="documento_externo" required placeholder="ACORDO-FICTICIO-2026-07" aria-describedby="ext-help-${item.id}"><small id="ext-help-${item.id}">Número do acordo entre as partes ou da decisão judicial (fictícios). O sistema não decide quem tem razão: registra quem decidiu e com base em quê.</small></div><div class="field full"><label for="decj-${item.id}">Justificativa</label><textarea id="decj-${item.id}" name="justificativa" rows="3" required></textarea></div></div><div class="decision-buttons"><button type="submit" class="button button-dark">Registrar decisão</button></div></form></aside></div></div>`).join('');
    const impasses = (data.impasses || []).map(item => `<div class="card"><h2>Impasse · ${esc(item.protocolo)}</h2><p>${item.recusas ?? 0} discordância(s) e ${item.confirmacoes_feitas ?? 0} confirmação(ões): as ${item.necessarias} confirmações necessárias ficaram impossíveis. Nada é executado; arquive citando um documento externo.</p><form data-form="archive" data-id="${item.caso_id}"><div class="form-grid"><div class="field"><label for="arq-ext-${item.caso_id}">Documento externo</label><input id="arq-ext-${item.caso_id}" name="documento_externo" required placeholder="DECISAO-FICTICIA-001"></div><div class="field"><label for="arq-j-${item.caso_id}">Justificativa</label><input id="arq-j-${item.caso_id}" name="justificativa" required></div></div><div class="form-actions"><button type="submit" class="button button-dark">Arquivar caso</button></div></form></div>`).join('');
    const refusals=(data.recusas||[]).map(r=>`<div class="data-row"><span>${esc(cleanName(personName(r.guardiao)))} · ${esc(r.protocolo)}<small class="data-detail">${esc(r.motivo)}</small></span><strong>${fmtDate(r.instante)}</strong></div>`).join('');
    const content = `<div class="kpis"><div class="kpi"><span>Revisões pendentes</span><strong>${(data.revisoes||[]).length}</strong></div><div class="kpi"><span>Contestações abertas</span><strong>${(data.contestacoes||[]).length}</strong></div><div class="kpi"><span>Impasses</span><strong>${(data.impasses||[]).length}</strong></div><div class="kpi"><span>Discordâncias de guardiões</span><strong>${(data.recusas||[]).length}</strong></div></div>${refusals?'<div class="card"><h2>Discordâncias dos guardiões</h2>'+refusals+'</div>':''}${reviews || ''}${contests || ''}${impasses || ''}${!reviews&&!contests&&!impasses ? `<div class="card">${emptyState('Fila sem pendências', 'As revisões e contestações aparecerão aqui quando os fluxos chegarem a essa etapa.', '', '', 'file')}</div>` : ''}`;
    return shell('Fila de análise', 'Revise casos, documentos e contestações. Toda decisão é justificada e fica na trilha.', content, 'analyst');
  }

  async function renderExecutor() {
    const rows = await api('/executor/fila');
    const content = rows.length ? `<div class="list-stack">` + rows.map(row => {
      const conditions = Array.isArray(row.condicoes) ? row.condicoes : [];
      const checks = conditions.map(item => `<div class="data-row"><span>${esc(item.nome || rotulo('condicoes_execucao', item.condicao))}<small class="data-detail">${esc(String(item.detalhe||'').replace(/\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})/g,x=>fmtDate(x)))}</small></span><strong>${item.ok ? badge('Cumprida','success') : badge('Pendente','danger')}</strong></div>`).join('');
      const ready = row.estado === 'PRONTO' && conditions.every(item => item.ok);
      const pend = conditions.filter(i => !i.ok).length;
      const okConds = conditions.filter(i => i.ok), pendConds = conditions.filter(i => !i.ok);
      const condRow = item => `<div class="data-row"><span>${esc(item.nome || rotulo('condicoes_execucao', item.condicao))}<small class="data-detail">${esc(String(item.detalhe||'').replace(/\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})/g,x=>fmtDate(x)))}</small></span><strong>${item.ok ? badge('Cumprida','success') : badge('Pendente','danger')}</strong></div>`;
      const condHtml = conditions.length ? `${pendConds.length ? `<p class="section-label">O que ainda impede</p><div class="data-list">${pendConds.map(condRow).join('')}</div>` : ''}${okConds.length ? `<details class="fold" ${pendConds.length ? '' : 'open'}><summary>${okConds.length} ${okConds.length === 1 ? 'condição cumprida' : 'condições cumpridas'}</summary><div class="data-list">${okConds.map(condRow).join('')}</div></details>` : ''}` : '<p class="muted small">A API não retornou condições para este quinhão.</p>';
      return `<div class="card exec-card"><div class="card-head"><div><h2>${esc(cleanName(personName(row.beneficiario)))} · quinhão #${row.quinhao_id}</h2><p>${esc(est('quinhao', row.estado))} · forma de recebimento: ${esc(row.saida ? rotulo('saidas', row.saida) : 'ainda não escolhida')}</p></div>${badge(ready ? 'Pronto' : `Bloqueado · ${pend} pendente${pend === 1 ? '' : 's'}`, ready ? 'success' : 'danger')}</div><div class="cols inner"><div class="col-main">${condHtml}</div><aside class="col-side decision-box"><p class="section-label">Execução</p><p class="small ${ready ? '' : 'muted'}">${ready ? 'Todas as condições estão cumpridas. Executar move as cotas conforme a escolha do beneficiário.' : 'Bloqueado até as condições pendentes serem cumpridas. Tentar mesmo assim fica registrado como tentativa recusada.'}</p>${button('Executar quinhão', `execute:${row.quinhao_id}`, 'dark', ready ? 'style="width:100%"' : 'disabled style="width:100%"')}</aside></div></div>`;
    }).join('') + '</div>' : `<div class="card">${emptyState('Nenhum quinhão na fila', 'Um quinhão aparece aqui quando chega ao prazo de contestação, fica pronto ou é contestado.', '', '', 'arrow')}</div>`;
    const ready = rows.filter(r => r.estado === 'PRONTO' && (r.condicoes || []).every(i => i.ok)).length;
    const kp = rows.length ? `<div class="kpis"><div class="kpi accent"><span>Prontos para executar</span><strong>${ready}</strong></div><div class="kpi"><span>Bloqueados</span><strong>${rows.length - ready}</strong></div><div class="kpi"><span>Na fila</span><strong>${rows.length}</strong></div></div>` : '';
    return shell('Fila de execução', 'O botão só libera com todas as condições cumpridas, e a API confere tudo de novo na hora.', kp + content, 'executor');
  }

  async function renderAudit() {
    const [events, chain, inv, anchor] = await Promise.all([
      api('/auditoria'+(state.auditCase?'?caso='+encodeURIComponent(state.auditCase):'')).catch(e=>{if(e.status===403)return [];throw e;}), api('/auditoria/verificar', { noPersona: true }), api('/auditoria/invariantes', { noPersona: true }), api('/auditoria/ancora', { noPersona: true }),
    ]);
    // A API manda as violações como texto ("I8: cadeia de hash quebrada…"): extrai o número de cada uma.
    const violated = new Map((inv.violacoes || []).map(v => { const m = String(v).match(/^I(\d+)\s*:\s*(.*)$/s); return m ? [m[1], m[2]] : [String(v), String(v)]; }));
    const entries = Object.entries(inv.invariantes || {});
    const okCount = entries.filter(([key]) => !violated.has(String(key))).length;
    const invRow = ([key, value]) => { const bad = violated.has(String(key)); return `<div class="step-item ${bad ? 'current violated' : 'done'}"><span class="step-number">${bad ? '!' : '✓'}</span><div><strong>Invariante ${key}</strong><small>${esc(value)}</small>${bad ? `<small class="violation-text">Violação: ${esc(violated.get(String(key)))}</small>` : ''}</div>${badge(bad ? 'Violação' : 'Válida', bad ? 'danger' : 'success')}</div>`; };
    const badInv = entries.filter(([k]) => violated.has(String(k))), goodInv = entries.filter(([k]) => !violated.has(String(k)));
    const invariants = badInv.map(invRow).join('') + (goodInv.length ? `<details class="fold" ${badInv.length ? '' : 'open'}><summary>${goodInv.length} ${goodInv.length === 1 ? 'invariante válida' : 'invariantes válidas'}</summary><div class="step-list inv-list">${goodInv.map(invRow).join('')}</div></details>` : '');
    const total = chain.total_eventos ?? chain.eventos ?? events.length;
    const machineOf = objeto => String(objeto || '').split(':')[0];
    const rows = events.map(e => { const m = machineOf(e.objeto); const recusa = String(e.acao).startsWith('recusado:'); return `<tr class="${recusa ? 'row-refused' : ''}${!chain.integra && e.seq === chain.quebra_no_seq ? ' row-broken' : ''}"><td>${e.seq}</td><td>${fmtDate(e.instante)}</td><td>${esc(rotulo('papeis_trilha', e.papel))}</td><td><strong>${esc(rotulo('acoes', e.acao))}</strong><div class="small muted">${esc(e.objeto)}</div></td><td>${e.de||e.para?esc(e.de ? est(m, e.de) : '—')+' → '+esc(e.para ? est(m, e.para) : '—'):'—'}</td><td class="hash" title="${esc(e.hash)}">${esc(shortHash(e.hash))}</td></tr>`; }).join('');
    const integrity = chain.integra
      ? `<strong>Cadeia de hash íntegra</strong><br>${fmtNum(total)} eventos verificados · ${inv.ok ? 'invariantes sem violações.' : 'foram encontradas violações nas invariantes.'}`
      : `<strong>Adulteração detectada: quebra no evento #${esc(chain.quebra_no_seq)}</strong><br>Uma linha antiga foi alterada depois de gravada. A trilha tem ${fmtNum(total)} eventos; a conferência parou no ${fmtNum(chain.quebra_na_posicao || chain.eventos)}º.`;
    const healthy = chain.integra && inv.ok;
    const table = list => `<div class="table-wrap" tabindex="0" role="region" aria-label="Tabela de eventos da auditoria"><table class="audit-table"><thead><tr><th>#</th><th>Data</th><th>Papel</th><th>Evento</th><th>De → para</th><th>Hash</th></tr></thead><tbody>${list || '<tr><td colspan="6">Nenhum registro.</td></tr>'}</tbody></table></div>`;
    const rowList = rows ? rows.split('</tr>').filter(Boolean).map(r => r + '</tr>') : [];
    const firstRows = rowList.slice(0, 25).join(''), moreRows = rowList.slice(25).join('');
    const eventsCard = `<div class="card"><div class="card-head"><div><h2>Eventos da trilha</h2><p>Mais recentes primeiro, sem dados pessoais. Tentativas recusadas em amarelo.</p></div><form data-form="auditFilter" class="audit-filter"><label for="auditCase" class="sr-only">Filtrar por número do caso</label><input id="auditCase" type="number" min="1" step="1" name="caseId" value="${esc(state.auditCase)}" placeholder="Nº do caso"><button class="button button-outline button-small" type="submit">Filtrar</button></form></div>${table(firstRows)}${moreRows ? `<details class="more-events"><summary>Ver mais ${fmtNum(rowList.length - 25)} eventos</summary>${table(moreRows)}</details>` : ''}</div>`;
    const sideCards = `<div class="card"><h2>Verificações</h2><p class="muted small">A adulteração simula alguém com acesso ao banco alterando uma linha antiga. Depois, verifique.</p><div class="decision-buttons">${button('Verificar integridade', 'verifyAudit', 'dark')}${button('Simular adulteração', 'tamperAudit', 'danger')}</div></div>
      <div class="card"><div class="card-head"><div><h2>Invariantes</h2><p>Conferidas independentemente das regras.</p></div>${badge(inv.ok ? 'Todas válidas' : `${violated.size} com violação`, inv.ok ? 'success' : 'danger')}</div><div class="step-list inv-list">${invariants}</div></div>
      <div class="card"><div class="card-head"><div><h2>Âncora pública</h2><p>Rede de teste Sepolia</p></div>${badge(anchor.ativa ? 'Ativa' : 'Desativada', anchor.ativa ? 'success' : 'warning')}</div><p class="muted small">${anchor.ativa ? 'O hash da trilha pode ser publicado na rede de teste.' : 'Sem configuração de rede nesta demo; o sistema segue funcionando.'}</p>${button('Ancorar hash agora', 'anchorAudit', 'outline', anchor.ativa ? '' : 'disabled')}</div>`;
    const content = `<div class="next-step ${healthy ? 'done' : 'alert'}"><span class="ns-icon">${glyph('shield')}</span><div>${integrity.replace('<br>', '<p>') + '</p>'}</div></div>
      <div class="kpis"><div class="kpi"><span>Eventos na trilha</span><strong>${fmtNum(total)}</strong></div><div class="kpi"><span>Integridade da trilha</span><strong>${chain.integra ? 'Íntegra' : `Quebra no evento #${esc(chain.quebra_no_seq)}`}</strong></div><div class="kpi"><span>Invariantes válidas</span><strong>${okCount}/${entries.length}</strong></div><div class="kpi"><span>Âncora pública</span><strong>${anchor.ativa ? 'Ativa' : 'Desativada'}</strong></div></div>
      ${cols(eventsCard, sideCards, 'wide-side-inv')}`;
    return shell('Auditoria e integridade', 'Trilha só-inserção com cadeia de hash, e invariantes conferidas a qualquer momento.', content, 'audit', 'Transparência');
  }

  const RULE_VALUES = { obrigatoria:'Obrigatória', recomendada:'Recomendada', permitido:'Permitido', vedado:'Vedado', quinhao:'Só o quinhão', caso:'Caso inteiro' };
  const ruleLabel = value => RULE_VALUES[value] || R.documentos?.[value] || R.saidas?.[value] || humanize(value);
  const ruleList = values => Array.isArray(values) ? values.map(ruleLabel).join(', ') : '';
  function renderRuleDocuments(documents) {
    const entries = Array.isArray(documents) ? documents.map(d => [d, []]) : Object.entries(documents || {});
    return entries.length ? '<div class="data-list">' + entries.map(([tipo, fontes]) =>
      '<div class="data-row"><span>' + esc(ruleLabel(tipo)) + '</span><strong>' +
      (Array.isArray(fontes) && fontes.length ? esc(fontesText([...new Set(fontes)])) : '—') +
      '</strong></div>').join('') + '</div>' : '<p class="help-text">Nenhum documento exigido.</p>';
  }
  function renderRuleResult(result) {
    const versions = Object.entries(result.versoes || {}).map(([jur, version]) => jurName(jur) + ': ' + version).join(' · ');
    const sources = item => Array.isArray(item?.fontes) && item.fontes.length ? ' · regra de ' + fontesText(item.fontes) : '';
    const row = (label, value) => '<div class="data-row"><span>' + esc(label) + '</span><strong>' + esc(value) + '</strong></div>';
    return '<div class="notice success mt-16"><div><strong>Simulação concluída</strong><br>Jurisdições: ' +
      esc((result.jurisdicoes || []).map(jurName).join(', ')) + '<br>Versões: ' + esc(versions) + '</div></div>' +
      '<div class="rule-grid mt-16"><div class="rule-panel"><h3>Documentos do evento</h3><p class="help-text">Documento exigido e jurisdição de origem</p>' +
      renderRuleDocuments(result.documentos_evento) + '</div><div class="rule-panel"><h3>Documentos do beneficiário</h3><p class="help-text">Documento exigido e jurisdição de origem</p>' +
      renderRuleDocuments(result.documentos_beneficiario) + '</div></div>' +
      '<div class="data-list mt-16">' +
      row('Semelhança facial mínima', fmtDec(result.facial_minimo.valor) + sources(result.facial_minimo)) +
      row('Confirmações necessárias', result.confirmacoes.necessarias + sources(result.confirmacoes)) +
      row('Revisão humana', ruleLabel(result.revisao.valor) + sources(result.revisao)) +
      row('Prazo de contestação', result.prazo_contestacao_dias.valor + ' dias' + sources(result.prazo_contestacao_dias)) +
      row('Recebimento na carteira própria', ruleLabel(result.recebimento_direto)) +
      row('Beneficiário menor de idade', result.menor ? 'Sim' : 'Não') +
      row('Contestação suspende', ruleLabel(result.contestacao_suspende?.valor) + sources(result.contestacao_suspende)) +
      row('Formas de recebimento permitidas', ruleList(result.saidas_permitidas) || 'Nenhuma') + '</div>';
  }

  async function renderRules() {
    const rules = await api('/regras');
    const ruleOptions=selected=>[...new Map([...rules.map(r=>[r.jurisdicao,r.nome]),...(!rules.some(r=>r.jurisdicao==='C')?[['C','Cora']]:[]) ]).entries()].map(([id,name])=>'<option value="'+esc(id)+'" '+(id===selected?'selected':'')+'>'+esc(name)+'</option>').join('');
    const panels = rules.map(r => `<div class="rule-panel"><div class="card-head"><div><h2 class="rule-title">${esc(r.nome)} (fictícia)</h2><p>Versão ${esc(r.versao)} · vigente desde ${esc(fmtDay(r.vigente_desde))}</p></div>${badge('Vigente','success')}</div><div class="data-list"><div class="data-row"><span>Documentos do evento</span><strong>${esc(ruleList(r.evento.documentos))}</strong></div><div class="data-row"><span>Documentos do beneficiário</span><strong>${esc(ruleList(r.beneficiario.documentos))}</strong></div><div class="data-row"><span>Semelhança facial mínima</span><strong>${fmtDec(r.beneficiario.facial_minimo)}</strong></div><div class="data-row"><span>Confirmações</span><strong>${r.confirmacoes.necessarias} de ${r.confirmacoes.de}</strong></div><div class="data-row"><span>Revisão humana</span><strong>${esc(ruleLabel(r.revisao_humana))}</strong></div><div class="data-row"><span>Prazo de contestação</span><strong>${r.prazo_contestacao_dias} dias</strong></div><div class="data-row"><span>Recebimento na carteira própria</span><strong>${esc(ruleLabel(r.recebimento_direto))}</strong></div><div class="data-row"><span>Contestação suspende</span><strong>${esc(ruleLabel(r.contestacao_suspende))}</strong></div></div></div>`).join('');
    const params = [['Documentos do evento', r => esc(ruleList(r.evento.documentos))],['Documentos do beneficiário', r => esc(ruleList(r.beneficiario.documentos))],['Semelhança facial mínima', r => fmtDec(r.beneficiario.facial_minimo)],['Confirmações dos guardiões', r => `${r.confirmacoes.necessarias} de ${r.confirmacoes.de}`],['Revisão humana', r => esc(ruleLabel(r.revisao_humana))],['Prazo de contestação', r => `${r.prazo_contestacao_dias} dias`],['Recebimento na carteira própria', r => esc(ruleLabel(r.recebimento_direto))],['Contestação suspende', r => esc(ruleLabel(r.contestacao_suspende))]];
    const compare = `<div class="card"><div class="card-head"><div><h2>Comparação das regras vigentes</h2><p>O motor combina as jurisdições envolvidas e aplica a mais exigente em cada item. Aurora, Bruma e Cora são fictícias.</p></div>${badge(`${rules.length} ${rules.length === 1 ? 'jurisdição' : 'jurisdições'}`, 'info')}</div><div class="table-wrap" tabindex="0" role="region" aria-label="Comparação das regras"><table class="rules-table"><thead><tr><th>Item</th>${rules.map(r => `<th>${esc(r.nome)}<small>v${esc(r.versao)} · desde ${esc(fmtDay(r.vigente_desde))}</small></th>`).join('')}</tr></thead><tbody>${params.map(([label, fn]) => `<tr><th scope="row">${label}</th>${rules.map(r => `<td>${fn(r)}</td>`).join('')}</tr>`).join('')}</tbody></table></div></div>`;
    const simCard = `<div class="card"><div class="card-head"><div><h2>E se? Simular combinação</h2><p>Sem alterar nenhum caso.</p></div></div><form data-form="ruleSimulation"><div class="form-grid"><div class="field"><label for="simResidencia">Residência do beneficiário</label><select id="simResidencia" name="residencia">${ruleOptions("B")}</select></div><div class="field"><label for="simObito">Local do registro do óbito</label><select id="simObito" name="jurisdicao_obito">${ruleOptions("A")}</select></div><div class="field"><label for="simIdade">Idade do beneficiário</label><input id="simIdade" type="number" name="idade" min="0" max="150" value="34"></div><div class="field"><label for="simValor">Valor bruto (USD)</label><input id="simValor" type="number" name="valor_usd" min="0" step="100" value="30000"></div></div><div class="form-actions"><button type="submit" class="button button-dark">Simular parecer</button></div></form><div id="ruleResult"></div></div>`;
    const content = compare;
    const register = state.mode==='sandbox'?'<div class="card"><h2>Cadastrar jurisdição</h2><p class="muted small">A operação é feita pela analista Ana; o motor valida e registra a regra, sem reprogramar nada.</p>'+button('Carregar exemplo de Cora','loadCora','outline')+'<form data-form="registerRule"><div class="field mt-12"><label for="ruleYaml">Regra em YAML</label><textarea id="ruleYaml" name="yaml" rows="9" required spellcheck="false" class="mono"></textarea></div><div class="form-actions"><button type="submit" class="button button-dark">Cadastrar jurisdição</button></div></form></div>':'';
    return shell('Regras por jurisdição', 'As regras são dados, não código: uma jurisdição nova entra sem reprogramar.', content + (register ? cols(simCard, register, 'even') : simCard), 'rules', 'Transparência');
  }

  // ------------------------------------------------------------------ demonstração e tour executável
  async function journeyProgress(j) {
    const sb = state.tourSandboxes?.[j.id];
    if (!sb) return null;
    try { return await api(`/demo/roteiro/${j.id}/progresso`, { noPersona: true, headers: { 'X-Sandbox': sb } }); }
    catch (e) { if ([404, 410, 422].includes(e.status)) { delete state.tourSandboxes[j.id]; saveState(); return null; } throw e; }
  }
  async function renderDemo() {
    const [clock, guide] = await Promise.all([api('/demo/relogio', { noPersona: true }), api('/demo/roteiro', { noPersona: true })]);
    if(clock.expira_em){state.expiresAt=clock.expira_em;saveState();}
    const journeys = guide.jornadas || [];state.journeys=journeys;
    const progress = await Promise.all(journeys.map(journeyProgress));
    const cards = journeys.map((j, idx) => {
      const p = progress[idx];
      const done = p ? (p.concluida ? j.passos.length : Math.max(0, (p.proximo || 1) - 1)) : 0;
      const next = p?.proximo_passo || (p ? null : { n: 1, descricao: j.passos[0]?.descricao, persona_nome: 'sistema / demo' });
      const parada = p?.parada_em;
      const active = state.tour?.jornada === j.id && state.sandbox === state.tourSandboxes?.[j.id];
      const steps = j.passos.map((s,i)=>`<li class="${i < done ? 'done' : i === done ? 'next' : ''}"><strong>${i+1}. ${esc(s.persona?cleanName(personName(s.persona)):'Sistema')}</strong><p>${esc(s.descricao)}</p><small>${s.espera?.status >= 400 ? 'A regra deve recusar (resposta esperada ' + s.espera.status + ')' : 'Deve dar certo'}</small></li>`).join('');
      return `<article class="journey-run ${active ? 'is-active' : ''}"><div class="journey-run-head"><h3>${esc(j.titulo)}</h3>${badge(p?.concluida ? 'Concluída' : p ? `Passo ${done} de ${j.passos.length}` : 'Não iniciada', p?.concluida ? 'success' : p ? 'info' : 'muted')}</div><p class="small muted">${esc(j.resumo)}</p><div class="progress-track" role="progressbar" aria-label="Passos concluídos de ${esc(j.titulo)}" aria-valuemin="0" aria-valuemax="${j.passos.length}" aria-valuenow="${done}"><span style="width:${done/Math.max(1,j.passos.length)*100}%"></span></div>${parada ? `<div class="notice warning mt-12"><div>O passo ${parada.n} não saiu como o roteiro espera. Recomece a jornada em uma nova sandbox.</div></div>` : ''}${p?.concluida ? '<p class="help-text">Jornada concluída. Explore as telas ou recomece.</p>' : next ? `<p class="journey-next"><span>Próximo passo</span>${esc(next.descricao || '')}${next.persona_nome ? ` <small>· ${esc(cleanName(next.persona_nome))}</small>` : ''}</p>` : ''}<div class="form-actions">${p?.concluida ? '' : button(`${glyph('play')} ${p ? 'Executar próximo passo' : 'Começar'}`, 'tourNext:' + j.id, 'dark')}${p ? button('Recomeçar', 'tourRestart:' + j.id, 'outline') : ''}</div><details><summary>Ver roteiro completo (${j.passos.length} passos)</summary><ol class="tour-list">${steps}</ol></details></article>`;
    }).join('');
    const people = byFamily(state.personas.map(p => p.chave)).map(([f, ks]) => `<div class="persona-family"><h3>${esc(familyName(f))}</h3><div class="persona-grid">${ks.map(k => `<button class="persona-tile ${state.persona === k ? 'is-current' : ''}" data-action="switchPersona:${k}">${avatar(k)}<span><strong>${esc(cleanName(personName(k)))}</strong><small>${esc(personaInfo(k).papel)}</small></span></button>`).join('')}</div></div>`).join('');
    const clockCard = `<div class="card"><div class="card-head"><div><h2>Relógio da demonstração</h2><p>Avance prazos sem esperar.</p></div>${badge(`${fmtNum(clock.adiantado_em_dias || 0)} dias adiantados`, 'info')}</div><div class="data-row"><span>Agora (Brasília)</span><strong>${fmtDate(clock.agora_brasilia)}</strong></div><div class="chip-row">${button('+1 dia', 'advanceClock:1', 'outline')}${button('+7 dias', 'advanceClock:7', 'outline')}${button('+30 dias', 'advanceClock:30', 'outline')}${button('Voltar ao presente', 'resetClock', 'light')}</div></div>`;
    const routines = `<div class="card"><h2>Rotinas do sistema</h2><p class="muted small">Num sistema real rodam sozinhas; aqui você dispara.</p><div class="decision-buttons">${button('Verificar inatividade', 'checkInactivity', 'outline')}${button('Abrir busca ativa', 'runActiveSearch', 'outline')}</div></div>`;
    const advanced = `<details class="card advanced"><summary>Avançado</summary><div class="data-row"><span>Identificador da sandbox</span><strong class="hash">${esc(shortHash(state.sandbox))}</strong></div><div class="data-row"><span>Expira em</span><strong>${state.expiresAt?esc(fmtDate(state.expiresAt)):'Data não informada pela API'}</strong></div><div class="form-actions">${button('Criar nova sandbox', 'createSandbox', 'outline')}${button('Limpar sandboxes expiradas', 'cleanSandboxes', 'outline')}</div><p class="help-text">A limpeza também roda sozinha no servidor a cada 30 minutos. Não use documentos, dados pessoais, chaves ou informações financeiras reais.</p></details>`;
    const content = `<section id="comeceAqui" class="start-here-v3"><p class="section-label">Comece aqui · o servidor executa cada passo com as regras de verdade</p><div class="journey-runs">${cards}</div></section>
      ${cols(`<div class="card"><div class="card-head"><div><h2>Ou explore por conta própria</h2><p>Escolha quem você quer ser. Cada pessoa abre na tela em que age na história.</p></div></div>${people}</div>`, clockCard + routines + advanced)}`;
    return shell('Demonstração guiada', 'Assista a uma jornada clique a clique, ou escolha uma pessoa e explore sozinho.', content, 'demo', 'Demonstração');
  }

  // Painel do "modo apresentação": fica aberto enquanto as telas mudam, com o resultado de cada passo.
  function tourResultLine(t) {
    if (!t?.ultimo) return '';
    const u = t.ultimo;
    if (!u.confere) return `<div class="tour-result warn"><strong>⚠ O resultado não é o que o roteiro espera.</strong><p>${esc(u.mensagem || '')}</p>${u.divergencias?.length ? `<ul>${u.divergencias.map(d => `<li>${esc(d)}</li>`).join('')}</ul>` : ''}<p>A jornada não avançou. Por segurança, recomece em uma nova sandbox; a tentativa anterior pode ter produzido efeitos.</p></div>`;
    if (u.status >= 400) return `<div class="tour-result refused"><strong>✋ Recusado, como a regra manda</strong><p>${esc(u.descricao)}</p>${u.mensagem ? `<p class="tour-why">“${esc(u.mensagem)}”</p>` : ''}</div>`;
    return `<div class="tour-result ok"><strong>✓ ${esc(u.descricao)}</strong>${u.resumo ? `<p>${esc(u.resumo)}</p>` : ''}</div>`;
  }
  function renderTourPanel() {
    const host = $('#tourPanel');
    if (!host) return;
    const t = state.tour;
    const show = Boolean(t && state.mode === 'sandbox' && state.sandbox && state.sandbox === t.sandbox && !t.oculto);
    if (!show) {
      const reabrir = Boolean(t && t.oculto && state.mode === 'sandbox' && state.sandbox === t.sandbox);
      host.hidden = !reabrir;
      host.classList.toggle('is-mini', reabrir);
      host.innerHTML = reabrir ? button(`${glyph('play')} Modo apresentação · passo ${t.feitos || 0} de ${t.total}`, 'tourShow', 'dark') : '';
      return;
    }
    host.classList.remove('is-mini');
    host.hidden = false;
    const pct = Math.round((t.feitos || 0) / Math.max(1, t.total) * 100);
    host.innerHTML = `<div class="tour-panel-head"><div><span class="tour-kicker">Modo apresentação</span><strong>${esc(t.titulo)}</strong></div><button type="button" class="toast-close" data-action="tourHide" aria-label="Esconder painel do tour">×</button></div><div class="progress-track" role="progressbar" aria-label="Progresso da jornada" aria-valuemin="0" aria-valuemax="${t.total}" aria-valuenow="${t.feitos || 0}"><span style="width:${pct}%"></span></div><p class="tour-count">Passo ${t.feitos || 0} de ${t.total}${t.ultimo?.persona ? ` · agindo como ${esc(cleanName(personName(t.ultimo.persona)))}` : ''}</p>${tourResultLine(t)}${t.ultimo?.fala ? `<blockquote class="tour-fala">${esc(t.ultimo.fala)}</blockquote>` : ''}${t.concluida ? '<p class="tour-next"><strong>Jornada concluída.</strong></p>' : t.proximo_passo ? `<p class="tour-next"><span>Próximo:</span> ${esc(t.proximo_passo.descricao)}${t.proximo_passo.persona_nome ? ` <small>(${esc(cleanName(t.proximo_passo.persona_nome))})</small>` : ''}</p>` : ''}<div class="tour-actions">${t.concluida ? button('Ver as jornadas', 'demo', 'outline') : t.ultimo && !t.ultimo.confere ? '' : button(`${glyph('play')} Executar próximo passo`, 'tourNext:' + t.jornada, 'dark', 'id="tourNextButton"')}${button('Recomeçar', 'tourRestart:' + t.jornada, 'light')}</div>`;
  }
  function stepSummary(r) {
    const corpo = r.resposta?.corpo || {};
    if (r.resposta?.status >= 400) return '';
    const v = r.variaveis || {};
    if (corpo.protocolo) return `Protocolo ${corpo.protocolo} criado.`;
    if (corpo.estado) { const machine = /quinhoes|escolha|identidade|documentos|revisao/.test(r.rota_chamada) ? 'quinhao' : /propostas|ofertas/.test(r.rota_chamada) ? 'proposta' : /contestacoes\/\d+\/decisao/.test(r.rota_chamada) ? 'contestacao' : 'caso'; return 'Agora: ' + est(machine, corpo.estado) + '.'; }
    if (corpo.tipo && corpo.detalhes?.liquido_usd != null) return `Executado: ${fmtUsd(corpo.detalhes.liquido_usd)} líquidos.`;
    if (corpo.tipo) return `Executado: ${rotulo('saidas', corpo.tipo)}.`;
    if (corpo.integra === false) return `A cadeia quebrou no evento #${corpo.quebra_no_seq}.`;
    if (corpo.ok === true) return 'Todas as invariantes valem.';
    if (corpo.dolares_usd != null) return `Saldo: ${fmtUsd(corpo.dolares_usd)} de teste.`;
    if (v.codigo && /caixa/.test(r.rota_chamada)) return `Mensagem com o código ${v.codigo}.`;
    if (corpo.adiantado_em_dias != null) return `Relógio adiantado em ${fmtNum(corpo.adiantado_em_dias)} dias.`;
    return '';
  }
  const TOUR_PAGES = new Set([...pages.map(p => p.id), 'quinhao', 'simulation']);
  async function runTourStep(jornadaId, restart = false) {
    if (state.tourBusy) return;
    state.tourBusy = true;
    const btn = $('#tourNextButton'); if (btn) btn.disabled = true;
    try {
      if (!state.journeys?.length) state.journeys = (await api('/demo/roteiro', { noSandbox: true, noPersona: true })).jornadas || [];
      let sb = restart ? null : state.tourSandboxes?.[jornadaId];
      let n = 1;
      if (sb) {
        try { const p = await api(`/demo/roteiro/${jornadaId}/progresso`, { noPersona: true, headers: { 'X-Sandbox': sb } }); n = p.iniciada ? p.proximo : 1; if (p.em_execucao != null) { toast('Há uma tentativa reservada. Recomece em uma nova sandbox para evitar repetição.', 'error'); return; } if (n == null) { toast('Esta jornada já terminou. Use “Recomeçar” para ver de novo.', 'info'); return; } }
        catch (e) { if ([404, 410].includes(e.status)) { sb = null; n = 1; } else throw e; }
      }
      const r = await api(`/demo/roteiro/${jornadaId}/passos/${n}`, { method: 'POST', noPersona: true, noSandbox: n === 1, headers: n === 1 ? {} : { 'X-Sandbox': sb }, timeout: 60000 });
      if (n === 1 || state.sandbox !== r.sandbox) {
        const personas = r.resposta?.corpo?.personas || (await api('/demo/personas', { noPersona: true, headers: { 'X-Sandbox': r.sandbox } }));
        adoptSandbox(r.sandbox, personas, r.resposta?.corpo?.expira_em || state.expiresAt);
        state.mode = 'sandbox'; state.role = ''; state.accountEmail = '';
        state.tourSandboxes = { ...(state.tourSandboxes || {}), [jornadaId]: r.sandbox };
        loadRotulos().catch(() => {});
      }
      const v = r.variaveis || {};
      if (v.caso_id) state.caseId = Number(v.caso_id);
      const q = v.quinhao || v.quinhao_luca; if (q) state.quinhaoId = Number(q);
      const rotaQuinhao = String(r.rota_chamada||'').match(/\/quinhoes\/(\d+)/); if(rotaQuinhao)state.quinhaoId=Number(rotaQuinhao[1]);
      if (r.passo?.persona) state.persona = r.passo.persona;
      const corpo = r.resposta?.corpo || {};
      state.tour = { jornada: jornadaId, titulo: r.titulo, sandbox: r.sandbox, total: r.total, feitos: r.confere ? r.n : r.n - 1, concluida: r.concluida, proximo_passo: r.proximo_passo, oculto: false,
        ultimo: { n: r.n, confere: r.confere, status: r.resposta?.status, descricao: r.passo?.descricao, persona: r.passo?.persona, fala: r.passo?.fala, mensagem: corpo.mensagem || '', divergencias: r.divergencias, resumo: stepSummary(r) } };
      state.refusal = null;
      let tela = r.confere ? r.passo?.tela || 'demo' : 'demo';
      // Depois de uma ação que deu certo, a tela mostra o RESULTADO (o protocolo criado, a escolha feita, o recibo).
      const deuCerto = r.confere && r.resposta?.status < 400 && r.passo?.metodo === 'POST';
      if (deuCerto) tela = ({ reportDeath: 'protocol', access: 'quinhao', simulation: 'quinhao', executor: 'quinhao' })[tela] || tela;
      if (['quinhao', 'simulation'].includes(tela) && !state.quinhaoId) tela = 'myShares';
      state.page = TOUR_PAGES.has(tela) ? tela : 'demo';
      state.scrollTop = true;
      // Recusa esperada pelo roteiro: o mesmo cartão "Por que não deu" de uma tentativa feita à mão.
      if (r.resposta?.status >= 400 && corpo.mensagem) state.refusal = { page: state.page, mensagem: corpo.mensagem, regra: corpo.regra, pendentes: corpo.pendentes, codigo_bloqueio: corpo.codigo_bloqueio, fontes: corpo.fontes };
      if (state.page === 'audit' && v.caso_id && /auditoria\?caso/.test(r.rota_chamada)) state.auditCase = String(v.caso_id); else if (state.page === 'audit') state.auditCase = '';
      saveState(); updateHeader(); await render();
    } finally {
      state.tourBusy = false;
      const b = $('#tourNextButton'); if (b) b.disabled = false;
    }
  }

  // ------------------------------------------------------------------ mercado secundário
  function renderOffer(o,address,fromShare=false){
    const mine=Boolean(address&&o.vendedor===address), recipient=Boolean(address&&o.recebedor===address);
    const canAccept=o.sucessao?(recipient||state.mode==='sandbox'&&state.persona==='eduardo'||fromShare&&['citizen'].includes(state.role)):mine;
    const active=['ABERTA','COMPROMETIDA'].includes(o.estado);
    const proposals=(o.historico||[]).map(p=>`<div class="data-row"><span>Proposta #${p.proposta_id} · ${fmtUsd(p.preco_por_cota_usd)} por cota<small class="data-detail">Comprador aprovado · carteira ${copyChip(p.comprador)} · ${fmtDate(p.instante)}</small></span><div>${badge(est('proposta', p.estado),'info')}<div class="form-actions">${p.estado==='PENDENTE'&&o.estado==='ABERTA'&&canAccept?button('Aceitar','marketAccept:'+p.proposta_id,'dark'):''}${p.estado==='PENDENTE'&&address===p.comprador?button('Cancelar proposta','marketCancelProposal:'+p.proposta_id,'danger'):''}${p.estado==='ACEITA'&&!o.sucessao&&(mine||address===p.comprador)?button('Liquidar','marketSettle:'+p.proposta_id,'dark'):''}</div></div></div>`).join('');
    const f=o.faixa||{};
    return `<div class="card market-offer"><div class="card-head"><div><h2>${o.sucessao?'Quinhão à venda':'Oferta'} #${o.id} · ${fmtNum(o.quantidade)} cotas</h2><p>${o.sucessao?'Oferta de sucessão, feita pelo cartório':'Oferta comum'} · ${esc(o.disponivel?'Disponível para propostas':'Não disponível para novas propostas')}</p></div>${badge(est('oferta', o.estado),'info')}</div><div class="price-band" aria-label="Faixa de preço por cota"><div><span>Piso · resgate hoje</span><strong>${fmtUsd(f.piso_usd)}</strong></div><div class="mid"><span>Referência</span><strong>${fmtUsd(f.referencia_usd)}</strong></div><div class="end"><span>Teto · cotação de tela</span><strong>${fmtUsd(f.cotacao_tela_usd)}</strong></div></div><p class="section-label mt-16">Propostas</p>${proposals||'<p class="muted small">Nenhuma proposta ainda.</p>'}${!fromShare&&o.estado==='ABERTA'&&o.disponivel&&address&&!mine&&!recipient?`<form data-form="marketPropose" data-id="${o.id}" class="propose-form"><div class="field"><label for="price-${o.id}">Sua proposta: preço por cota (USD)</label><div class="inline-input"><input id="price-${o.id}" name="price" type="number" min=".01" step=".01" required value="${esc(f.referencia_usd||'')}"><button type="submit" class="button button-dark">Propor compra</button></div><small>Entre ${fmtUsd(f.piso_usd)} e ${fmtUsd(f.cotacao_tela_usd)}.</small></div></form>`:''}${active&&mine&&!o.sucessao?button('Cancelar oferta','marketCancelOffer:'+o.id,'danger'):''}${o.sucessao&&o.estado==='COMPROMETIDA'?'<p class="help-text">A venda só liquida quando o executor executar o quinhão, depois do parecer e do prazo de contestação.</p>':''}</div>`;
  }
  async function renderMarket() {
    const market = await api('/mercado');
    let wallet = null; try { wallet = await api('/mercado/minha-carteira'); } catch (e) { if (e.status !== 403) throw e; }
    const offers=(market.ofertas||[]).map(o=>renderOffer(o,wallet?.endereco)).join('');
    const movements=(wallet?.movimentos||[]).map(m=>`<div class="data-row"><span>${esc(rotulo('movimentos_mercado', m.tipo))} · ${fmtDate(m.instante)}</span><strong>${m.entrada?'+':'−'}${m.ativo==='COTA'?fmtNum(m.quantidade)+' cotas':fmtUsd(m.quantidade)}</strong></div>`).join('');
    const warn = wallet && !wallet.aprovada ? `<div class="notice warning"><span class="notice-icon">!</span><div><strong>Sua carteira não está aprovada.</strong> Você pode tentar comprar: o sistema vai recusar e mostrar o motivo (o mesmo código de bloqueio do contrato). Só carteiras da lista de aprovados negociam.</div></div>` : '';
    const own=wallet?`<div class="card"><div class="card-head"><div><h2>Minha carteira · ${esc(cleanName(personName(state.persona)))}</h2><p>${copyChip(wallet.endereco)}</p></div>${badge(wallet.aprovada?'Carteira aprovada':'Não aprovada',wallet.aprovada?'success':'danger')}</div><div class="data-row"><span>Cotas livres</span><strong>${fmtNum(wallet.livre)}</strong></div><div class="data-row"><span>Reservadas em ofertas</span><strong>${fmtNum(wallet.reservado_em_ofertas)}</strong></div><div class="data-row"><span>Saldo em dólares de teste</span><strong>${fmtUsd(wallet.dolares_usd)}</strong></div><p class="section-label mt-16">Movimentos</p>${movements||'<p class="muted small">Sem movimentos.</p>'}</div>`:'';
    const operations=wallet?`<div class="card"><h2>Operações de carteira</h2><form data-form="marketOffer"><div class="field"><label for="offerCotas">Quantidade de cotas para oferta</label><input id="offerCotas" name="cotas" type="number" min="1" step="1" required></div><div class="form-actions"><button class="button button-dark" type="submit">Publicar oferta</button></div></form><form data-form="marketTransfer" class="mt-16"><div class="form-grid"><div class="field"><label for="transferPara">Carteira que recebe</label><input id="transferPara" name="para" required pattern="0x[0-9a-fA-F]{40}" placeholder="0x…"></div><div class="field"><label for="transferCotas">Quantidade de cotas</label><input id="transferCotas" name="cotas" type="number" min="1" step="1" required></div></div><div class="form-actions"><button class="button button-outline" type="submit" value="verify">Verificar transferência</button><button class="button button-dark" type="submit" value="send">Transferir</button></div><input type="hidden" name="de" value="${esc(wallet.endereco)}"><div id="transferResult"></div></form></div>`:'';
    const simulation=`<div class="card"><h2>Simular preço</h2><form data-form="marketSimulation"><div class="form-grid"><div class="field full"><label for="simVendedor">Carteira de quem vende</label><input id="simVendedor" name="vendedor" value="${esc(wallet?.endereco||'')}" required></div><div class="field"><label for="simCotas">Cotas</label><input id="simCotas" name="cotas" type="number" min="1" step="1" required></div><div class="field"><label for="simPreco">Preço por cota (opcional)</label><input id="simPreco" name="preco_por_cota_usd" type="number" min=".01" step=".01"></div></div><div class="form-actions"><button class="button button-outline" type="submit">Simular</button></div></form><div id="marketResult"></div></div>`;
    const tecnico = `<details class="card bridge"><summary>Ponte com o Desafio 09 (técnico)</summary><p class="muted small">As mesmas regras dos contratos em Solidity (lista de aprovados, bloqueio da carteira em sucessão, faixa de preço). Útil para testar regra por regra.</p>${operations}${simulation}<div class="card"><h2>Carteiras e códigos de bloqueio</h2><div class="form-actions">${button('Consultar carteiras','loadWallets','outline')}${button('Códigos de bloqueio','marketCodes','outline')}</div><div id="walletList"></div><div id="marketCodes"></div></div></details>`;
    const howCard = `<div class="card"><h2>Como funciona</h2><p class="muted small">Quem herdou cotas e escolheu vender recebe propostas de investidores com carteira aprovada. O preço fica entre o piso (o resgate de hoje) e a cotação de tela; a venda só liquida quando o cartório executa o quinhão.</p><details class="fold-plain"><summary>Como o preço é calculado</summary><p class="small">${esc(market.regra_de_preco)}</p></details></div>`;
    const kp = `<div class="kpis"><div class="kpi"><span>Cotação de tela</span><strong>${fmtUsd(market.parametros.cotacao_tela_usd)}</strong></div><div class="kpi"><span>Ofertas abertas</span><strong>${fmtNum((market.ofertas||[]).filter(o=>o.estado==='ABERTA').length)}</strong></div><div class="kpi"><span>Carência</span><strong>${fmtNum(market.parametros.carencia_meses)} meses</strong></div>${wallet ? `<div class="kpi ${wallet.aprovada ? 'accent' : ''}"><span>Sua carteira</span><strong>${wallet.aprovada ? 'Aprovada' : 'Não aprovada'}</strong></div>` : ''}</div>`;
    const content=`${warn}${kp}${cols(`${offers||`<div class="card">${emptyState('Nenhuma oferta publicada', 'Uma oferta aparece aqui quando um beneficiário escolhe vender o quinhão no mercado secundário.', '', '', 'market')}</div>`}${tecnico}`, own + howCard)}`;
    return shell('Mercado secundário','Quinhões à venda, propostas e a sua carteira. Só carteiras aprovadas negociam.',content,'market');
  }

  // ------------------------------------------------------------------ máquinas de estados como diagrama
  const MACHINE_TITLES = { instrucao: 'Instrução do titular', caso: 'Caso (comunicado de falecimento)', quinhao: 'Quinhão de cada beneficiário' };
  const MACHINE_LAYOUT = {
    instrucao: { cols: 3, rows: 2, pos: { RASCUNHO: [0,0], VIGENTE: [1,0], SUBSTITUIDA: [2,0], REVOGADA: [2,1] } },
    caso: { cols: 5, rows: 2, pos: { COMUNICADO:[0,0], AGUARDANDO_CONFIRMACOES:[1,0], EVENTO_CONFIRMADO:[2,0], EM_PARTILHA:[3,0], ENCERRADO:[4,0], ANALISE_HUMANA:[1,1], ARQUIVADO:[2,1], SUSPENSO:[3,1], REVOGADO:[4,1] } },
    quinhao: { cols: 6, rows: 3, pos: { LOCALIZANDO:[0,0], NOTIFICADO:[1,0], EM_VERIFICACAO:[2,0], EM_ANALISE:[3,0], PRAZO_CONTESTACAO:[4,0], PRONTO:[5,0], PEDE_DOCUMENTOS:[2,1], EM_REVISAO:[3,1], NEGADO:[4,1], EXECUTADO:[5,1], CONTESTADO:[2,2], REVOGADO:[5,2] } },
  };
  const SHORT_ACTION = { publicar:'publicar', substituir:'nova versão', revogar:'revogar', aceitar_documentos_evento:'docs aceitos', confirmar_evento:'confirmações', impasse:'impasse', arquivar:'arquivar', abrir_partilha:'abre partilha', encerrar:'todos finais', suspender:'contestação', retomar:'decisão', notificar:'avisar', verificar_identidade:'identidade', analisar:'analisar', emitir_parecer:'parecer', concluir_revisao:'revisão', dispensar_revisao:'dispensa', negar:'negar', expirar_prazo:'prazo venceu', executar:'executar', decidir_procedente:'procedente', retomar_analise:'improcedente', retomar_notificacao:'improcedente', contestar:'contestar' };
  const FINAL_STATES = new Set(['SUBSTITUIDA','REVOGADA','ENCERRADO','REVOGADO','ARQUIVADO','EXECUTADO','NEGADO']);
  // As transições "revogar" (prova de vida) e "contestar" saem de quase todo estado: viram uma nota, não setas.
  const NOTE_ACTIONS = { caso: ['revogar'], quinhao: ['revogar', 'contestar'] };
  function machineSvg(name, rows, current) {
    const lay = MACHINE_LAYOUT[name];
    const states = [...new Set(rows.flatMap(r => [r.de, ...(r.para || [])]))];
    const pos = {};
    let extra = 0;
    states.forEach(s => { pos[s] = lay?.pos[s] || [extra % 4, (lay?.rows || 1) + Math.floor(extra++ / 4)]; });
    const cols = Math.max(lay?.cols || 1, ...Object.values(pos).map(p => p[0] + 1));
    const nrows = Math.max(lay?.rows || 1, ...Object.values(pos).map(p => p[1] + 1));
    const W = 212, H = 120, nw = 146, nh = 50, padX = 16, padY = 18;
    const cx = s => padX + pos[s][0] * W + nw / 2, cy = s => padY + pos[s][1] * H + nh / 2;
    const noted = NOTE_ACTIONS[name] || [];
    const edges = [];
    rows.forEach(r => (r.para || []).forEach(to => { if (!noted.includes(r.acao)) edges.push({ de: r.de, para: to, acao: r.acao }); }));
    const pairs = new Set(edges.map(e => e.de + '>' + e.para));
    const labels = [];
    const edgeSvg = edges.map(e => {
      const x1 = cx(e.de), y1 = cy(e.de), x2 = cx(e.para), y2 = cy(e.para);
      const back = pairs.has(e.para + '>' + e.de);
      const dx = x2 - x1, dy = y2 - y1, len = Math.hypot(dx, dy) || 1;
      const off = back ? 10 : 0, nx = -dy / len * off, ny = dx / len * off;
      // sai e chega na borda do retângulo
      const clip = (x, y, tx, ty) => { const ux = tx - x, uy = ty - y; const t = Math.min(Math.abs((nw / 2) / (ux || 1e-9)), Math.abs((nh / 2) / (uy || 1e-9))); return [x + ux * t, y + uy * t]; };
      const [sx, sy] = clip(x1 + nx, y1 + ny, x2 + nx, y2 + ny), [ex, ey] = clip(x2 + nx, y2 + ny, x1 + nx, y1 + ny);
      const mx = (sx + ex) / 2 + nx * 1.6, my = (sy + ey) / 2 + ny * 1.6;
      const label = SHORT_ACTION[e.acao] || humanize(e.acao).toLowerCase();
      const active = current && e.de === current;
      labels.push(`<text class="edge-label ${active ? 'edge-label-active' : ''}" x="${mx.toFixed(1)}" y="${(my + 3.5).toFixed(1)}" text-anchor="middle">${esc(label)}</text>`);
      return `<g class="edge ${active ? 'edge-active' : ''}"><title>${esc(rotulo('acoes', e.acao))}: ${esc(est(name, e.de))} → ${esc(est(name, e.para))}</title><path d="M${sx.toFixed(1)},${sy.toFixed(1)} Q${mx.toFixed(1)},${my.toFixed(1)} ${ex.toFixed(1)},${ey.toFixed(1)}" marker-end="url(#arrow-${name})"/></g>`;
    }).join('');
    const nodeSvg = states.map(s => { const x = padX + pos[s][0] * W, y = padY + pos[s][1] * H; const nome = est(name, s).replace(/\s*\(.*\)$/, ''); const words = nome.split(' '); const lines = []; let line = ''; for (const w of words) { if ((line + ' ' + w).trim().length > 18) { lines.push(line.trim()); line = w; } else line += ' ' + w; } lines.push(line.trim()); return `<g class="node ${FINAL_STATES.has(s) ? 'node-final' : ''} ${s === current ? 'node-current' : ''}"><title>${esc(est(name, s))}</title><rect x="${x}" y="${y}" width="${nw}" height="${nh}" rx="10"/>${lines.slice(0, 2).map((l, i) => `<text x="${x + nw / 2}" y="${y + nh / 2 + (i - (Math.min(lines.length, 2) - 1) / 2) * 14 + 4}" text-anchor="middle">${esc(l)}</text>`).join('')}</g>`; }).join('');
    const width = padX * 2 + (cols - 1) * W + nw, height = padY * 2 + (nrows - 1) * H + nh;
    return `<svg class="machine-svg" viewBox="0 0 ${width} ${height}" role="img" aria-label="Diagrama da máquina de estados: ${esc(MACHINE_TITLES[name] || humanize(name))}" style="width:100%;max-width:${Math.round(width*1.15)}px;min-width:${Math.min(width, 640)}px"><defs><marker id="arrow-${name}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z"/></marker></defs>${edgeSvg}${nodeSvg}${labels.join('')}</svg>`;
  }
  async function renderMachines(){
    const data=await api('/maquinas',{noPersona:true});
    // Estado atual do caso/quinhão selecionado nesta sessão, para destacar no diagrama.
    const current = {};
    if (state.sandbox) {
      const who = state.mode === 'sandbox' ? { headers: { 'X-Persona': 'ana' } } : {};
      if (state.caseId) { try { current.caso = (await api('/casos/' + state.caseId, who)).estado; } catch { /* sem acesso: sem destaque */ } }
      if (state.quinhaoId) { try { current.quinhao = (await api('/quinhoes/' + state.quinhaoId, who)).estado; } catch { /* idem */ } }
    }
    const notes = { caso: 'De qualquer estado ativo, a prova de vida do titular leva a “Revogado”.', quinhao: 'Até “Pronto”, uma contestação leva a “Contestado”; a prova de vida leva a “Revogado”.' };
    const cards=Object.entries(data).map(([name,rows])=>`<div class="card"><div class="card-head"><div><h2>${esc(MACHINE_TITLES[name] || humanize(name))}</h2>${current[name] ? `<p>Destacado: estado atual do ${name === 'caso' ? 'caso' : 'quinhão'} desta sessão (${esc(est(name, current[name]))}).</p>` : ''}</div></div><div class="machine-scroll">${machineSvg(name, rows, current[name])}</div>${notes[name] ? `<p class="help-text">${esc(notes[name])}</p>` : ''}<details><summary>Ver como lista (${rows.length} transições)</summary><div class="machine-list">${rows.map(r=>`<div class="machine-row"><span>${esc(est(name, r.de))}</span><small>${esc(rotulo('acoes', r.acao))} →</small><span>${esc((r.para||[]).map(x=>est(name, x)).join(' / '))}</span></div>`).join('')}</div></details></div>`).join('');
    return shell('Máquinas de estados','Transições permitidas pelas regras do sistema. Nada muda de estado fora delas.',`<div class="machine-legend"><span class="legend-item"><i class="lg-node"></i>Estado</span><span class="legend-item"><i class="lg-final"></i>Estado final</span><span class="legend-item"><i class="lg-current"></i>Estado atual</span></div>${cards}`,'machines','Transparência');
  }
  async function renderCases(){
    const rows=await api('/casos');
    if(!rows.length) return shell('Lista de casos','Protocolos acessíveis à equipe.', `<div class="card">${emptyState('Nenhum caso registrado', 'Os casos aparecem aqui depois que alguém comunica um falecimento.', '', '', 'list')}</div>`,'cases');
    const count = k => rows.filter(c => c.estado === k).length;
    const kp = `<div class="kpis"><div class="kpi accent"><span>Casos</span><strong>${rows.length}</strong></div><div class="kpi"><span>Em partilha</span><strong>${count('EM_PARTILHA')}</strong></div><div class="kpi"><span>Aguardando confirmações</span><strong>${count('AGUARDANDO_CONFIRMACOES') + count('COMUNICADO')}</strong></div><div class="kpi"><span>Suspensos ou em análise</span><strong>${count('SUSPENSO') + count('ANALISE_HUMANA')}</strong></div></div>`;
    const table = `<div class="card"><div class="table-wrap" tabindex="0" role="region" aria-label="Casos"><table class="cases-table"><thead><tr><th>Protocolo</th><th>Titular</th><th>Situação</th><th></th></tr></thead><tbody>${rows.map(c=>`<tr><td><strong>${esc(c.protocolo)}</strong></td><td>${esc(cleanName(personName(c.titular)))}</td><td>${badge(est('caso', c.estado), ['ENCERRADO','ARQUIVADO','REVOGADO'].includes(c.estado) ? 'muted' : c.estado === 'SUSPENSO' ? 'warning' : 'info')}</td><td class="align-right">${button('Acompanhar','teamCase:'+c.id,'outline')}</td></tr>`).join('')}</tbody></table></div></div>`;
    return shell('Lista de casos','Todos os protocolos desta demonstração.', kp + table,'cases');
  }
  function tourPage(route,persona){
    if(route.includes('/mercado'))return 'market';
    if(route.includes('/regras')||route.includes('/motor/'))return 'rules';
    if(route.includes('/auditoria')||route.includes('adulteracao'))return 'audit';
    if(route.includes('/analista')||route.includes('/revisao')||route.includes('/decisao')||route.includes('/arquivamento'))return 'analyst';
    if(route.includes('/executar'))return 'executor';
    if(route.includes('/confirmacoes')||route.includes('/recusas'))return 'guardian';
    if(route.includes('/contestacoes'))return 'contest';
    if(route.includes('/titular'))return 'owner';
    if(route.includes('/eventos'))return 'reportDeath';
    if(route.includes('/caixa-de-entrada'))return 'inbox';
    if(route.includes('/acesso'))return 'access';
    if(route.includes('/simulacao')||route.includes('/quinhoes/'))return 'myShares';
    return 'demo';
  }

  async function buildPage() {
    if (!allowedPage(state.page) || (!state.sandbox && !isPublicPage(state.page))) state.page = profileHome();
    switch (state.page) {
      case 'home': return renderLanding();
      case 'login': return renderLogin();
      case 'services': return renderServices();
      case 'faq': return renderFaq();
      case 'reportDeath': return renderReportDeath();
      case 'publicBeneficiary': return renderPublicBeneficiary();
      case 'access': return renderAccess();
      case 'inbox': return renderInbox();
      case 'myShares': return renderMyShares();
      case 'quinhao': return renderQuinhao(state.quinhaoId);
      case 'simulation': return renderSimulation(state.quinhaoId);
      case 'owner': return renderOwner();
      case 'guardian': return renderGuardian();
      case 'protocol': return renderCasePage('protocol');
      case 'contest': return renderContest();
      case 'assessor': return renderAssessor();
      case 'analyst': return renderAnalyst();
      case 'executor': return renderExecutor();
      case 'audit': return renderAudit();
      case 'rules': return renderRules();
      case 'machines': return renderMachines();
      case 'cases': return renderCases();
      case 'demo': return renderDemo();
      case 'market': return renderMarket();
      default: return renderLanding();
    }
  }

  function errorPage(error) {
    if (error.status === 403) {
      const sandboxHelp = state.mode === 'sandbox' ? `<p>Na demonstração, troque a pessoa no seletor “Você está vendo como” ou use “Comece aqui”.</p><div class="form-actions">${button('Ver a demonstração guiada', 'demo', 'dark')}</div>` : '';
      return shell('Esta tela não é deste perfil', 'O perfil atual não tem acesso a esta informação.', `<div class="card"><div class="notice warning"><span class="notice-icon">!</span><div>${esc(error.message)}</div></div>${sandboxHelp}<div class="form-actions">${button('Voltar ao início', 'home', 'outline')}</div></div>`, state.page);
    }
    if (error.status === 404) return shell('Não encontrado', 'O item procurado não existe neste ambiente.', `<div class="card"><div class="notice warning"><span class="notice-icon">!</span><div>${esc(error.message)}</div></div><div class="form-actions">${button('Voltar ao início', 'home', 'outline')}</div></div>`, state.page);
    return shell('Não foi possível carregar esta página', 'Confira sua conexão e tente de novo em instantes.', `<div class="card"><div class="notice danger"><span class="notice-icon">!</span><div>${esc(error.message)}</div></div><div class="form-actions">${button('Tentar novamente', 'refresh', 'dark')}${button('Voltar ao início', 'home', 'outline')}</div></div>`, state.page);
  }
  let lastRenderedPage = '';
  async function render() {
    const root = $('#mainContent');
    const changed = state.page !== lastRenderedPage || state.scrollTop;
    root.innerHTML = '<div class="page-loading"><span class="loader"></span><span>Carregando informações…</span></div>';
    try { if(!allowedPage(state.page)||(!state.sandbox&&!isPublicPage(state.page)))state.page=profileHome();alignTeamPersona();if(state.refusal&&state.refusal.page!==state.page)state.refusal=null;saveState();syncHistory();updateHeader(); root.innerHTML = await buildPage(); }
    catch (error) {
      if (error.status === 410 && state.sandbox) { explainError(error); return; }
      root.innerHTML = errorPage(error);
      if (![403, 404].includes(error.status)) toast(error.message, 'error');
    }
    if (state.mode !== 'sandbox') {
      $$('[data-page], [data-action]', root).forEach(el => {
        const name = el.dataset.page || el.dataset.action?.split(':')[0];
        if (name === 'demo' || name === 'caseAssessor' || (pages.some(p => p.id === name) && !allowedPage(name))) el.hidden = true;
      });
    }
    renderTourPanel();
    root.focus({ preventScroll: true });
    if (changed && typeof window.scrollTo === 'function') window.scrollTo(0, 0);
    lastRenderedPage = state.page; state.scrollTop = false;
    const caseSelect = $('#caseSelect');
    if (caseSelect) caseSelect.addEventListener('change', () => { state.caseId = Number(caseSelect.value); saveState(); render(); });
    const jump = $('#sideJump');
    if (jump) jump.addEventListener('change', () => openPage(jump.value));
    const score = $('#facialScore'); if (score) score.addEventListener('input', () => { $('#facialValue').textContent = fmtDec(score.value); });
    if ($('#beneficiaryRows')) updateBeneficiaryRows();
    const deceased = $('#deceased'); const reporterSelect = $('#eventReporter'); const eventDoc = $('#eventDoc');
    if (deceased) {
      deceased.addEventListener('change', () => {
        state.reportDeathDraft = { titular: deceased.value, reporter: '' };
        render();
      });
    }
    if (reporterSelect) {
      reporterSelect.addEventListener('change', () => {
        state.reportDeathDraft = { ...(state.reportDeathDraft || {}), reporter: reporterSelect.value };
        render();
      });
    }
    if (deceased && eventDoc) {
      const index = state.docs.findIndex(doc => doc.sobre === deceased.value && doc.tipo === 'atestado_obito');
      if (index >= 0) eventDoc.value = String(index);
    }
  }

  async function testLogin(role, key) {
    if (!roleInfo[role] || !roleInfo[role].keys.includes(key)) throw new Error('Conta de teste indisponível para este perfil.');
    if (!state.sandbox && !await createSandbox(true, 'home', false)) return;
    if (!state.personas.some(p => p.chave === key)) throw new Error('Pessoa indisponível nesta sessão.');
    state.mode = 'portal'; state.role = role; state.persona = key; state.accountEmail = 'teste:' + key;
    state.caseId = null; state.quinhaoId = null; state.docs = []; state.tour = null;
    const r = roleInfo[role];
    state.page = r.pages.includes(state.loginTarget) ? state.loginTarget : r.home;
    state.loginTarget = '';
    toast(`Você entrou como ${cleanName(personName(key))} (conta de teste).`, 'success');
  }

  async function doAction(action, element) {
    const [name, ...parts] = action.split(':');
    try {
      if (name === 'login') return openLogin(parts[0], parts[1] || '');
      if (name === 'authView') { state.authView=parts[0]==='register'?'register':'login'; return render(); }
      if (name === 'closeRefusal') { state.refusal = null; const slot = $('#refusalSlot'); if (slot) slot.innerHTML = ''; return; }
      if (name === 'copy') { const value = parts.join(':'); try { await navigator.clipboard.writeText(value); toast('Copiado.', 'success'); } catch { toast(value, 'info'); } return; }
      if (name === 'addBeneficiary' && state.page==='owner') { $('#beneficiaryRows').insertAdjacentHTML('beforeend',beneficiaryRow()); updateBeneficiaryRows(); return; }
      if (name === 'removeBeneficiary' && state.page==='owner') { const rows=$$('[data-beneficiary-row]'); if(rows.length>1) element.closest('[data-beneficiary-row]').remove(); updateBeneficiaryRows(); return; }
      if (name === 'exitPortal') { state.mode = 'portal'; state.role = ''; state.accountEmail=''; state.page = 'home'; state.caseId = null; state.quinhaoId = null; state.tour = null; saveState(); return render(); }
      if (name === 'demo') return enterDemo();
      if (name === 'startDemo') { await enterDemo(); const anchor = $('#comeceAqui'); anchor?.scrollIntoView?.({ behavior: 'smooth', block: 'start' }); return; }
      if (name === 'tourStart' || name === 'tourRestart') return runTourStep(parts[0], true);
      if (name === 'tourNext') return runTourStep(parts[0], false);
      if (name === 'tourHide') { if (state.tour) state.tour.oculto = true; saveState(); renderTourPanel(); return; }
      if (name === 'tourShow') { if (state.tour) state.tour.oculto = false; saveState(); renderTourPanel(); return; }
      if (name === 'testLogin') { await testLogin(parts[0], parts[1]); saveState(); return render(); }
      if (pages.some(p => p.id === name) && !allowedPage(name)) return openPage(name);
      if (state.mode !== 'sandbox' && ['createSandbox','switchPersona','caseAssessor','advanceClock','resetClock','checkInactivity','runActiveSearch','cleanSandboxes','verifyAudit','tamperAudit','anchorAudit','ownerAs'].includes(name)) throw new Error('Ação disponível apenas no sandbox.');
      switch (name) {
        case 'createSandbox': if (!window.confirm('Criar uma nova sandbox? O ambiente atual será substituído nesta sessão.')) return; await createSandbox(); return;
        case 'services': state.page = 'services'; break;
        case 'refresh': break;
        case 'switchPersona': state.persona = parts[0]; saveState(); updateHeader(); toast(`Agora você está vendo como ${cleanName(personName(state.persona))}.`); state.page = pageForPersona(state.persona); break;
        case 'ownerAs': state.persona = parts[0]; break;
        case 'openQuinhao': state.quinhaoId = Number(parts[0]); saveState(); state.page = 'quinhao'; break;
        case 'loadSimulation': state.quinhaoId = Number(parts[0]); state.page = 'simulation'; break;
        case 'sendDocument': {
          const id = Number(parts[0]); const doc = state.docs[Number(parts[1])];
          await api(`/quinhoes/${id}/documentos`, { method: 'POST', body: { documento: cleanDoc(doc) } });
          toast('Documento enviado para análise.', 'success'); state.quinhaoId = id; state.page = 'quinhao'; break;
        }
        case 'proofOfLife': {if(!window.confirm('Confirma que está vivo? Um caso sucessório aberto será revogado e nada será transferido.'))return;const r=await api('/titular/prova-de-vida',{method:'POST',body:{}});toast(r.caso_revogado?'Prova de vida registrada. Caso #'+r.caso_revogado+' revogado.':'Confirmação de vida registrada.','success');state.page='owner';break;}
        case 'revokeInstruction': if(!window.confirm('Cancelar a sucessão? A instrução vigente será revogada e ninguém receberá nada por ela até você criar outra. O histórico continua guardado.'))return; await api('/titular/instrucoes/revogar', { method: 'POST', body: {} }); toast('Sucessão cancelada. Crie uma nova quando quiser.', 'success'); state.page = 'owner'; break;
        case 'caseAssessor':
          state.persona = 'carlos'; state.page = 'protocol'; break;
        case 'completeEvent': {
          const id = Number(parts[0]), index = Number(parts[1]);
          if (!Number.isSafeInteger(id) || id <= 0 || id !== state.caseId) throw new Error('Protocolo inválido. Atualize a página.');
          const c = await api('/casos/' + id);
          const doc = state.docs[index];
          if (!c.pode_enviar_documentos_evento || !doc?.assinatura_confere || doc.sobre !== c.titular_chave || !c.documentos_evento_faltando.includes(doc.tipo)) throw new Error('Este documento não está disponível para envio nesta etapa.');
          await api('/casos/' + id + '/documentos', { method: 'POST', body: { documento: cleanDoc(doc) } });
          toast('Documento enviado. O estado do protocolo foi atualizado.', 'success'); break;
        }
        case 'confirmEvent':
        {
          const id = Number(parts[0]);
          if (!Number.isSafeInteger(id) || id <= 0 || id !== state.caseId) throw new Error('Protocolo inválido. Atualize a página.');
          const c = await api('/casos/' + id);
          if (!c.pode_manifestar) throw new Error('O perfil atual não pode se manifestar nesta etapa.');
          if (!window.confirm('Confirmar o falecimento? Cada guardião se manifesta uma única vez.')) return;
          await api('/casos/' + id + '/confirmacoes', { method:'POST',body:{} });
          toast('Confirmação registrada.', 'success'); state.page = 'guardian'; break;
        }
        case 'execute': {
          const key = `ui-${crypto.randomUUID()}`;
          await api(`/quinhoes/${parts[0]}/executar`, { method: 'POST', body: {}, headers: { 'Idempotency-Key': key } });
          toast('Execução registrada na sandbox.', 'success'); state.page = 'executor'; break;
        }
        case 'advanceClock': {
          const days = Number(parts[0]); await api('/demo/relogio/avancar', { method: 'POST', body: { dias: days } }); toast(`Relógio avançado em ${days} dia(s).`, 'success'); state.page = 'demo'; break;
        }
        case 'resetClock': {
          const result = await api('/demo/relogio/voltar', { method: 'POST', body: {} }); toast(result.mensagem || 'Relógio atualizado.', 'success'); state.page = 'demo'; break;
        }
        case 'checkInactivity': {
          const result = await api('/sistema/verificar-inatividade', { method: 'POST', body: {}, noPersona: true }); const n = (result.alertas_abertos || []).length ?? 0; toast(`${n} pedido(s) de prova de vida aberto(s). Nada é transferido por inatividade.`, 'success'); state.page = 'demo'; break;
        }
        case 'runActiveSearch': {
          const result = await api('/sistema/busca-ativa', { method: 'POST', body: {}, noPersona: true }); toast(`${result.buscas_abertas ?? 0} busca(s) ativa(s) aberta(s).`, 'success'); state.page = 'assessor'; break;
        }
        case 'cleanSandboxes': {
          const result = await api('/sistema/limpar-sandboxes', { method: 'POST', body: {}, noSandbox: true, noPersona: true }); toast(`${result.removidos} sandbox(es) expirada(s) removida(s).`, 'success'); state.page = 'demo'; break;
        }
        case 'verifyAudit': {
          const result = await api('/auditoria/verificar', { noPersona: true }); toast(result.integra ? 'A cadeia de hash está íntegra.' : `Adulteração detectada: quebra no evento #${result.quebra_no_seq}.`, result.integra ? 'success' : 'error'); state.page = 'audit'; break;
        }
        case 'tamperAudit': {
          const yes = window.confirm('Simular adulteração na trilha desta sandbox? Esta ação é intencional e altera um registro fictício.'); if (!yes) return;
          await api('/demo/simular-adulteracao', { method: 'POST', body: {}, noPersona: true }); toast('Adulteração simulada. Clique em “Verificar integridade” para ver a falha.', 'info'); state.page = 'audit'; break;
        }
        case 'printDossier': { const d=$('.dossier'); if(d)d.open=true; document.body.classList.add('print-dossier'); window.print(); setTimeout(()=>document.body.classList.remove('print-dossier'),500); return; }
        case 'anchorAudit': await api('/auditoria/ancorar', { method: 'POST', body: {} }); toast('Transação enviada à Sepolia. A confirmação na rede ainda está pendente.', 'info'); state.page = 'audit'; break;
        case 'useCode': {
          const code=parts[0];state.page='access';await render();const field=$('#accessCode');if(field){field.value=code;field.focus();}return;
        }
        case 'selectContest': state.caseId=Number(parts[0]);state.page='contest';break;
        case 'teamCase': state.caseId=Number(parts[0]);state.persona='carlos';state.page='protocol';break;
        case 'loadCora': {const r=await api('/regras/exemplo-C',{noPersona:true});$('#ruleYaml').value=r.yaml;return;}
        case 'marketAccept':
        case 'marketCancelProposal':
        case 'marketCancelOffer':
        case 'marketSettle': {
          if(!window.confirm('Confirma esta operação de mercado?'))return;
          const routes={marketAccept:'propostas/'+parts[0]+'/aceite',marketCancelProposal:'propostas/'+parts[0]+'/cancelamento',marketCancelOffer:'ofertas/'+parts[0]+'/cancelamento',marketSettle:'propostas/'+parts[0]+'/liquidacao'};
          await api('/mercado/'+routes[name],{method:'POST',body:{}});toast('Operação registrada.','success');break;
        }
        case 'marketCodes':{const rows=await api('/mercado/codigos',{noPersona:true});$('#marketCodes').innerHTML='<div class="data-list mt-12">'+rows.map(r=>'<div class="data-row"><span><strong>'+esc(r.codigo)+' · '+esc(MERCADO_REGRAS[r.nome]||humanize(r.nome))+'</strong><small class="data-detail">'+esc(r.motivo)+'</small></span></div>').join('')+'</div>';return;}
        case 'loadWallets': {
          const wallets = await api('/mercado/carteiras', { noPersona: true });
          const host = $('#walletList'); if (host) host.innerHTML = `<div class="table-wrap mt-12" tabindex="0" role="region" aria-label="Tabela de carteiras"><table><thead><tr><th>Carteira</th><th>Aprovação</th></tr></thead><tbody>${wallets.map((w, i) => `<tr><td>${copyChip(w.endereco)}</td><td>${badge(w.aprovada?'Aprovada':'Não aprovada',w.aprovada?'success':'warning')}${state.mode==='sandbox'&&state.personas.find(p=>p.chave===state.persona)?.tipo==='analista'?`<form data-form="walletApproval" data-address="${esc(w.endereco)}"><label class="sr-only" for="motivo-${i}">Motivo</label><input id="motivo-${i}" name="motivo" required placeholder="Motivo (ex.: cadastro_concluido)"><button type="submit" value="${w.aprovada?'false':'true'}" class="button button-outline">${w.aprovada?'Reprovar':'Aprovar'}</button></form>`:''}</td></tr>`).join('')}</tbody></table></div>`;
          return;
        }
        default: if (pages.some(p => p.id === name)) state.page = name; else return;
      }
      saveState(); await render();
    } catch (error) { explainError(error); }
  }

  function pageForPersona(key) {
    const p = state.personas.find(x => x.chave === key);
    if (!p) return 'home';
    if (key === 'pedro') return state.caseId ? 'protocol' : 'reportDeath';
    if (p.tela_inicial && (pages.some(x => x.id === p.tela_inicial))) return p.tela_inicial;
    if (p.tipo === 'assessor') return 'assessor';
    if (p.tipo === 'analista') return 'analyst';
    if (p.tipo === 'executor') return 'executor';
    if (p.tipo === 'auditor') return 'audit';
    if (OWNERS.includes(key)) return 'owner';
    if (['helena','rui','joana','beatriz','paolo','elena','bianchi'].includes(key)) return 'guardian';
    if (['sofia','luca','chiara','marco'].includes(key)) return 'access';
    return ['ines','otto'].includes(key)?'market':'services';
  }

  async function handleForm(form) {
    const fd = new FormData(form);
    const get = key => fd.get(key);
    try {
      switch (form.dataset.form) {
        case 'portalRegister':
        case 'portalLogin': {
          const email=normalizeEmail(get('email')), password=String(get('password')||'');
          const role=roleInfo[state.loginRole];
          const account=form.dataset.form==='portalRegister'
            ? await registerAccount(email,password,String(get('confirmation')||''),get('persona'),state.loginRole)
            : await authenticateAccount(email,password,state.loginRole);
          if (!state.sandbox && !await createSandbox(true, 'home', false)) return;
          if (!state.personas.some(p => p.chave === account.key)) throw new Error('Vínculo indisponível nesta sessão.');
          state.mode = 'portal'; state.role = account.role; state.persona = account.key; state.accountEmail=email;
          state.caseId = null; state.quinhaoId = null; state.docs = [];
          state.page = role.pages.includes(state.loginTarget) ? state.loginTarget : role.home;
          state.loginTarget = ''; toast(form.dataset.form==='portalRegister'?'Conta criada. Bem-vindo ao portal!':'Acesso autorizado.','success'); break;
        }
        case 'reportDeath': {
          state.reportDeathDraft = { titular: get('titular'), reporter: get('eventReporter') || '' };
          const doc = get('documentIndex') === null || get('documentIndex') === '' ? null : cleanDoc(state.docs[Number(get('documentIndex'))]);
          const extraDocs = fd.getAll('eventExtraDocs').map(i => cleanDoc(state.docs[Number(i)])).filter(Boolean);
          if (!doc || doc.tipo !== 'atestado_obito' || doc.sobre !== get('titular')) throw new Error('Selecione um atestado do titular.');
          const reporter = get('eventReporter');
          if (state.mode !== 'sandbox' && reporter !== state.persona) throw new Error('O comunicante deve ser o perfil atual.');
          if (!reportSourcesFor(get('titular')).includes(reporter)) throw new Error('Selecione um comunicante disponível.');
          const result = await api('/eventos', { method: 'POST', headers: { 'X-Persona': reporter }, body: { titular: get('titular'), jurisdicao_obito: get('jurisdicao_obito'), documentos: [doc, ...extraDocs] } });
          state.persona = reporter;
          state.caseId = result.caso_id; saveState(); toast(`Comunicado registrado. Protocolo ${result.protocolo}.`, 'success'); state.page = 'protocol'; break;
        }
        case 'publicBeneficiary': {
          const problem = validatePublicContact(get('nome'), get('data_nascimento'));
          const error = $('#publicError');
          if (problem) {
            const [field, message] = problem;
            if (error) { error.textContent = message; error.hidden = false; }
            const input = form.querySelector(`[name="${field}"]`); if (input) { input.setAttribute('aria-invalid', 'true'); input.focus(); }
            return;
          }
          if (error) { error.hidden = true; error.textContent = ''; }
          $$('[aria-invalid]', form).forEach(el => el.removeAttribute('aria-invalid'));
          const result = await api('/publico/sou-beneficiario', { method: 'POST', body: { nome: String(get('nome')).trim().replace(/\s+/g, ' '), data_nascimento: get('data_nascimento') }, noSandbox: true, noPersona: true });
          toast(result.mensagem, 'success'); form.reset(); return;
        }
        case 'access': {
          const raw = String(get('codigo')).trim().toUpperCase().replace(/\s+/g, '');
          const code = /^[0-9A-F]{6}$/.test(raw) ? raw.slice(0, 2) + '-' + raw.slice(2) : raw;
          const result = await api('/acesso', { method: 'POST', body: { codigo: code } });
          state.quinhaoId = result.quinhao_id; saveState(); toast('Código aceito. Você já pode acompanhar seu quinhão.', 'success'); state.page = 'quinhao'; break;
        }
        case 'identity': {
          const doc = cleanDoc(state.docs[Number(get('identityIndex'))]);
          const other = fd.getAll('otherDocs').map(i => cleanDoc(state.docs[Number(i)])).filter(Boolean);
          const id = Number(form.dataset.id);
          const result = await api(`/quinhoes/${id}/identidade`, { method: 'POST', body: { documento: doc, placar_facial_simulado: Number(get('facialScore')), outros_documentos: other } });
          toast(`Identidade enviada. Etapa atual: ${est('quinhao', result.estado)}.`, 'success'); state.quinhaoId = id; state.page = 'quinhao'; break;
        }
        case 'choice': {
          const id = Number(form.dataset.id); const saida = get('saida');
          if (!saida) throw new Error('Selecione uma forma de recebimento antes de confirmar.');
          await api(`/quinhoes/${id}/escolha`, { method: 'POST', body: { saida } });
          toast('Escolha registrada. A execução depende das demais condições.', 'success'); state.quinhaoId = id; state.page = 'quinhao'; break;
        }
        case 'newInstruction': {
          const guards = fd.getAll('guardioes');
          const indications = $$('[data-beneficiary-row]',form).map(row=>{
            const data = new FormData();
            $$('input,select,textarea',row).forEach(el=>{if(el.type!=='checkbox'||el.checked)data.append(el.name,el.value);});
            return {beneficiario:data.get('beneficiary'),percentual:Number(data.get('percent')),representante:data.get('representative')||null,observacao:data.get('individualNote')||null,canais:data.getAll('channel')};
          });
          validateIndications(indications,guards,state.personas);
          const creating = !$('#instructionCard')?.querySelector('h2')?.textContent.startsWith('Alterar');
          await api('/titular/instrucoes', {method:'POST',body:{indicacoes:indications,guardioes:guards,observacao:get('observacao')||null}});
          toast(creating ? 'Sucessão criada e registrada.' : 'Nova versão publicada e registrada.','success'); state.page='owner'; break;
        }
        case 'findContest': {
          const id = Number(get('caseId'));
          if (!Number.isSafeInteger(id) || id < 1) throw new Error('Informe um número de caso válido.');
          await api('/casos/' + id);
          state.caseId = id; state.page = 'contest'; break;
        }
        case 'contest': {
          if (!state.caseId) throw new Error('Nenhum caso selecionado.');
          await api(`/casos/${state.caseId}/contestacoes`, { method: 'POST', body: { motivo: get('motivo') } });
          toast('Contestação registrada.', 'success'); state.page = 'contest'; break;
        }
        case 'contact': {
          await api(`/quinhoes/${form.dataset.id}/contatos`, { method: 'POST', body: { canal: get('canal'), resultado: get('resultado'), nota: get('nota') || null } });
          toast('Tentativa de contato registrada.', 'success'); state.page = 'assessor'; break;
        }
        case 'review': {
          const actionButton = form.dataset.submitAction || 'concluir';
          await api(`/quinhoes/${form.dataset.id}/revisao`, { method: 'POST', body: { decisao: actionButton, justificativa: get('justificativa') } });
          toast('Revisão registrada.', 'success'); state.page = 'analyst'; break;
        }
        case 'decision': {
          await api(`/contestacoes/${form.dataset.id}/decisao`, { method: 'POST', body: { decisao: get('decisao'), justificativa: get('justificativa'), documento_externo: get('documento_externo') } });
          toast('Decisão da contestação registrada.', 'success'); state.page = 'analyst'; break;
        }
        case 'archive': {
          await api(`/casos/${form.dataset.id}/arquivamento`, { method: 'POST', body: { justificativa: get('justificativa'), documento_externo: get('documento_externo') } });
          toast('Caso arquivado.', 'success'); state.page = 'analyst'; break;
        }
        case 'guardianRefusal': {
          const id=Number(form.dataset.id);const c=await api('/casos/'+id);if(!c.pode_manifestar)throw new Error('Manifestação não permitida nesta etapa.');
          await api('/casos/'+id+'/recusas',{method:'POST',body:{motivo:String(get('motivo')).trim()}});toast('Discordância registrada.','success');state.page='guardian';break;
        }
        case 'auditFilter': state.auditCase=String(get('caseId')||'');break;
        case 'registerRule': {
          if(state.mode!=='sandbox')throw new Error('Disponível apenas no sandbox.');
          await api('/regras',{method:'POST',headers:{'X-Persona':'ana'},body:{yaml:get('yaml')}});state.persona='ana';toast('Jurisdição cadastrada.','success');break;
        }
        case 'marketPropose': await api('/mercado/ofertas/'+form.dataset.id+'/propostas',{method:'POST',body:{preco_por_cota_usd:Number(get('price'))}});toast('Proposta registrada.','success');break;
        case 'marketOffer': await api('/mercado/ofertas',{method:'POST',body:{cotas:Number(get('cotas'))}});toast('Oferta registrada.','success');break;
        case 'marketTransfer':{
          const payload={para:get('para'),cotas:Number(get('cotas'))};
          if(form.dataset.submitAction==='verify'){const r=await api('/mercado/verificar',{method:'POST',body:{...payload,de:get('de')}});$('#transferResult').innerHTML=renderDetails(r);return;}
          if(!window.confirm('Confirma a transferência de cotas?'))return;
          await api('/mercado/transferencias',{method:'POST',body:payload});toast('Transferência registrada.','success');break;
        }
        case 'marketSimulation':{
          const params=new URLSearchParams();for(const k of ['vendedor','cotas','preco_por_cota_usd'])if(get(k))params.set(k,get(k));
          const r=await api('/mercado/simulacao?'+params.toString());$('#marketResult').innerHTML=renderDetails(r);return;
        }
        case 'walletApproval':{
          if(!window.confirm('Confirma a alteração da aprovação?'))return;
          await api('/mercado/carteiras/'+encodeURIComponent(form.dataset.address)+'/aprovacao',{method:'POST',body:{aprovada:form.dataset.submitAction==='true',motivo:get('motivo')}});toast('Aprovação atualizada.','success');break;
        }
        case 'ruleSimulation': {
          const result = await api('/motor/simular', { method: 'POST', body: { jurisdicao_obito: get('jurisdicao_obito'), residencia: get('residencia'), idade: Number(get('idade')), valor_usd: Number(get('valor_usd')) }, noPersona: true });
          const host = $('#ruleResult'); if (host) host.innerHTML = renderRuleResult(result);
          toast('Simulação do motor concluída.', 'success'); return;
        }
      }
      saveState(); await render();
    } catch (error) { explainError(error); }
  }

  function restoreHash(){
    if(!window.location)return;
    const [page,id]=String(window.location.hash||'').replace(/^#\//,'').split('/');
    if(!page||!allowedPage(page)||!['quinhao','simulation',...pages.map(p=>p.id)].includes(page)||page==='demo'&&state.mode!=='sandbox')return;
    if(['quinhao','simulation'].includes(page)){if(!/^\d+$/.test(id||''))return;state.quinhaoId=Number(id);}
    state.page=page;
  }
  function syncHistory(){
    if(!window.history||!window.location)return;
    const path='#/'+state.page+(['quinhao','simulation'].includes(state.page)&&state.quinhaoId?'/'+state.quinhaoId:'');
    if(window.location.hash!==path)window.history[window.location.hash?'pushState':'replaceState'](null,'',path);
  }
  if(window.addEventListener)window.addEventListener('popstate',()=>{
    const [page,id]=String(window.location.hash||'').replace(/^#\//,'').split('/');
    if(page==='demo'&&state.mode!=='sandbox'||!allowedPage(page)||!['login','quinhao','simulation',...pages.map(p=>p.id)].includes(page)){state.page=profileHome();window.history.replaceState(null,'','#/'+state.page);render();return;}
    if(['quinhao','simulation'].includes(page)){if(!/^\d+$/.test(id||''))return;state.quinhaoId=Number(id);}
    state.page=page;render();
  });
  document.addEventListener('click', event => {
    const pageButton = event.target.closest('[data-page]');
    const actionButton = event.target.closest('[data-action]');
    // Um botão de ação dentro de um link de página (ex.: copiar) tem prioridade; no mesmo elemento, vale a página.
    if (pageButton && !(actionButton && actionButton !== pageButton && pageButton.contains(actionButton))) {
      event.preventDefault();
      openPage(pageButton.dataset.page);
      return;
    }
    if (actionButton) { event.preventDefault(); if(actionButton.disabled||actionButton.dataset.busy==='1')return;actionButton.dataset.busy='1';doAction(actionButton.dataset.action, actionButton).finally(()=>{actionButton.dataset.busy='';}); }
  });
  document.addEventListener('input',event=>{ if(event.target.matches('[name="percent"]') && event.target.closest('[data-beneficiary-row]')) updateBeneficiaryRows(); });
  document.addEventListener('change',event=>{
    if(event.target.matches('[name="beneficiary"]') && event.target.closest('[data-beneficiary-row]')){
      const row=event.target.closest('[data-beneficiary-row]');
      $('[name="representative"]',row).value='';
      updateBeneficiaryRows();
    }
    if(event.target.matches('#guardGrid input[name="guardioes"]')) updateGuardians();
  });
  document.addEventListener('submit', event => {
    const form = event.target.closest('form[data-form]'); if (!form) return;
    event.preventDefault();
    form.dataset.submitAction = event.submitter?.value || 'concluir';
    if(form.dataset.busy==='1') return;
    form.dataset.busy='1';
    const submit=event.submitter;
    if(submit) submit.disabled=true;
    handleForm(form).finally(()=>{form.dataset.busy='';if(submit && submit.isConnected)submit.disabled=false;});
  });
  $('#personaSelect').addEventListener('change', event => {
    if (state.mode !== 'sandbox') return;
    state.persona = event.target.value;
    if (state.page === 'reportDeath') state.reportDeathDraft = { ...(state.reportDeathDraft || { titular: 'antonio' }), reporter: event.target.value };
    saveState(); updateHeader(); state.page = pageForPersona(state.persona); render();
  });
  $('#newSandbox').addEventListener('click', () => {
    if (window.confirm('Criar uma nova sandbox? O ambiente atual será substituído nesta sessão.')) createSandbox();
  });
  $('#menuToggle').addEventListener('click', () => {
    state.menuOpen = !state.menuOpen; $('#mobileMenu').classList.toggle('hidden', !state.menuOpen); $('#menuToggle').setAttribute('aria-expanded', String(state.menuOpen));
  });
  function applyAccessibility() {
    document.body.classList.toggle('high-contrast',state.contraste);
    $('#contrastToggle').setAttribute('aria-pressed',String(state.contraste));
    document.documentElement.style.fontSize=(100+state.font*10)+'%';
    $('#fontUp').disabled=state.font>=4;
    $('#fontDown').disabled=state.font<=-2;
    storage.setItem('cd.contraste',String(state.contraste));
    storage.setItem('cd.font',String(state.font));
  }
  $('#contrastToggle').addEventListener('click',()=>{state.contraste=!state.contraste;applyAccessibility();});
  $('#fontUp').addEventListener('click',()=>{state.font=Math.min(4,state.font+1);applyAccessibility();});
  $('#fontDown').addEventListener('click',()=>{state.font=Math.max(-2,state.font-1);applyAccessibility();});
  applyAccessibility();

  loadSession().catch(error => {
    console.error('Falha ao iniciar o portal', error);
    const root = $('#mainContent');
    if (root) root.innerHTML = '<div class="container section"><div class="card"><h1>Não foi possível iniciar o portal</h1><p>' + esc(error.message) + '</p><p>Recarregue a página para tentar novamente.</p><button class="button button-dark" data-action="refresh">Tentar novamente</button></div></div>';
  });
})();
