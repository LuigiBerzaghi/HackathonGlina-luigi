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
    tourVisited: (()=>{try{return JSON.parse(storage.getItem('cd.tourVisited')||'{}')||{};}catch{return {};}})(),
    caseId: Number(storage.getItem('cd.caseId')) || null,
    quinhaoId: Number(storage.getItem('cd.quinhaoId')) || null,
    selectedQuinhao: null,
    docs: [],
    contraste: storage.getItem('cd.contraste') === 'true',
    font: Math.max(-2,Math.min(4,Number(storage.getItem('cd.font')) || 0)),
    menuOpen: false,
    reportDeathDraft: { titular: 'antonio', reporter: '' },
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
    { id: 'demo', label: 'Ambiente de demonstração', icon: '◇', group: 'Demonstração' },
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
      ['demo', 'Ambiente de demonstração', 'Sandbox, perfis, relógio e roteiro guiado.'],
    ]},
  ];

  const PUBLIC_PAGES = new Set(['home', 'services', 'faq', 'publicBeneficiary', 'login']);
  const roleInfo = {
    citizen: { label: 'Cidadão / beneficiário', description: 'Consulte comunicações, acesse seu processo de sucessão ou informe um falecimento.', keys: ['sofia','pedro','chiara','marco','luca','marta','paolo','ines','otto'], pages: ['access','inbox','myShares','quinhao','simulation','publicBeneficiary','reportDeath','protocol','contest','market'], home: 'services' },
    owner: { label: 'Titular', description: 'Organize suas instruções, beneficiários e pessoas de confiança.', keys: ['antonio','giulia'], pages: ['owner'], home: 'owner' },
    guardian: { label: 'Guardião', description: 'Acompanhe solicitações de confirmação e registre sua manifestação.', keys: ['helena','rui','joana','beatriz','paolo','elena','bianchi'], pages: ['guardian','protocol'], home: 'guardian' }
  };
  const activeRole = () => roleInfo[state.role] && state.sandbox ? roleInfo[state.role] : null;
  const allowedPage = page => page === 'demo' || (state.mode === 'sandbox' && state.sandbox) ||
    PUBLIC_PAGES.has(page) && (page !== 'publicBeneficiary' || !activeRole() || state.role === 'citizen') ||
    Boolean(activeRole()?.pages.includes(page));
  const visibleService = id => id !== 'demo' && allowedPage(id) && (state.mode === 'sandbox' || Boolean(activeRole()) || id === 'publicBeneficiary');
  const profileHome = () => activeRole()?.home || 'home';
  const roleNames = { citizen: 'Cidadão / beneficiário', owner: 'Titular', guardian: 'Guardião' };
  const SANDBOX_BOOTSTRAP_PAGES = new Set(['access', 'reportDeath']);
  const REPORT_DEATH_SOURCES = {
    antonio: ['pedro', 'carlos'],
    giulia: ['paolo', 'carlos'],
  };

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
    help: '<circle cx="12" cy="12" r="9"/><path d="M9 9a3 3 0 1 1 4 3c-1 1-1 2-1 3m0 3h.01"/>'
  };
  const glyph = name => '<svg class="portal-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + (shapes[name] || shapes.file) + '</svg>';
  const iconFor = page => glyph(({home:'home', services:'grid', access:'key', inbox:'mail', myShares:'owner', publicBeneficiary:'user', reportDeath:'file', owner:'owner', guardian:'shield', contest:'flag', assessor:'search', analyst:'file', executor:'arrow', market:'owner', audit:'shield', rules:'file', demo:'grid', faq:'help', protocol:'clock'})[page]);
  const oldIconFor = (page) => ({
    protocol: '▤', access: '⌑', inbox: '✉', myShares: '◫', publicBeneficiary: '○', reportDeath: '＋', owner: '⌂',
    guardian: '✓', contest: '⚑', assessor: '⌕', analyst: '▤', executor: '⇢', market: '◉', audit: '⌘', rules: '§', demo: '◇', faq: '?',
  }[page] || '▦');
  const personName = (key) => state.personas.find(p => p.chave === key)?.nome || key || '—';
  // A rota /demo/documentos acrescenta assinatura_confere apenas para exibição.
  // Essa propriedade não pertence ao conteúdo assinado e deve ser removida antes do envio.
  const cleanDoc = doc => { if (!doc) return doc; const { assinatura_confere, ...signed } = doc; return signed; };
  const personaOptions = () => state.personas.map(p => `<option value="${esc(p.chave)}" ${state.persona === p.chave ? 'selected' : ''}>${esc(p.nome)}${p.tipo !== 'cliente' ? ` · ${esc(p.tipo)}` : ''}</option>`).join('');
  const fmtUsd = value => Number(value || 0).toLocaleString('pt-BR', { style: 'currency', currency: 'USD', maximumFractionDigits: 2 });
  const fmtDate = value => value ? new Date(value).toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' }) : '—';
  const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const labels = {em_revisao:'Em revisão',prazo_contestacao:'Prazo de contestação',pede_documentos:'Pede documentos',atestado_obito:'Atestado de óbito',residencia_fiscal:'Residência fiscal',venda_secundario:'Venda no mercado secundário',analise_humana:'Análise humana',em_partilha:'Em partilha',evento_confirmado:'Evento confirmado',aguardando_confirmacoes:'Aguardando confirmações',instrucao_congelada:'Instrução congelada',certidao_registro_apostilada:'Certidão de registro apostilada',representante_legal:'Representante legal',vinculo:'Vínculo',custodia_menor:'Custódia para menor',portabilidade_propria:'Portabilidade para carteira própria',portabilidade_custodiante:'Portabilidade para custodiante',revisao_concluida:'Revisão concluída',prazo_vencido:'Prazo vencido',sem_contestacao_aberta:'Sem contestação aberta',caso_em_partilha:'Caso em partilha',saida_escolhida:'Saída escolhida',menor_em_custodia:'Menor em custódia',regras_de_transferencia:'Regras de transferência',enviar_identidade:'Enviar identidade',confirmacao:'Confirmação',recusa:'Discordância',negado:'Negado',cumprido:'Cumprido',faltando:'Pendente',aviso:'Atenção',prova_de_vida:'Prova de vida',contestar:'Contestar',cadastrar_regra:'Cadastrar regra',executar:'Executar',aceitar_proposta:'Aceitar proposta',substituida:'Substituída',revogada:'Revogada',nao_aprovada:'Não aprovada',liquidacao:'Liquidação'};
  const titleCase = s => {const v=String(s??'');const key=v.toLowerCase();if(key.startsWith('recusado:'))return 'Recusado: '+titleCase(v.slice(9));return labels[key]||v.replaceAll('_',' ').toLowerCase().replace(/^\S/,m=>m.toUpperCase());};
  const badge = (text, kind = '') => `<span class="pill ${kind}">${esc(text)}</span>`;
  const button = (text, action, kind = 'dark', extra = '') => `<button type="button" class="button button-${kind}" data-action="${esc(action)}" ${extra}>${text}</button>`;
  const emptyState = (title, text, action = '', label = '') => `<div class="empty-state"><div class="empty-icon">⌑</div><h3>${esc(title)}</h3><p>${esc(text)}</p>${action ? button(esc(label), action, 'dark') : ''}</div>`;
  const isPublicPage = page => PUBLIC_PAGES.has(page);
  const canBootstrapPage = page => SANDBOX_BOOTSTRAP_PAGES.has(page);
  const reportSourcesFor = titular => REPORT_DEATH_SOURCES[titular] || [];

  async function api(path, options = {}) {
    const headers = { ...(options.headers || {}) };
    if (state.sandbox && options.noSandbox !== true && !headers['X-Sandbox']) headers['X-Sandbox'] = state.sandbox;
    if (state.persona && options.noPersona !== true && !headers['X-Persona']) headers['X-Persona'] = state.persona;
    if (options.body !== undefined) headers['Content-Type'] = 'application/json';
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 20000);
    let response, text;
    try {
      response = await fetch(`/api${path}`, {
        method: options.method || 'GET', headers, signal: controller.signal,
        body: options.body === undefined ? undefined : JSON.stringify(options.body),
      });
      text = await response.text();
    } catch (error) {
      if (error.name === 'AbortError') throw new Error('O servidor demorou a responder. Confira o estado da operação antes de tentar novamente.');
      throw error;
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

  function toast(message, type = '') {
    const host = $('#toastRegion');
    const node = document.createElement('div');
    node.className = `toast ${type}`;
    node.textContent = message;
    host.appendChild(node);
    window.setTimeout(() => node.remove(), 4800);
  }
  function explainError(error) {
    let msg = error.message || 'Ocorreu um erro inesperado.';
    if (error.data?.regra) msg += ` · Regra: ${error.data.regra}`;
    if (error.data?.codigo_bloqueio != null) msg += ` · Código de bloqueio: ${error.data.codigo_bloqueio}`;
    if (error.status===410 && state.sandbox) { recoverExpiredSandbox().catch(e=>toast(e.message,'error')); return; }
    if (error.data?.pendentes?.length) msg += ` · Pendências: ${error.data.pendentes.join(', ')}`;
    toast(msg, 'error');
  }
  function saveState() {
    storage.setItem('cd.page',state.page);
    storage.setItem('cd.tourVisited',JSON.stringify(state.tourVisited));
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
      state.sandbox = data.sandbox;
      state.expiresAt = data.expira_em || ''; state.tourVisited={}; state.auditCase='';
      state.personas = data.personas || [];
      state.persona = 'pedro';
      state.caseId = null;
      state.quinhaoId = null;
      state.page = targetPage;
      state.docs = [];
      state.reportDeathDraft = { titular: 'antonio', reporter: '' };
      saveState();
      updateHeader();
      if (!quiet) toast('Sua sandbox foi criada. Os dados desta sessão são fictícios.', 'success');
      if (shouldRender) await render();
      return true;
    } catch (error) { explainError(error); return false; }
  }

  let recoveringSandbox=false;
  async function recoverExpiredSandbox() {
    if(recoveringSandbox)return;
    recoveringSandbox=true;
    const previous={mode:state.mode,role:state.role,persona:state.persona,accountEmail:state.accountEmail};
    state.sandbox='';state.expiresAt='';state.caseId=null;state.quinhaoId=null;saveState();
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
  function alignTeamPersona(){
    if(state.mode!=='sandbox'||!teamPages[state.page])return;
    const p=state.personas.find(x=>x.chave===state.persona);
    if(p?.tipo!==pageRoles[state.page]&&state.personas.some(x=>x.chave===teamPages[state.page]))state.persona=teamPages[state.page];
  }
  async function enterDemo() {
    state.mode = 'sandbox'; state.role = ''; state.accountEmail = '';
    if (!state.sandbox) { if (!await createSandbox(true, 'demo')) { state.mode = 'portal'; saveState(); } return; }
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
        if (['access','reportDeath','protocol','myShares','inbox'].includes(page)) return openLogin('citizen', page);
        if (page === 'owner') return openLogin('owner', page);
        if (page === 'guardian') return openLogin('guardian', page);
      }
      toast('Este serviço não está disponível para o perfil atual.', 'error');
      return;
    }
    state.page = page; saveState(); await render();
  }

  async function loadSession() {
    if (!state.sandbox) { state.role='';state.accountEmail='';state.mode='portal';if(!PUBLIC_PAGES.has(state.page)||state.page==='login')state.page='home';restoreHash();updateHeader(); await render(); return; }
    try {
      state.personas = await api('/demo/personas', { noPersona: true });
      if (!state.personas.some(p => p.chave === state.persona)) { state.persona = 'pedro'; state.role = ''; }
      if (state.mode === 'portal' && activeRole()) {
        const account=readAccounts()[state.accountEmail];
        if (!account || account.role!==state.role || account.key!==state.persona || !activeRole().keys.includes(state.persona)) {state.role='';state.accountEmail='';saveState();}
      }
      if (!allowedPage(state.page) || state.page==='login' || (['quinhao','simulation'].includes(state.page)&&!state.quinhaoId)) state.page=state.mode==='sandbox'?'demo':profileHome();
      restoreHash();updateHeader(); await render();
    } catch (error) {
      if(error.status===410){await recoverExpiredSandbox();return;}
      state.expiresAt=''; state.sandbox = ''; state.personas = []; state.caseId = null; state.quinhaoId = null; state.mode = 'portal'; state.role = ''; state.accountEmail=''; state.page = 'home'; saveState();
      updateHeader(); await render();
      toast('A sandbox anterior não está mais disponível. Crie uma nova para continuar.', 'error');
    }
  }

  function updateHeader() {
    const control = $('#personaControl');
    const ribbon = $('#demoRibbon');
    control.classList.toggle('hidden', !state.sandbox || state.mode !== 'sandbox');
    ribbon.hidden = !state.sandbox || state.mode !== 'sandbox';
    $('#portalAccount').hidden = state.mode === 'sandbox' || !activeRole();
    $('#portalAccount').textContent = activeRole() ? personName(state.persona) + ' · ' + activeRole().label : '';
    $('#exitPortal').hidden = !activeRole() && state.mode !== 'sandbox';
    $('#enterPortal').hidden = Boolean(activeRole()) || state.mode === 'sandbox';
    $('#sandboxEntry').textContent = state.mode === 'sandbox' ? 'Sandbox' : 'Entrar no sandbox';
    $$('footer [data-page]').forEach(el => { el.hidden = !allowedPage(el.dataset.page) || (el.dataset.page === 'demo' && state.mode !== 'sandbox'); });
    $$('[data-sandbox-only]').forEach(el=>{el.hidden=state.mode!=='sandbox';});
    $$('[data-portal-only]').forEach(el=>{el.hidden=state.mode==='sandbox';});
    $$('footer [data-footer-group]').forEach(group=>{group.hidden=!$$('[data-page]',group).some(link=>!link.hidden);});
    if (state.sandbox) {
      $('#personaSelect').innerHTML = personaOptions();
      $('#sandboxLabel').textContent = `Sandbox ${state.sandbox.slice(0, 8)} · perfil: ${personName(state.persona)}`;
    }
    $$('.nav-link').forEach(el => {const active=el.dataset.page===state.page;el.classList.toggle('active',active);if(active)el.setAttribute('aria-current','page');else el.removeAttribute('aria-current');});
  }

  function shell(title, description, content, selected = state.page, kicker = 'Portal de serviços') {
    const groups = ['Geral', 'Para o cidadão', 'Para o titular', 'Para o guardião', 'Equipe', 'Transparência', 'Demonstração'];
    const side = groups.map(group => {
      const items = pages.filter(p => p.group === group && (p.id !== 'demo' || state.mode === 'sandbox') && allowedPage(p.id));
      if (!items.length) return '';
      return `<div class="side-group"><h2>${group}</h2>${items.map(p => `<button data-page="${p.id}" class="${selected === p.id ? 'active' : ''}"><span class="side-icon">${iconFor(p.id)}</span>${p.label}</button>`).join('')}</div>${group === 'Geral' || group === 'Equipe' ? '<div class="side-divider"></div>' : ''}`;
    }).join('');
    return `<div class="container breadcrumb"><a href="#" data-page="home">Início</a> <span aria-hidden="true">›</span> ${esc(title)}</div>
      <div class="page-layout"><aside class="side-panel" aria-label="Menu de serviços">${side}</aside>
      <section class="content-column"><header class="page-heading"><div class="eyebrow">${esc(kicker)}</div><h1>${esc(title)}</h1><p>${esc(description)}</p></header>${content}</section></div>`;
  }

  function renderLanding() {
    if (state.mode === 'sandbox' && state.sandbox) {
      const shortcuts = [['demo','Configurar sandbox','Alterne identidades, consulte roteiros e controle os prazos.'],['services','Catálogo de serviços','Explore todas as etapas e papéis.'],['reportDeath','Comunicar falecimento','Abra um processo de exemplo.'],['audit','Auditoria','Confira registros e integridade.']];
      return shell('Início do sandbox','Ambiente de testes isolado. Explore as jornadas das famílias Almeida e Moretti.', '<div class="service-grid service-grid-quick">'+shortcuts.map(([id,title,desc])=>'<button class="service-card" data-page="'+id+'"><span class="service-icon">'+iconFor(id)+'</span><span><h3>'+title+'</h3><p>'+desc+'</p><span class="card-arrow">Acessar →</span></span></button>').join('')+'</div>','home','Demonstração');
    }
    if (activeRole()) {
      return shell('Início · '+activeRole().label,'Acompanhe suas solicitações e acesse os serviços disponíveis.', '<div class="card"><h2>Bem-vindo, '+esc(personName(state.persona))+'</h2><p>Consulte sua área de atendimento.</p><div class="form-actions">'+button('Acessar meus serviços','services','dark')+button('Ir para minha área',profileHome(),'outline')+'</div></div>','home');
    }
    const roles = [['citizen','user','Sou cidadão / beneficiário'],['owner','owner','Sou titular'],['guardian','shield','Sou guardião']];
    const steps = [['file','Comunicação','1–2 dias','Protocolo e validação inicial do atestado de óbito.'],['shield','Confirmação','2–7 dias','Dois de três guardiões independentes; o comunicante não confirma o próprio evento.'],['search','Verificação e análise','3–10 dias','Verificação de identidade, vínculo e documentos; revisão humana quando exigida.'],['clock','Contestação','15 ou 30 dias','Prazo obrigatório conforme a regra aplicada. Divergências suspendem a liberação.'],['arrow','Conclusão','1–3 dias','Execução somente após todas as autorizações; portabilidade ou resgate quando permitidos.']];
    return `<section class="portal-hero"><div class="container portal-hero-inner"><div class="portal-hero-copy"><div class="eyebrow">Portal de sucessão digital</div><h1>Proteja o futuro.<br>Acompanhe cada etapa.</h1><p>Um caminho claro para registrar beneficiários, comunicar um falecimento e acompanhar processos de sucessão.</p><h2>Entrar como</h2><div class="portal-role-grid">${roles.map(([id,icon,label]) => `<button class="portal-role" data-action="login:${id}">${glyph(icon)}<span>${label}</span><span class="role-arrow" aria-hidden="true">›</span></button>`).join('')}</div><button class="portal-report" data-action="login:citizen:reportDeath">${glyph('file')} Comunicar falecimento <span aria-hidden="true">→</span></button></div><div class="portal-hero-art" aria-hidden="true"><svg viewBox="0 0 400 330" fill="none"><rect x="78" y="38" width="244" height="255" rx="28" fill="#e5eeeb" opacity=".12"/><rect x="112" y="69" width="176" height="192" rx="16" fill="#e9f3ee" opacity=".95"/><path d="M144 113h112M144 139h82M144 165h96M144 191h60" stroke="#557b76" stroke-width="7" stroke-linecap="round"/><circle cx="283" cy="228" r="64" fill="#e6b94d"/><path d="M283 184l-34 14v27c0 22 16 35 34 43 18-8 34-21 34-43v-27z" fill="#123f44"/><path d="m267 225 11 11 23-25" stroke="white" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"/><circle cx="87" cy="254" r="26" fill="#fff" opacity=".12"/><path d="M54 81h36M72 63v36" stroke="#e6b94d" stroke-width="3" stroke-linecap="round"/></svg></div></div></section>
      <section class="container portal-info" aria-label="Orientações"><article>${glyph('user')}<h2>Beneficiários</h2><p>Recebeu um código ou acredita ter sido indicado? Encontre o caminho para verificar sua identidade e acompanhar o processo.</p><button data-page="publicBeneficiary" class="portal-link">Acho que sou beneficiário →</button></article><article>${glyph('owner')}<h2>Titulares</h2><p>Registre e revise suas instruções de sucessão, indique beneficiários e escolha pessoas de confiança.</p><button data-action="login:owner" class="portal-link">Minha sucessão →</button></article><article>${glyph('clock')}<h2>Prazos e segurança</h2><p><strong>22 a 52 dias corridos estimados</strong> em casos simples, incluindo 15 ou 30 dias de contestação. Nada é transferido automaticamente.</p><button data-page="faq" class="portal-link">Entenda as etapas →</button></article></section>
      <section class="section portal-journey"><div class="container"><div class="section-head"><div><div class="section-kicker">Entenda o processo</div><h2>Como funciona</h2><p>Cinco etapas. Os prazos de atendimento são estimativas de planejamento, não garantias; o prazo de contestação segue a regra aplicável.</p></div></div><div class="portal-steps">${steps.map(([icon,title,prazo,desc],i)=>`<article><div class="step-icon">${glyph(icon)}<span>${i+1}</span></div><h3>${title}</h3><span class="step-time">${prazo}</span><p>${desc}</p></article>`).join('')}</div><div class="notice warning mt-16"><span class="notice-icon">ⓘ</span><div><strong>Segurança jurídica em primeiro lugar.</strong> O registro não substitui a legislação nem a análise jurídica. Casos de menores, conflitos e documentos pendentes podem exigir atendimento adicional.</div></div></div></section>`;
  }

  const profileNames = {antonio:'António Almeida',giulia:'Giulia Moretti',sofia:'Sofia Almeida',pedro:'Pedro Almeida',chiara:'Chiara Moretti',marco:'Marco Bellini (representante legal)',luca:'Luca Moretti',marta:'Marta Almeida',paolo:'Paolo Moretti',ines:'Inês Duarte',otto:'Otto Brandt',helena:'Helena Almeida',rui:'Rui Costa',joana:'Joana Prates',beatriz:'Beatriz Lemos',elena:'Elena Ricci',bianchi:'Dr. Bianchi'};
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
    if (!roleInfo[role]?.keys.includes(key)) throw new Error('Selecione um vínculo disponível para este perfil.');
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
  function renderLogin() {
    const role = roleInfo[state.loginRole] || roleInfo.citizen;
    const registering = state.authView === 'register';
    const reporting = state.loginTarget === 'reportDeath';
    const keys = reporting ? role.keys.filter(key => ['pedro','paolo'].includes(key)) : role.keys;
    return `<section class="portal-login"><div class="container login-layout"><div><div class="section-kicker">Acesso ao portal</div><h1>${esc(reporting ? 'Comunicar falecimento' : role.label)}</h1><p>${esc(role.description)}</p><div class="notice"><div><strong>Proteção de acesso</strong><br>Utilize suas credenciais para acessar os serviços vinculados ao seu perfil. Não compartilhe senhas nem códigos.</div></div><button class="portal-link mt-16" data-page="home">← Voltar para a página inicial</button></div><div class="card login-card"><h2>${registering?'Criar conta':'Identifique-se'}</h2><p class="muted small">${registering?'Preencha os dados para criar seu acesso.':'Informe seu e-mail e senha para continuar.'}</p><div class="login-tabs">${Object.entries(roleInfo).map(([id,r])=>`<button type="button" data-action="login:${id}" aria-pressed="${state.loginRole===id}" class="${state.loginRole===id?'selected':''}">${esc(r.label)}</button>`).join('')}</div><form data-form="${registering?'portalRegister':'portalLogin'}"><div class="field"><label for="loginEmail">E-mail</label><input id="loginEmail" name="email" type="email" required maxlength="160" autocomplete="username" placeholder="usuario@cartorio.test"></div><div class="field mt-12"><label for="loginPassword">Senha</label><input id="loginPassword" name="password" type="password" required minlength="8" maxlength="128" autocomplete="${registering?'new-password':'current-password'}" placeholder="Mínimo de 8 caracteres"></div>${registering?`<div class="field mt-12"><label for="confirmPassword">Confirmar senha</label><input id="confirmPassword" name="confirmation" type="password" required minlength="8" maxlength="128" autocomplete="new-password"></div><div class="field mt-12"><label for="loginPersona">Vínculo de atendimento</label><select required id="loginPersona" name="persona"><option value="">Selecione um vínculo</option>${keys.map(k=>`<option value="${k}">${esc(profileNames[k] || k)}</option>`).join('')}</select><small>O vínculo identifica os serviços disponíveis neste ambiente de teste.</small></div>`:''}<div class="form-actions"><button type="submit" class="button button-dark button-block">${registering?'Cadastrar':'Entrar no portal'} ${glyph('arrow')}</button></div></form><div class="login-switch"><span>${registering?'Já tem uma conta?':'Ainda não tem uma conta?'}</span> <button class="portal-link" data-action="authView:${registering?'login':'register'}">${registering?'Entrar':'Criar conta'}</button></div><p class="help-text mt-12">Acesso local de teste: use e-mail terminado em .test e uma senha exclusiva, sem dados pessoais. Não há verificação de identidade ou recuperação de senha por e-mail.</p></div></div></section>`;
  }

  function renderServices() {
    if (!activeRole() && state.mode !== 'sandbox') {
      const entries = Object.entries(roleInfo).map(([id,r]) => `<button class="service-list-item" data-action="login:${id}"><span class="service-list-icon">${glyph(id==='guardian'?'shield':id==='owner'?'owner':'user')}</span><span class="service-list-copy"><strong>${esc(r.label)}</strong><small>${esc(r.description)}</small></span><span class="service-list-arrow">›</span></button>`).join('');
      return shell('Serviços disponíveis','Escolha seu perfil para acessar os serviços do portal.',`<div class="card"><div class="service-list">${entries}<button class="service-list-item" data-action="login:citizen:reportDeath"><span class="service-list-icon">${glyph('file')}</span><span class="service-list-copy"><strong>Comunicar falecimento</strong><small>Inicie um comunicado e acompanhe seu protocolo.</small></span><span class="service-list-arrow">›</span></button></div></div>`,'services');
    }
    const content = serviceGroups.map(group => ({...group, items: group.items.filter(([id]) => visibleService(id) || (id === 'demo' && state.mode === 'sandbox'))})).filter(group => group.items.length).map(group => `<div class="service-category"><h2>${esc(group.title)}</h2><div class="service-list">${group.items.map(([id,title,desc]) => `<button class="service-list-item" data-page="${id}"><span class="service-list-icon">${iconFor(id)}</span><span class="service-list-copy"><strong>${esc(title)}</strong><small>${esc(desc)}</small></span><span class="service-list-arrow">›</span></button>`).join('')}</div></div>`).join('');
    return shell(activeRole() ? 'Olá, ' + personName(state.persona) : 'Serviços disponíveis', activeRole() ? 'Seu perfil: ' + activeRole().label + '. Selecione um dos seus serviços.' : 'Encontre o serviço desejado e acompanhe cada etapa em um só lugar.', `<div class="card">${content}</div>`, 'services');
  }

  function renderFaq() {
    if (state.mode !== 'sandbox') {
      const questions = [
        ['Quanto tempo leva o processo?','Estimativa de 22 a 52 dias corridos em casos simples: comunicação 1–2 dias, confirmações 2–7, análise 3–10, contestação 15 ou 30 e execução 1–3. Não são prazos garantidos; pendências e disputas podem prolongar o processo.'],
        ['Como é confirmado o falecimento?','O atestado e documentos exigidos são conferidos. Dois de três guardiões distintos precisam se manifestar favoravelmente; quem comunicou não pode confirmar o próprio evento.'],
        ['Como funciona a contestação?','Aurora prevê 15 dias e Bruma 30 dias nas regras deste ambiente. O motor combina as regras e aplica a mais exigente; uma contestação pode suspender o quinhão ou o caso inteiro.'],
        ['E se o beneficiário for menor de idade?','Deve ser indicado um representante legal maior de idade. A análise exige comprovação do vínculo e da representação; a custódia segue a regra aplicável.'],
        ['O patrimônio é transferido automaticamente?','Não. Inatividade apenas gera alerta de prova de vida. Transferência exige identidade, documentos, confirmações, parecer, prazo e autorização de execução.'],
        ['O que acontece se ninguém responder?','Após sete dias sem resposta ao contato, o assessor pode iniciar busca ativa. Esse período pode ocorrer durante outras etapas.'],
        ['Como meus dados são protegidos?','O processo registra ações e versões para auditoria. Não envie dados reais neste ambiente de teste. O registro não substitui decisões legais ou revisão humana.']
      ];
      return shell('Ajuda e perguntas frequentes','Entenda os prazos, requisitos e medidas de segurança.', '<div class="card">'+questions.map(([q,a],i)=>'<details class="faq-item" '+(i===0?'open':'')+'><summary>'+esc(q)+'</summary><p>'+esc(a)+'</p></details>').join('')+'</div>','faq','Central de ajuda');
    }
    const content = `<div class="card"><details class="faq-item" open><summary>Este é um cartório real?</summary><p>Não. Este é um protótipo educacional. Pessoas, documentos, jurisdições e valores são fictícios. Nenhum serviço real de registro, inventário ou transferência é prestado aqui.</p></details><details class="faq-item"><summary>O que é uma sandbox?</summary><p>É uma cópia isolada de demonstração com dados de exemplo. Cada visitante recebe uma sandbox própria, que expira conforme as regras do servidor.</p></details><details class="faq-item"><summary>Por que preciso de um código de acesso?</summary><p>O código simula uma forma de localizar o caso sem expor informações patrimoniais em mensagens. A mensagem de demonstração não informa valores ou detalhes da sucessão.</p></details><details class="faq-item"><summary>O que acontece quando um falecimento é comunicado?</summary><p>O comunicado abre um caso, mas não transfere cotas. O evento precisa das confirmações previstas, seguido das etapas de identidade, documentos, análise, prazo de contestação e execução.</p></details><details class="faq-item"><summary>Uma assinatura válida significa que tenho direito ao quinhão?</summary><p>Não. A assinatura demonstra a autenticidade do documento dentro da simulação. O direito ao quinhão depende das demais verificações e regras aplicáveis no cenário fictício.</p></details><details class="faq-item"><summary>O sistema transfere algo quando o titular fica inativo?</summary><p>Não. A inatividade gera um pedido de prova de vida. Ela nunca transfere patrimônio automaticamente.</p></details><details class="faq-item"><summary>Como funciona a auditoria?</summary><p>Cada evento é registrado em uma trilha encadeada por hash. A tela de auditoria recalcula a cadeia e confere invariantes do sistema.</p></details></div>`;
    return shell('Ajuda e perguntas frequentes', 'Informações importantes para utilizar o ambiente de demonstração.', content, 'faq', 'Central de ajuda');
  }

  async function renderReportDeath() {
    const titulares = state.personas.filter(p => ['antonio','giulia'].includes(p.chave) && (state.mode === 'sandbox' || reportSourcesFor(p.chave).includes(state.persona)));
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
    const docOptions = eventDocs.length
      ? eventDocs.map((d, i) => ({d,i})).filter(x => x.d.tipo === 'atestado_obito').map(({d,i}) => `<option value="${i}" ${i === 0 ? 'selected' : ''}>${esc(titleCase(d.tipo))} · ${esc(d.emissor)}${d.assinatura_confere ? '' : ' · assinatura inválida'}</option>`).join('')
      : '<option value="">Nenhum documento disponível para este titular</option>';
    const extraEventDocs = eventDocs.map((d, i) => ({ d, i })).filter(x => x.d.tipo !== 'atestado_obito').map(x => `<label><input type="checkbox" name="eventExtraDocs" value="${x.i}" ${x.d.tipo === 'certidao_registro_apostilada' ? 'checked' : ''}> ${esc(titleCase(x.d.tipo))} · ${esc(x.d.emissor)}${x.d.assinatura_confere ? '' : ' (assinatura inválida)'}</label>`).join('');
    const content = `<div class="notice warning"><span class="notice-icon">!</span><div>O comunicado abre um caso, mas não realiza nenhuma transferência. As confirmações de guardiões e as demais verificações precisam ser concluídas antes de qualquer execução.</div></div>
      <div class="card mt-16"><div class="card-head"><div><h2>Dados do evento</h2><p>Preencha os dados para criar um protocolo.</p></div>${badge('Etapa 1 de 4', 'info')}</div>
      <form data-form="reportDeath"><div class="form-grid"><div class="field"><label for="deceased">Titular relacionado ao evento</label><select id="deceased" name="titular">${titulares.map(p => `<option value="${p.chave}" ${p.chave === selectedTitular ? 'selected' : ''}>${esc(p.nome)}</option>`).join('')}</select><small>Selecione o titular a quem o comunicado se refere.</small></div><div class="field"><label for="deathJur">Jurisdição do registro do óbito</label><select id="deathJur" name="jurisdicao_obito"><option value="A">Aurora (A)</option><option value="B" ${selectedTitular === 'giulia' ? 'selected' : ''}>Bruma (B)</option><option value="C">Cora (C)</option></select><small>Selecione a jurisdição do registro.</small></div>
      <div class="field full"><label for="eventReporter">Quem está enviando os documentos</label><select id="eventReporter" name="eventReporter">${reporterChoices.map(chave => `<option value="${chave}" ${chave === selectedReporter ? 'selected' : ''}>${esc(personName(chave))}</option>`).join('')}</select><small>Usamos a gaveta documental desta pessoa para preencher os exemplos do comunicado.</small></div>
      <div class="field full"><label for="eventDoc">Documento principal do evento</label><select id="eventDoc" name="documentIndex" ${eventDocs.length ? '' : 'disabled'}>${docOptions}</select><small>Documento fornecido por ${esc(personName(selectedReporter))}. A validade será conferida pela API.</small></div>
      <div class="field full"><span class="field-label">Documentos complementares</span><div class="checkbox-row">${extraEventDocs || '<span class="muted small">Não há documentos complementares disponíveis para esta combinação.</span>'}</div><small>Para Bruma, o cenário pede também certidão de registro apostilada.</small></div>
      <div class="field full"><span class="field-label">Informações de segurança</span><label class="checkbox-row"><input type="checkbox" name="confirmFiction" required> Confirmo que os documentos selecionados correspondem ao evento informado e que não estou inserindo dados reais neste ambiente de teste.</label></div></div>
      <div class="form-actions"><button class="button button-dark" type="submit" ${eventDocs.length ? '' : 'disabled'}>Enviar comunicado</button><button class="button button-outline" type="button" data-page="services">Voltar aos serviços</button></div></form></div>
      ${state.caseId ? `<div class="card"><div class="flex-between"><div><h2>Último protocolo desta sessão</h2><p class="muted small">Protocolo registrado nesta sessão.</p></div>${badge(`Caso #${state.caseId}`, 'success')}</div>${button('Acompanhar protocolo', 'protocol', 'outline')}</div>` : ''}`;
    return shell('Comunicar um falecimento', 'Envie um comunicado e receba um protocolo para acompanhar as próximas etapas.', content, 'reportDeath');
  }

  async function renderPublicBeneficiary() {
    const content = `<div class="card"><p class="card-subtitle">Se alguém indicou você em uma instrução de sucessão, o contato acontece pelos canais cadastrados por essa pessoa.</p><div class="notice"><span class="notice-icon">ⓘ</span><div>Por segurança, esta página nunca confirma nem nega a existência de valores, investimentos ou instruções em seu nome. Todas as pessoas recebem a mesma resposta.</div></div><form data-form="publicBeneficiary" class="mt-20"><div class="form-grid"><div class="field full"><label for="publicName">Nome completo</label><input id="publicName" name="nome" type="text" required maxlength="180" placeholder="Digite seu nome completo"></div><div class="field"><label for="publicDob">Data de nascimento</label><input id="publicDob" name="data_nascimento" type="date" required></div></div><div class="form-actions"><button class="button button-dark" type="submit">Enviar contato</button></div></form></div><div class="card"><h2>Já recebeu um código?</h2><p class="muted small">Acesse o portal com o código enviado pelo titular pelos canais cadastrados.</p>${button('Acessar com código', 'access', 'outline')}</div>`;
    return shell('Acho que sou beneficiário', 'Deixe seus dados de contato. A resposta será sempre a mesma, por segurança.', content, 'publicBeneficiary');
  }

  function messageCodeButton(m) {
    const code=String(m.corpo||'').match(/\b[0-9A-F]{2}-[0-9A-F]{4}\b/i)?.[0];
    return code?button('Usar código da mensagem','useCode:'+code.toUpperCase(),'outline'):'';
  }
  async function renderAccess() {
    let messages = [];
    try { messages = await api('/caixa-de-entrada'); } catch (e) { if (e.status !== 403) throw e; }
    const cards = messages.length ? messages.map(m => `<article class="message-card"><div class="message-top"><strong>${esc(titleCase(m.canal))} · ${esc(m.assunto || 'Mensagem recebida')}</strong><time>${fmtDate(m.instante)}</time></div><div class="message-body">${esc(m.corpo)}</div>${messageCodeButton(m)}</article>`).join('') : `<div class="empty-state"><div class="empty-icon">✉</div><h3>Nenhuma mensagem nesta caixa</h3><p>${state.mode==='sandbox'?'Troque para o perfil Sofia ou Chiara depois de criar um caso e concluir as confirmações dos guardiões.':'Você receberá uma comunicação quando houver uma atualização relacionada ao seu perfil.'}</p>${button('Ver perfis de demonstração', 'demo', 'outline')}</div>`;
    const content = `<div class="card"><div class="card-head"><div><h2>Mensagens recebidas</h2><p>Mensagens dos canais cadastrados pelo titular.</p></div>${badge(`Perfil: ${personName(state.persona)}`, 'info')}</div>${cards}</div>
      <div class="card"><div class="card-head"><div><h2>Código de acesso</h2><p>Digite o código recebido por e-mail, SMS ou WhatsApp.</p></div></div><form data-form="access"><div class="field"><label for="accessCode">Código de acesso</label><input id="accessCode" name="codigo" class="code-box" type="text" required minlength="7" maxlength="7" pattern="[0-9A-Fa-f]{2}-[0-9A-Fa-f]{4}" placeholder="6C-E8BE" autocomplete="one-time-code"></div><p class="help-text mt-12">${state.mode==='sandbox'?'O código é fictício e tem validade definida pelo ambiente.':'O código de acesso tem validade limitada. Não o compartilhe.'}</p><div class="form-actions"><button type="submit" class="button button-dark">Entrar no caso</button></div></form></div>`;
    return shell('Acessar com código', 'Use o código recebido para entrar em seu caso com segurança.', content, 'access');
  }

  async function renderInbox() {
    const messages = await api('/caixa-de-entrada');
    const content = `<div class="card"><div class="card-head"><div><h2>Mensagens recebidas</h2><p>Perfil: ${esc(personName(state.persona))}. As mensagens não exibem detalhes patrimoniais.</p></div>${badge(`${messages.length} mensagem(ns)`, 'info')}</div>${messages.length ? messages.map(m => `<article class="message-card"><div class="message-top"><strong>${esc(titleCase(m.canal))}</strong><time>${fmtDate(m.instante)}</time></div><div class="message-body"><strong>${esc(m.assunto || 'Comunicação Cartório Digital')}</strong><p>${esc(m.corpo)}</p></div>${messageCodeButton(m)}</article>`).join('') : emptyState('Sua caixa está vazia', 'Ainda não há comunicações destinadas a este perfil nesta sandbox.', 'access', 'Tenho um código')}</div>`;
    return shell('Caixa de entrada', 'Consulte as comunicações recebidas pelos canais cadastrados.', content, 'inbox');
  }

  async function renderMyShares() {
    const items = await api('/meus-quinhoes');
    if (!items.length) return shell('Meus quinhões', 'Acompanhe seu processo, documentos e próximas etapas.', `<div class="card">${emptyState('Nenhum quinhão localizado', 'Use o código recebido por mensagem para acessar seu caso. O portal não revela informações antes da confirmação de identidade.', 'access', 'Acessar com código')}</div>`, 'myShares');
    const cards = await Promise.all(items.map(async item => {
      let q = null; try { q = await api(`/quinhoes/${item.id}`); } catch (e) { return `<div class="card"><h2>Quinhão ${item.id}</h2><p>${esc(e.message)}</p></div>`; }
      const title = q.titular ? `Sucessão de ${q.titular}` : `Quinhão ${q.id}`;
      const actions = q.identidade_verificada ? button('Ver detalhes do quinhão', `openQuinhao:${q.id}`, 'dark') : button('Continuar verificação', `openQuinhao:${q.id}`, 'dark');
      return `<div class="card"><div class="card-head"><div><h2>${esc(title)}</h2><p>Protocolo ${esc(q.protocolo || '—')}</p></div>${badge(titleCase(q.estado), 'warning')}</div><div class="data-row"><span>Identidade</span><strong>${q.identidade_verificada ? 'Verificada' : 'Pendente'}</strong></div><div class="data-row"><span>Beneficiário</span><strong>${esc(personName(q.beneficiario))}</strong></div><div class="form-actions">${actions}</div></div>`;
    }));
    return shell('Meus quinhões', 'Acompanhe o andamento e conclua as etapas necessárias para seu quinhão.', cards.join(''), 'myShares');
  }

  async function renderQuinhao(id) {
    const q = await api(`/quinhoes/${id}`);
    state.selectedQuinhao = q;
    const details = q.identidade_verificada ? `<div class="stat-grid"><div class="stat"><span>Participação</span><strong>${Number(q.percentual || 0).toLocaleString('pt-BR')}%</strong></div><div class="stat"><span>Cotas</span><strong>${Number(q.cotas || 0).toLocaleString('pt-BR')}</strong></div><div class="stat"><span>Valor bruto demonstrativo</span><strong>${fmtUsd(q.valor_usd)}</strong></div></div>` : `<div class="notice warning"><span class="notice-icon">!</span><div>${esc(q.aviso || 'Confirme sua identidade para consultar detalhes do quinhão.')}</div></div>`;
    const timeline = q.linha_do_tempo?.length ? `<div class="timeline">${q.linha_do_tempo.map((t,i) => `<div class="timeline-item ${i === q.linha_do_tempo.length - 1 ? 'current' : 'done'}"><span class="timeline-node"></span><div><strong>${esc(titleCase(t.acao))}</strong><small>${t.de||t.para?esc(titleCase(t.de)||'—')+' → '+esc(titleCase(t.para)||'—')+' · ':''}${fmtDate(t.instante)}</small></div></div>`).join('')}</div>` : `<div class="timeline"><div class="timeline-item current"><span class="timeline-node"></span><div><strong>${esc(titleCase(q.estado))}</strong><small>Estado atual do quinhão</small></div></div></div>`;
    let identityPanel = '';
    if (!q.identidade_verificada) identityPanel = await renderIdentityForm(id);
    else {
      const docs = await api('/demo/documentos'); state.docs = docs;
      const missingTypes = (q.parecer?.itens || []).filter(item => item.status === 'faltando' && String(item.codigo || '').startsWith('doc:')).map(item => String(item.codigo).slice(4));
      const pendingDocs = docs.map((d,i) => ({d,i})).filter(x => missingTypes.includes(x.d.tipo) && x.d.assinatura_confere);
      identityPanel = `<div class="card"><div class="card-head"><div><h2>Documentos e pendências</h2><p>Envie somente os documentos que ainda estiverem pendentes.</p></div>${badge('Identidade verificada', 'success')}</div>${pendingDocs.length ? `<div class="service-list">${pendingDocs.map(x => `<div class="service-list-item"><span class="service-list-icon">▤</span><span class="service-list-copy"><strong>${esc(titleCase(x.d.tipo))}</strong><small>${esc(x.d.emissor)} · assinatura válida</small></span>${button('Enviar', `sendDocument:${id}:${x.i}`, 'outline')}</div>`).join('')}</div>` : `<div class="notice success"><span class="notice-icon">✓</span><div>Não há documentos complementares pendentes nesta etapa. Aguarde a análise ou consulte seu parecer.</div></div>`}<p class="help-text mt-12">A autenticidade do documento não substitui a análise do direito ao quinhão.</p></div>`;
    }
    const parecer = q.parecer ? `<div class="card"><div class="card-head"><div><h2>Parecer do quinhão</h2><p>Resultado e explicação do motor de regras.</p></div>${badge(titleCase(q.parecer.resultado), q.parecer.resultado === 'APROVA' ? 'success' : 'warning')}</div>${q.parecer.explicacao ? `<p>${esc(q.parecer.explicacao)}</p>` : ''}<div class="data-list">${(q.parecer.itens || []).map(item => `<div class="data-row"><span>${esc(item.mensagem || titleCase(item.codigo))}</span><strong>${badge(titleCase(item.status),({cumprido:'success',faltando:'warning',aviso:'info',negado:'danger'})[item.status]||'muted')}</strong></div>`).join('')}</div>${q.instrucao_do_titular ? `<div class="notice mt-16"><span class="notice-icon">♡</span><div><strong>Recado do titular</strong><br>${esc(q.instrucao_do_titular)}</div></div>` : ''}</div>` : '';
    const selection = q.parecer?.resultado === 'APROVA' && !q.execucao && !['EXECUTADO','REVOGADO','NEGADO','ARQUIVADO'].includes(q.estado) ? `<div class="card"><div class="card-head"><div><h2>Escolha como receber</h2><p>As opções são as permitidas pelas regras aplicáveis ao cenário.</p></div></div>${button('Consultar simulação de valores', `loadSimulation:${id}`, 'dark')}</div>` : '';
    const execution=q.execucao?`<div class="card"><h2>Resultado da execução</h2><p>${esc(titleCase(q.execucao.tipo))} · ${fmtDate(q.execucao.instante)}</p>${renderDetails(q.execucao.detalhes)}</div>`:'';
    const offer=q.oferta_no_mercado?renderOffer(q.oferta_no_mercado,state.personas.find(p=>p.chave===state.persona)?.carteira?.endereco,true):'';
    const content = `<div class="card"><div class="card-head"><div><h2>Sucessão de ${esc(q.titular || '—')}</h2><p>Protocolo ${esc(q.protocolo || '—')} · quinhão ${esc(q.id)}</p></div>${badge(titleCase(q.estado), 'info')}</div>${details}<div class="data-row"><span>Etapa atual</span><strong>${esc(titleCase(q.estado))}</strong></div><div class="data-row"><span>Prazo de contestação</span><strong>${q.prazo_fim ? fmtDate(q.prazo_fim) : 'A definir'}</strong></div></div>
      ${q.estado==='EXECUTADO'?'':identityPanel}${parecer}${selection}${execution}${offer}<div class="card"><h2>Andamento do quinhão</h2><div class="mt-16">${timeline}</div></div><div class="form-actions">${button('Voltar para meus quinhões', 'myShares', 'outline')}</div>`;
    return shell('Detalhes do quinhão', 'Consulte as etapas, envie documentos e acompanhe o parecer da sua solicitação.', content, 'myShares');
  }

  async function renderIdentityForm(id) {
    const docs = await api('/demo/documentos'); state.docs = docs;
    const identityDocs = docs.map((d,i) => ({d,i})).filter(x => x.d.tipo === 'identidade');
    const otherDocs = docs.map((d,i) => ({d,i})).filter(x => x.d.tipo !== 'identidade');
    return `<div class="card"><div class="card-head"><div><h2>Confirme sua identidade</h2><p>Selecione o documento de identidade e conclua a verificação disponível neste ambiente de teste.</p></div>${badge('Em andamento', 'warning')}</div>
      <form data-form="identity" data-id="${id}"><div class="field"><label for="identityDoc">Documento de identidade</label><select id="identityDoc" name="identityIndex">${identityDocs.map(x => `<option value="${x.i}">${esc(titleCase(x.d.tipo))} · ${esc(x.d.emissor)}</option>`).join('')}</select></div>
      <div class="field mt-16"><label for="facialScore">Semelhança facial simulada: <strong id="facialValue">0,95</strong></label><input id="facialScore" name="facialScore" type="range" min="0.5" max="1" step="0.01" value="0.95"><small>Use 0,80 para visualizar uma recusa por pontuação insuficiente. O valor não representa biometria real.</small></div>
      <div class="field mt-16"><span class="field-label">Documentos adicionais disponíveis</span><div class="checkbox-row">${otherDocs.map(x => `<label><input type="checkbox" name="otherDocs" value="${x.i}" ${(x.d.tipo==='vinculo'||(state.persona==='marco'&&x.d.tipo==='representante_legal')) ? 'checked' : ''}>${esc(titleCase(x.d.tipo))}</label>`).join('')}</div></div>
      <div class="form-actions"><button type="submit" class="button button-dark">Enviar identidade e documentos</button></div></form><p class="help-text mt-12">Uma assinatura válida confirma a autenticidade do documento, não a existência de direito à herança.</p></div>`;
  }

  async function renderSimulation(id) {
    const sim = await api(`/quinhoes/${id}/simulacao`);
    const optionList = Array.isArray(sim) ? sim : (sim.saidas || sim.opcoes || sim.saidas_permitidas || []);
    const rows = optionList.map((item, i) => {
      const k = typeof item === 'string' ? item : item.saida || item.tipo || item.chave;
      const label = typeof item === 'object' ? item.nome : titleCase(k);
      const amount = typeof item === 'object' ? (item.valor_hoje_usd ?? item.liquido_usd ?? item.bruto_usd) : null;
      const explanation = typeof item === 'object' ? item.explicacao : 'Opção apresentada pelo motor de regras.';
      return `<label class="choice-option"><input type="radio" name="saida" value="${esc(k)}" ${i===0?'checked':''}><span><strong>${esc(label)}</strong><small>${esc(explanation)}</small></span><span class="choice-price">${amount == null ? '' : fmtUsd(amount)}<small>${amount == null ? '' : 'valor de referência'}</small></span></label>`;
    }).join('');
    const content = `<div class="card"><div class="card-head"><div><h2>Simulação de opções</h2><p>Compare as alternativas liberadas pelo motor para este quinhão.</p></div>${badge(`${optionList.length} opção(ões)`, 'info')}</div><form data-form="choice" data-id="${id}"><div class="service-list">${rows || '<p class="muted">Nenhuma saída permitida no estado atual.</p>'}</div><div class="form-actions"><button class="button button-dark" type="submit" ${!rows?'disabled':''}>Confirmar escolha</button></div></form><p class="help-text mt-12">O resultado é demonstrativo. A escolha registrada não executa a transferência automaticamente.</p></div>`;
    return shell('O que fazer com suas cotas', 'A escolha só é registrada após a análise e deve respeitar as regras da jurisdição.', content, 'myShares');
  }

  async function renderOwner() {
    const data = await api('/titular/sucessao');
    const current = data.historico?.find(v => v.estado === 'VIGENTE');
    const indications = current?.indicacoes || [];
    const draft = indications.length ? indications : [{beneficiario:'',percentual:100}];
    const selectedGuards = current?.guardioes || [];
    const candidates = state.personas.filter(p => p.tipo === 'cliente' && p.chave !== state.persona);
    state.beneficiaryRowId = 0;
    const versions = (data.historico || []).map(v => `<div class="data-row"><span>v${v.versao} · ${(v.indicacoes || []).map(i => `${esc(personName(i.beneficiario))} ${i.percentual}%`).join(' · ')}</span>${badge(v.estado, v.estado === 'VIGENTE' ? 'success' : 'muted')}</div>`).join('');
    const alert = (data.alerta_prova_de_vida || data.caso_ativo) ? `<div class="notice warning"><span class="notice-icon">!</span><div><strong>${data.caso_ativo?'Existe um caso sucessório aberto':'Confirmação de rotina necessária'}</strong><br>${data.caso_ativo?'Caso #'+data.caso_ativo.id+' · '+esc(titleCase(data.caso_ativo.estado))+'. Se estiver vivo, registre a prova de vida para interromper o processo.':'A inatividade nunca transfere patrimônio. Confirme que está bem para encerrar o alerta.'}</div><div>${button('Estou bem — confirmar', 'proofOfLife', 'dark')}</div></div>` : '';
    const frozen = data.instrucao_congelada ? `<div class="notice warning mt-16">Há um caso aberto. A instrução vigente fica congelada até a conclusão do processo.</div>` : '';
    const content = `${alert}<div class="stat-grid mt-16"><div class="stat"><span>Posição de cotas</span><strong>${Number(data.posicao.cotas).toLocaleString('pt-BR')}</strong></div><div class="stat"><span>Valor da posição</span><strong>${fmtUsd(data.posicao.valor_usd)}</strong></div><div class="stat"><span>Instrução vigente</span><strong>v${current?.versao || '—'}</strong></div></div>
      <div class="card"><div class="card-head"><div><h2>Instrução vigente</h2><p>${current ? `Versão ${current.versao} · soma ${indications.reduce((a,i)=>a+Number(i.percentual),0)}%` : 'Nenhuma instrução cadastrada'}</p></div>${badge(current?.estado || 'Sem instrução', 'success')}</div>${indications.map(i => `<div class="data-row"><span>${esc(personName(i.beneficiario))}${i.representante ? `<small class="representative-summary">Representante: ${esc(personName(i.representante))}</small>` : ''}</span><strong>${i.percentual}%</strong></div>`).join('')}<div class="data-row"><span>Guardiões</span><strong>${(current?.guardioes || []).map(personName).map(esc).join(', ')}</strong></div></div>
      <div class="card"><div class="card-head"><div><h2>Histórico de versões</h2><p>As versões anteriores permanecem disponíveis para consulta.</p></div></div>${versions}</div>
      <div class="card"><div class="card-head"><div><h2>Nova instrução</h2><p>Atualize percentuais e guardiões. A soma dos percentuais deve ser 100%.</p></div></div><form data-form="newInstruction"><fieldset class="instruction-fields" ${data.instrucao_congelada?'disabled':''}><legend class="sr-only">Beneficiários e guardiões</legend><div id="beneficiaryRows">${draft.map(item=>beneficiaryRow(item)).join('')}</div><button type="button" class="button button-outline mt-12" data-action="addBeneficiary">+ Adicionar beneficiário</button><div class="notice mt-16" id="percentNotice">Soma dos percentuais: ${draft.reduce((n,i)=>n+Number(i.percentual),0)}%.</div><div class="form-grid mt-16"><div class="field full"><label for="instructionNote">Observação geral (opcional)</label><input id="instructionNote" name="observacao" type="text" maxlength="500" value="${esc(current?.observacao || '')}" placeholder="Instrução para esta versão"></div><div class="field full"><span class="field-label">Guardiões (selecione três)</span><div class="checkbox-row">${candidates.filter(p=>p.idade >= 18).map(p=>`<label><input type="checkbox" name="guardioes" value="${esc(p.chave)}" ${selectedGuards.includes(p.chave)?'checked':''}>${esc(p.nome)}</label>`).join('')}</div></div></div></fieldset><div class="form-actions"><button class="button button-dark" type="submit" ${data.instrucao_congelada?'disabled':''}>Salvar nova versão</button><button class="button button-danger" type="button" data-action="revokeInstruction" ${data.instrucao_congelada||!current?'disabled':''}>Revogar instrução</button></div></form>${frozen}</div>`;
    return shell('Minha sucessão', `Olá, ${personName(data.titular)}. Consulte suas instruções e acompanhe a situação da sua posição.`, content, 'owner');
  }

  function beneficiaryOptions(selected, adultOnly = false) {
    return '<option value="">Selecione uma pessoa</option>'+state.personas.filter(p=>p.tipo==='cliente' && p.chave!==state.persona && (!adultOnly || p.idade>=18)).map(p=>`<option value="${esc(p.chave)}" ${p.chave===selected?'selected':''}>${esc(p.nome)}${!adultOnly && p.idade<18?' (menor de idade)':''}</option>`).join('');
  }
  function beneficiaryRow(item = {}) {
    const id = ++state.beneficiaryRowId;
    const minor = state.personas.find(p=>p.chave===item.beneficiario)?.idade < 18;
    return `<div class="beneficiary-row" data-beneficiary-row><div class="beneficiary-row-head"><strong>Beneficiário</strong><button type="button" class="button button-danger button-small" data-action="removeBeneficiary">Remover</button></div><div class="form-grid"><div class="field"><label for="beneficiary-${id}">Nome</label><select id="beneficiary-${id}" name="beneficiary" required>${beneficiaryOptions(item.beneficiario)}</select></div><div class="field"><label for="percent-${id}">Percentual (%)</label><input id="percent-${id}" name="percent" type="number" min="0.01" max="100" step="0.01" value="${esc(item.percentual ?? '')}" required></div><div class="field full" data-representative-field ${minor||item.representante?'':'hidden'}><label for="representative-${id}">Representante legal ${minor?'(obrigatório)':''}</label><select id="representative-${id}" name="representative" ${minor?'required':''}>${beneficiaryOptions(item.representante,true)}</select><small>Informe um adulto distinto. A representação será comprovada no processo.</small></div><div class="field full"><label for="note-${id}">Instrução individual (opcional)</label><textarea id="note-${id}" name="individualNote" maxlength="500" rows="2">${esc(item.observacao||'')}</textarea></div><div class="field full"><span class="field-label">Canais de comunicação</span><div class="checkbox-row">${['email','sms','whatsapp'].map(c=>`<label><input type="checkbox" name="channel" value="${c}" ${(item.canais||['email','sms']).includes(c)?'checked':''}>${c==='email'?'E-mail':c==='sms'?'SMS':'WhatsApp'}</label>`).join('')}</div></div></div></div>`;
  }
  function updateBeneficiaryRows() {
    const rows = $$('[data-beneficiary-row]');
    let points = 0;
    rows.forEach(row=>{
      const key = $('[name="beneficiary"]',row).value;
      const minor = state.personas.find(p=>p.chave===key)?.idade < 18;
      const field = $('[data-representative-field]',row), select = $('[name="representative"]',row);
      field.hidden = !minor && !select.value;
      select.required = minor;
      $('label',field).textContent = 'Representante legal'+(minor?' (obrigatório)':'');
      $('[data-action="removeBeneficiary"]',row).disabled = rows.length<=1;
      points += Math.round(Number($('[name="percent"]',row).value||0)*100);
    });
    const notice = $('#percentNotice');
    if(notice) { notice.textContent='Soma dos percentuais: '+(points/100).toLocaleString('pt-BR')+'%. '+(points===10000?'Tudo certo.':'A soma precisa ser 100%.'); notice.classList.toggle('warning',points!==10000); }
  }
  function validateIndications(indications, guards, people) {
    if (!indications.length) throw new Error('Indique ao menos um beneficiário.');
    const keys = indications.map(i=>i.beneficiario);
    if (keys.some(k=>!k) || new Set(keys).size!==keys.length) throw new Error('Escolha beneficiários diferentes.');
    if (indications.some(i=>!Number.isFinite(i.percentual)||i.percentual<=0||Math.abs(i.percentual*100-Math.round(i.percentual*100))>1e-6)||indications.reduce((n,i)=>n+Math.round(i.percentual*100),0)!==10000) throw new Error('Os percentuais positivos devem somar exatamente 100%.');
    if (guards.length!==3 || new Set(guards).size!==3) throw new Error('Selecione três guardiões distintos.');
    if (guards.some(g=>keys.includes(g))) throw new Error('Guardiões não podem ser beneficiários da mesma instrução.');
    for(const i of indications) {
      const b=people.find(p=>p.chave===i.beneficiario), r=people.find(p=>p.chave===i.representante);
      if(b?.idade<18 && !i.representante) throw new Error('Indique um representante legal para '+b.nome+'.');
      if(i.representante && (!r || r.idade<18 || r.chave===i.beneficiario)) throw new Error('O representante precisa ser outra pessoa, maior de idade.');
      if(!i.canais.length) throw new Error('Selecione ao menos um canal para cada beneficiário.');
    }
    return indications;
  }

  const eventDocName = tipo => ({
    atestado_obito: 'Atestado de óbito',
    certidao_registro_apostilada: 'Certidão de registro apostilada',
    declaracao_testemunhas: 'Declaração de testemunhas',
  }[tipo] || titleCase(tipo));

  const caseStateName = estado => ({
    COMUNICADO: 'Documentação pendente',
    AGUARDANDO_CONFIRMACOES: 'Aguardando confirmações',
    EVENTO_CONFIRMADO: 'Evento confirmado',
    EM_PARTILHA: 'Em partilha',
    ANALISE_HUMANA: 'Em análise humana',
    SUSPENSO: 'Suspenso',
    ENCERRADO: 'Encerrado',
    REVOGADO: 'Revogado',
    ARQUIVADO: 'Arquivado',
  }[estado] || titleCase(estado));

  async function renderCasePage(page) {
    const guardianView = page === 'guardian';
    const title = guardianView ? 'Confirmação de falecimento' : 'Acompanhar protocolo';
    const description = guardianView
      ? 'Consulte o evento e manifeste-se somente quando estiver autorizado.'
      : 'Consulte o andamento do comunicado, as pendências e as próximas etapas.';
    const all = await api('/meus-casos');
    const cases = guardianView ? all.filter(c => c.sou_guardiao || c.sou_comunicante) : all;
    if (!cases.length) return shell(title, description,
      '<div class="card">' + emptyState('Nenhum protocolo disponível neste perfil', state.mode==='sandbox'?'Alterne para o comunicante, um guardião da instrução congelada ou o assessor para acompanhar um caso existente.':'Você ainda não possui protocolos vinculados ao seu perfil. Acompanhe as atualizações pelo portal.', state.mode==='sandbox'?'demo':'services', state.mode==='sandbox'?'Ver perfis de demonstração':'Meus serviços') + '</div>', page);
    const c = cases.find(item => item.id === state.caseId) || cases[0];
    state.caseId = c.id;
    saveState();
    const selector = cases.length > 1 ? '<div class="card"><div class="field"><label for="caseSelect">Protocolo</label><select id="caseSelect">' +
      cases.map(item => '<option value="' + item.id + '"' + (item.id === c.id ? ' selected' : '') + '>' + esc(item.protocolo + ' · ' + item.titular) + '</option>').join('') + '</select></div></div>' : '';
    const missing = c.documentos_evento_faltando || [];
    const progress = Math.min(100, c.confirmacoes.feitas / Math.max(1, c.confirmacoes.necessarias) * 100);
    const manifestation = c.sou_comunicante ? 'Comunicante — não pode confirmar' : !c.sou_guardiao ? 'Não é guardião' :
      ({ pendente: 'Pendente', confirmou: 'Confirmou', discordou: 'Discordou' }[c.minha_manifestacao] || 'Não disponível');
    const summary = '<div class="card"><div class="card-head"><div><h2>' + esc(c.protocolo + ' · ' + c.titular) + '</h2><p>Jurisdição do evento: ' + esc(c.jurisdicao_obito) + ' · instrução v' + esc(c.instrucao_congelada_versao) + '</p></div>' + badge(caseStateName(c.estado), c.estado === 'COMUNICADO' ? 'warning' : 'info') + '</div>' +
      '<div class="data-row"><span>Perfil atual</span><strong>' + esc(personName(state.persona)) + '</strong></div>' +
      '<div class="data-row"><span>Confirmações</span><strong>' + c.confirmacoes.feitas + ' de ' + c.confirmacoes.necessarias + ' necessárias</strong></div>' +
      '<div class="data-row"><span>Discordâncias</span><strong>' + c.recusas.feitas + '</strong></div>' +
      '<div class="data-row"><span>Sua manifestação</span><strong>' + esc(manifestation) + '</strong></div>' +
      '<div class="progress-track mt-12" role="progressbar" aria-label="Confirmações recebidas" aria-valuemin="0" aria-valuemax="100" aria-valuenow="' + Math.round(progress) + '"><span style="width:' + progress + '%"></span></div></div>';
    let documents = '<div class="card"><h2>Documentos do evento</h2>';
    if (missing.length) {
      documents += '<div class="notice warning mt-16"><div><strong>Documentação pendente</strong><br>Os guardiões só podem se manifestar após a aceitação de todos os documentos exigidos.</div></div><div class="data-list mt-12">' +
        missing.map(tipo => '<div class="data-row"><span>' + esc(eventDocName(tipo)) + '</span>' + badge('Pendente', 'warning') + '</div>').join('') + '</div>';
      if (c.pode_enviar_documentos_evento) {
        const docs = await api('/demo/documentos');
        state.docs = docs.filter(d => d.sobre === c.titular_chave && missing.includes(d.tipo) && d.assinatura_confere);
        documents += state.docs.length ? '<div class="service-list mt-16">' + state.docs.map((d,i) =>
          '<div class="service-list-item"><span class="service-list-icon">▤</span><span class="service-list-copy"><strong>' + esc(eventDocName(d.tipo)) + '</strong><small>' + esc(d.emissor) + (state.mode==='sandbox'?' · documento fictício com assinatura válida':' · assinatura conferida') + '</small></span>' + button('Enviar documento', 'completeEvent:' + c.id + ':' + i, 'dark') + '</div>').join('') + '</div>' :
          '<p class="help-text mt-16">Não há documentos válidos disponíveis para estas pendências. '+(state.mode==='sandbox'?'Consulte Carlos Lima (assessor) para verificar se possui o documento.':'Entre em contato com o atendimento para obter orientações.')+' O caso permanece bloqueado até a regularização.</p>';
        if (state.persona !== 'carlos' && state.personas.some(p => p.chave === 'carlos')) documents += '<div class="form-actions">' + button('Acompanhar como Carlos (assessor)', 'caseAssessor', 'outline') + '</div>';
      } else documents += '<p class="help-text mt-12">Somente o comunicante ou um assessor pode complementar os documentos.</p>';
    } else documents += '<div class="notice success mt-16"><div><strong>Documentos exigidos aceitos.</strong><br>Nenhuma pendência documental do evento.</div></div>';
    documents += '</div>';
    let next = '';
    if (guardianView && c.pode_manifestar) {
      next = '<div class="card"><h2>O falecimento aconteceu?</h2><p class="muted small">Cada guardião se manifesta uma única vez. Sua ação ficará registrada na trilha de auditoria.</p><div class="form-actions">' +
        button('Sim, confirmo', 'confirmEvent:' + c.id, 'dark') + '<form data-form="guardianRefusal" data-id="'+c.id+'" class="refusal-form"><div class="field"><label for="refusalReason">Motivo da discordância</label><textarea id="refusalReason" name="motivo" required maxlength="1000" placeholder="Explique por que acredita que o titular está vivo."></textarea></div><button type="submit" class="button button-danger">Registrar discordância</button></form>' + '</div></div>';
    } else {
      let message = c.sou_comunicante ? 'Você registrou este comunicado. Por segregação de funções, não pode confirmá-lo nem discordar dele como guardião.' :
        c.minha_manifestacao === 'confirmou' || c.minha_manifestacao === 'discordou' ? 'Sua manifestação já foi registrada. Não é possível repetir a ação.' :
        !c.sou_guardiao ? 'O perfil atual não é guardião desta instrução congelada.' :
        c.estado === 'COMUNICADO' ? 'Aguarde a validação dos documentos para registrar sua manifestação.' :
        c.estado === 'AGUARDANDO_CONFIRMACOES' ? 'Acesse a área dos guardiões para registrar sua manifestação.' : 'Este caso não está mais na etapa de confirmação.';
      if (!guardianView && c.estado === 'AGUARDANDO_CONFIRMACOES' && !c.pode_manifestar) message += ' Aguarde as manifestações dos guardiões autorizados.';
      next = '<div class="card"><h2>Próximas etapas</h2><div class="notice mt-16"><div>' + esc(message) + '</div></div><div class="form-actions">' +
        (guardianView ? button('Acompanhar protocolo', 'protocol', 'outline') : c.pode_manifestar ? button('Registrar manifestação', 'guardian', 'dark') : '') +
        button('Ver perfis de demonstração', 'demo', 'outline') + '</div></div>';
    }
    return shell(title, description, selector + summary + documents + next, page);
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
    const listed = '<div class="card"><h2>Casos vinculados</h2>'+ (ownCases.length?ownCases.map(item=>'<div class="data-row"><span>'+esc(item.protocolo)+' · '+esc(titleCase(item.estado))+'</span>'+button('Consultar','selectContest:'+item.id,'outline')+'</div>').join(''):'<p class="muted small">Nenhum protocolo retornado para este perfil. Partes de versões anteriores podem precisar do número do caso até a API incluir todos os vínculos.</p>')+'</div>';
    const deadlines=shares.filter(q=>c&&q.caso_id===c.id&&q.prazo_fim).map(q=>fmtDate(q.prazo_fim));
    const lookup = '<div class="card"><h2>Localizar outro caso</h2><p class="muted small">Informe o número do caso. O sistema verifica sua relação com ele.</p><form data-form="findContest"><div class="field"><label for="contestCase">Número do caso</label><input id="contestCase" name="caseId" type="number" min="1" step="1" required></div><div class="form-actions"><button type="submit" class="button button-dark">Consultar caso</button></div></form></div>';
    const content = !c ? `<div class="card">${emptyState('Nenhum caso disponível', 'O caso aparecerá aqui depois que um evento for comunicado nesta sandbox.', 'reportDeath', 'Comunicar falecimento')}</div>` : `<div class="card"><div class="card-head"><div><h2>${esc(c.protocolo)} · ${esc(c.titular)}</h2><p>Versão aplicada: v${c.instrucao_congelada_versao}</p></div>${badge(titleCase(c.estado), 'info')}</div><div class="data-row"><span>Prazo de contestação</span><strong>${deadlines.length?esc([...new Set(deadlines)].join(' · ')):'Prazo individual ainda não disponível'}</strong></div><div class="notice mt-16">Alcance da contestação: <strong>${esc(ruleLabel(c.contestacao_alcance?.valor)||'A definir')}</strong>. A regra aplicável pode suspender a execução.</div></div><div class="card"><h2>O que você contesta e por quê</h2><form data-form="contest"><div class="field mt-12"><label for="contestReason">Motivo da contestação</label><textarea id="contestReason" name="motivo" required maxlength="1500" placeholder="Descreva, de forma objetiva, o motivo da contestação."></textarea></div><div class="form-actions"><button type="submit" class="button button-dark">Enviar contestação</button></div></form><p class="help-text mt-12">A decisão continua com quem tem autoridade para decidir. O sistema registra e aplica a regra.</p></div>`;
    return shell('Contestar um caso', 'Registre uma contestação e acompanhe o tratamento pela equipe responsável.', listed + content + lookup, 'contest');
  }

  async function renderAssessor() {
    const rows = await api('/assessor/fila');
    const content = rows.length ? rows.map(row => `<div class="card"><div class="card-head"><div><h2>${esc(personName(row.beneficiario))} · ${esc(row.protocolo)}</h2><p>Contato: ${esc(row.falar_com.nome)}${row.falar_com.e_representante ? ' · representante legal' : ''}</p></div>${badge(`${row.dias_sem_resposta ?? '—'} dias`, 'warning')}</div><div class="data-row"><span>E-mail</span><strong>${esc(row.falar_com.email||'—')}</strong></div><div class="data-row"><span>Telefone</span><strong>${esc(row.falar_com.telefone||'—')}</strong></div><div class="data-list"><h3>Histórico de tentativas</h3>${(row.tentativas||[]).map(t=>`<div class="data-row"><span>${esc(titleCase(t.canal))} · ${fmtDate(t.instante)}<small class="data-detail">${esc(t.nota||'')}</small></span><strong>${esc(titleCase(t.resultado))}</strong></div>`).join('')||'<p class="muted small">Nenhuma tentativa registrada.</p>'}</div><p class="card-subtitle">Canais cadastrados: ${(row.canais_ja_usados || []).map(esc).join(', ') || '—'}</p><form data-form="contact" data-id="${row.quinhao_id}"><div class="form-grid"><div class="field"><label>Canal de contato</label><select name="canal"><option value="telefone">Telefone</option><option value="email">E-mail</option><option value="whatsapp">WhatsApp</option><option value="sms">SMS</option><option value="presencial">Presencial</option><option value="carta">Carta</option></select></div><div class="field"><label>Resultado</label><select name="resultado"><option value="localizado">Falei com a pessoa</option><option value="sem_resposta">Sem resposta</option><option value="dados_desatualizados">Contato inválido</option></select></div><div class="field full"><label>Nota (opcional)</label><input name="nota" type="text" maxlength="500" placeholder="Registro interno, não incluído na trilha"></div></div><div class="form-actions"><button type="submit" class="button button-dark">Registrar contato</button></div></form></div>`).join('') : `<div class="card">${emptyState('Nenhuma busca ativa pendente', 'A lista recebe beneficiários que não utilizaram o código após o período configurado.', '', '')}${button('Atualizar busca ativa', 'runActiveSearch', 'outline')}</div>`;
    return shell('Busca ativa', 'Acompanhe os beneficiários que ainda não utilizaram o código de acesso.', content, 'assessor');
  }

  async function renderAnalyst() {
    const data = await api('/analista/fila');
    const reviews = (data.revisoes || []).map(item => `<div class="card"><div class="card-head"><div><h2>${esc(personName(item.beneficiario))} · quinhão #${item.quinhao_id}</h2><p>Revisão ${esc(item.revisao)} · fontes: ${(item.fontes||[]).map(esc).join(', ')}</p></div>${badge('Pendente', 'warning')}</div><form data-form="review" data-id="${item.quinhao_id}"><div class="field"><label>Justificativa</label><textarea name="justificativa" required maxlength="1500" placeholder="Registre os pontos analisados."></textarea></div><div class="form-actions"><button type="submit" name="decisao" value="concluir" class="button button-dark">Concluir revisão</button>${item.pode_dispensar ? '<button type="submit" name="decisao" value="dispensar" class="button button-outline">Dispensar com justificativa</button>' : ''}<button type="submit" name="decisao" value="negar" class="button button-danger">Negar</button></div></form></div>`).join('');
    const contests = (data.contestacoes || []).map(item => `<div class="card"><div class="card-head"><div><h2>Contestação #${item.id} · caso #${item.caso_id}</h2><p>${esc(item.motivo)}</p></div>${badge('Aberta', 'warning')}</div><form data-form="decision" data-id="${item.id}"><div class="form-grid"><div class="field"><label>Decisão</label><select name="decisao"><option value="procedente">Procedente</option><option value="improcedente">Improcedente</option></select></div><div class="field"><label>Documento externo de referência</label><input name="documento_externo" required placeholder="REF-FICTICIA-001"></div><div class="field full"><label>Justificativa</label><textarea name="justificativa" required></textarea></div></div><div class="form-actions"><button type="submit" class="button button-dark">Registrar decisão</button></div></form></div>`).join('');
    const impasses = (data.impasses || []).map(item => `<div class="card"><h2>Impasse · caso #${item.caso_id}</h2><p>${esc(item.protocolo)} · ${item.recusas ?? 0} discordância(s) registrada(s) · ${item.necessarias} confirmações necessárias.</p><form data-form="archive" data-id="${item.caso_id}"><div class="form-grid"><div class="field"><label>Documento externo</label><input name="documento_externo" required></div><div class="field"><label>Justificativa</label><input name="justificativa" required></div></div><div class="form-actions"><button type="submit" class="button button-dark">Arquivar caso</button></div></form></div>`).join('');
    const refusals=(data.recusas||[]).map(r=>`<div class="data-row"><span>${esc(personName(r.guardiao))} · ${esc(r.protocolo)}<small class="data-detail">${esc(r.motivo)}</small></span><strong>${fmtDate(r.instante)}</strong></div>`).join('');
    const content = `<div class="stat-grid"><div class="stat"><span>Revisões pendentes</span><strong>${(data.revisoes||[]).length}</strong></div><div class="stat"><span>Contestações abertas</span><strong>${(data.contestacoes||[]).length}</strong></div><div class="stat"><span>Impasses</span><strong>${(data.impasses||[]).length}</strong></div></div>${refusals?'<div class="card"><h2>Discordâncias dos guardiões</h2>'+refusals+'</div>':''}${reviews || ''}${contests || ''}${impasses || ''}${!reviews&&!contests&&!impasses ? `<div class="card">${emptyState('Fila sem pendências', 'As revisões e contestações aparecerão aqui quando os fluxos chegarem a essa etapa.')}</div>` : ''}`;
    return shell('Fila de análise', 'Revise casos, documentos e contestações. Toda decisão deve ser justificada.', content, 'analyst');
  }

  async function renderExecutor() {
    const rows = await api('/executor/fila');
    const content = rows.length ? rows.map(row => {
      // A API entrega as condições como uma lista de objetos {condicao, ok, detalhe}.
      const conditions = Array.isArray(row.condicoes) ? row.condicoes : [];
      const checks = conditions.map(item => `<div class="data-row"><span>${esc(titleCase(item.condicao))}<small class="data-detail">${esc(String(item.detalhe||'').replace(/\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})/g,x=>fmtDate(x)))}</small></span><strong>${item.ok ? badge('Cumprida','success') : badge('Pendente','danger')}</strong></div>`).join('');
      const ready = row.estado === 'PRONTO' && conditions.every(item => item.ok);
      return `<div class="card"><div class="card-head"><div><h2>${esc(personName(row.beneficiario))} · quinhão #${row.quinhao_id}</h2><p>Saída escolhida: ${esc(titleCase(row.saida))}</p></div>${badge(ready ? 'Pronto' : 'Bloqueado', ready ? 'success' : 'danger')}</div>${checks || '<p class="muted small">A API não retornou condições para este quinhão.</p>'}<div class="form-actions">${button('Executar quinhão', `execute:${row.quinhao_id}`, 'dark', ready ? '' : 'disabled')}</div></div>`;
    }).join('') : `<div class="card">${emptyState('Nenhum quinhão na fila', 'Um quinhão só aparece aqui quando chega à etapa de prazo ou execução.', '', '')}</div>`;
    return shell('Fila de execução', 'Só é possível executar quando todas as condições do quinhão estiverem cumpridas.', content, 'executor');
  }

  async function renderAudit() {
    const [events, chain, inv, anchor] = await Promise.all([
      api('/auditoria'+(state.auditCase?'?caso='+encodeURIComponent(state.auditCase):'')).catch(e=>{if(e.status===403)return [];throw e;}), api('/auditoria/verificar', { noPersona: true }), api('/auditoria/invariantes', { noPersona: true }), api('/auditoria/ancora', { noPersona: true }),
    ]);
    const rows = events.map(e => `<tr><td>${e.seq}</td><td>${fmtDate(e.instante)}</td><td>${esc(e.papel)}</td><td><strong>${esc(titleCase(e.acao))}</strong><div class="small muted">${esc(e.objeto)}</div></td><td>${e.de||e.para?esc(titleCase(e.de)||'—')+' → '+esc(titleCase(e.para)||'—'):'—'}</td><td class="hash">${esc(e.hash)}</td></tr>`).join('');
    const invariants = Object.entries(inv.invariantes || {}).map(([key, value]) => `<div class="step-item ${inv.violacoes?.includes(Number(key)) ? 'current' : 'done'}"><span class="step-number">${inv.violacoes?.includes(Number(key)) ? '!' : '✓'}</span><div><strong>Invariante ${key}</strong><small>${esc(value)}</small></div>${badge(inv.violacoes?.includes(Number(key)) ? 'Violação' : 'Válida', inv.violacoes?.includes(Number(key)) ? 'danger' : 'success')}</div>`).join('');
    const content = `<div class="notice ${chain.integra && inv.ok ? 'success' : 'danger'}"><span class="notice-icon">${chain.integra && inv.ok ? '✓' : '!'}</span><div><strong>${chain.integra ? 'Cadeia de hash íntegra' : 'Falha na cadeia de hash'}</strong><br>${chain.eventos ?? events.length} eventos verificados · ${inv.ok ? 'invariantes sem violações.' : 'Foram encontradas violações.'}</div></div>
      <div class="stat-grid mt-16"><div class="stat"><span>Eventos registrados</span><strong>${chain.eventos ?? events.length}</strong></div><div class="stat"><span>Integridade da trilha</span><strong>${chain.integra ? 'Íntegra' : 'Falha'}</strong></div><div class="stat"><span>Invariantes válidas</span><strong>${Object.keys(inv.invariantes||{}).length - (inv.violacoes||[]).length}/${Object.keys(inv.invariantes||{}).length}</strong></div></div>
      <div class="card"><div class="flex-between"><h2>Verificações</h2>${button('Atualizar verificações', 'refresh', 'outline', 'data-page="audit"')}</div><div class="form-actions">${button('Verificar integridade', 'verifyAudit', 'dark')}${button('Simular adulteração', 'tamperAudit', 'danger')}</div><p class="help-text mt-12">A adulteração é uma ação de demonstração que altera um registro fictício e deve ser seguida por nova verificação.</p></div>
      <div class="card"><div class="card-head"><div><h2>Invariantes do sistema</h2><p>Regras de consistência conferidas independentemente.</p></div>${badge(inv.ok ? 'Todas válidas' : 'Com violações', inv.ok ? 'success' : 'danger')}</div><div class="step-list">${invariants}</div></div>
      <div class="card"><div class="card-head"><div><h2>Âncora pública</h2><p>Rede de teste Sepolia · ${anchor.ativa ? 'configurada' : 'não configurada'}</p></div>${badge(anchor.ativa ? 'Ativa' : 'Desativada', anchor.ativa ? 'success' : 'warning')}</div><p class="muted small">${anchor.ativa ? 'O hash da trilha pode ser publicado na rede de teste.' : 'Sem configuração de rede, a tela informa a indisponibilidade sem interromper o sistema.'}</p>${button('Ancorar hash agora', 'anchorAudit', 'outline', anchor.ativa ? '' : 'disabled')}</div>
      <div class="card"><div class="card-head"><div><h2>Eventos da trilha</h2><p>Até 500 registros retornados pela API, sem dados pessoais.</p></div>${badge(`${events.length} registros`, 'info')}</div><form data-form="auditFilter" class="form-actions"><label for="auditCase">Filtrar por número do caso</label><input id="auditCase" type="number" min="1" step="1" name="caseId" value="${esc(state.auditCase)}" placeholder="Todos"><button class="button button-outline" type="submit">Filtrar</button></form><div class="table-wrap"><table><thead><tr><th>#</th><th>Data</th><th>Papel</th><th>Evento</th><th>De → para</th><th>Hash</th></tr></thead><tbody>${rows || '<tr><td colspan="6">Nenhum registro.</td></tr>'}</tbody></table></div></div>`;
    return shell('Auditoria e integridade', 'Consulte a trilha só-inserção, verifique a cadeia de hash e confira as invariantes.', content, 'audit', 'Transparência');
  }

  const ruleLabels = {
    atestado_obito: 'Atestado de óbito',
    certidao_registro_apostilada: 'Certidão de registro apostilada',
    declaracao_testemunhas: 'Declaração de testemunhas',
    identidade: 'Documento de identidade',
    vinculo: 'Comprovante de vínculo',
    residencia_fiscal: 'Comprovante de residência fiscal',
    representante_legal: 'Documento de representação legal',
    portabilidade_propria: 'Portabilidade para carteira própria',
    portabilidade_custodiante: 'Portabilidade para custodiante',
    resgate: 'Resgate',
    venda_secundario: 'Venda no mercado secundário',
    custodia_menor: 'Custódia para menor',
    obrigatoria: 'Obrigatória',
    recomendada: 'Recomendada',
    permitido: 'Permitido',
    vedado: 'Vedado',
    quinhao: 'Quinhão',
    caso: 'Caso inteiro',
  };
  const ruleLabel = value => ruleLabels[value] || titleCase(value);
  const ruleList = values => Array.isArray(values) ? values.map(ruleLabel).join(', ') : '';
  function renderRuleDocuments(documents) {
    const entries = Array.isArray(documents) ? documents.map(d => [d, []]) : Object.entries(documents || {});
    return entries.length ? '<div class="data-list">' + entries.map(([tipo, fontes]) =>
      '<div class="data-row"><span>' + esc(ruleLabel(tipo)) + '</span><strong>' +
      (Array.isArray(fontes) && fontes.length ? esc([...new Set(fontes)].join(', ')) : '—') +
      '</strong></div>').join('') + '</div>' : '<p class="help-text">Nenhum documento exigido.</p>';
  }
  function renderRuleResult(result) {
    const versions = Object.entries(result.versoes || {}).map(([jur, version]) => jur + ': ' + version).join(' · ');
    const sources = item => Array.isArray(item?.fontes) && item.fontes.length ? ' · fontes: ' + item.fontes.join(', ') : '';
    const row = (label, value) => '<div class="data-row"><span>' + esc(label) + '</span><strong>' + esc(value) + '</strong></div>';
    return '<div class="notice success mt-16"><div><strong>Simulação concluída</strong><br>Jurisdições: ' +
      esc((result.jurisdicoes || []).join(', ')) + '<br>Versões: ' + esc(versions) + '</div></div>' +
      '<div class="rule-grid mt-16"><div class="rule-panel"><h3>Documentos do evento</h3><p class="help-text">Documento exigido e jurisdição de origem</p>' +
      renderRuleDocuments(result.documentos_evento) + '</div><div class="rule-panel"><h3>Documentos do beneficiário</h3><p class="help-text">Documento exigido e jurisdição de origem</p>' +
      renderRuleDocuments(result.documentos_beneficiario) + '</div></div>' +
      '<div class="data-list mt-16">' +
      row('Semelhança facial mínima', Number(result.facial_minimo.valor).toFixed(2) + sources(result.facial_minimo)) +
      row('Confirmações necessárias', result.confirmacoes.necessarias + sources(result.confirmacoes)) +
      row('Revisão humana', ruleLabel(result.revisao.valor) + sources(result.revisao)) +
      row('Prazo de contestação', result.prazo_contestacao_dias.valor + ' dias' + sources(result.prazo_contestacao_dias)) +
      row('Recebimento direto', ruleLabel(result.recebimento_direto)) +
      row('Beneficiário menor de idade', result.menor ? 'Sim' : 'Não') +
      row('Contestação suspende', ruleLabel(result.contestacao_suspende?.valor) + sources(result.contestacao_suspende)) +
      row('Saídas permitidas', ruleList(result.saidas_permitidas) || 'Nenhuma') + '</div>';
  }

  async function renderRules() {
    const rules = await api('/regras');
    const ruleOptions=selected=>[...new Map([...rules.map(r=>[r.jurisdicao,r.nome]),...(!rules.some(r=>r.jurisdicao==='C')?[['C','Cora']]:[]) ]).entries()].map(([id,name])=>'<option value="'+esc(id)+'" '+(id===selected?'selected':'')+'>'+esc(name)+' ('+esc(id)+')</option>').join('');
    const panels = rules.map(r => `<div class="rule-panel"><div class="card-head"><div><h3>${esc(r.nome)} · ${esc(r.jurisdicao)}</h3><p>Versão ${esc(r.versao)} · vigente desde ${esc(r.vigente_desde)}</p></div>${badge('Vigente','success')}</div><div class="data-list"><div class="data-row"><span>Documentos do evento</span><strong>${esc(ruleList(r.evento.documentos))}</strong></div><div class="data-row"><span>Documentos do beneficiário</span><strong>${esc(ruleList(r.beneficiario.documentos))}</strong></div><div class="data-row"><span>Semelhança facial mínima</span><strong>${Number(r.beneficiario.facial_minimo).toFixed(2)}</strong></div><div class="data-row"><span>Confirmações</span><strong>${r.confirmacoes.necessarias} de ${r.confirmacoes.de}</strong></div><div class="data-row"><span>Revisão humana</span><strong>${esc(ruleLabel(r.revisao_humana))}</strong></div><div class="data-row"><span>Prazo de contestação</span><strong>${r.prazo_contestacao_dias} dias</strong></div><div class="data-row"><span>Recebimento direto</span><strong>${esc(ruleLabel(r.recebimento_direto))}</strong></div><div class="data-row"><span>Contestação suspende</span><strong>${esc(ruleLabel(r.contestacao_suspende))}</strong></div></div></div>`).join('');
    const content = `<div class="notice"><span class="notice-icon">§</span><div>O motor combina as jurisdições envolvidas e aplica a regra mais exigente para cada item. Aurora, Bruma e Cora são países fictícios criados para esta demonstração.</div></div><div class="rule-grid mt-16">${panels}</div>
      <div class="card mt-16"><div class="card-head"><div><h2>Simular combinação de regras</h2><p>Faça uma simulação sem alterar qualquer caso.</p></div></div><form data-form="ruleSimulation"><div class="form-grid"><div class="field"><label>Residência do beneficiário</label><select name="residencia">${ruleOptions("B")}</select></div><div class="field"><label>Local do registro do óbito</label><select name="jurisdicao_obito">${ruleOptions("A")}</select></div><div class="field"><label>Idade do beneficiário</label><input type="number" name="idade" min="0" max="150" value="34"></div><div class="field"><label>Valor bruto (USD)</label><input type="number" name="valor_usd" min="0" step="100" value="30000"></div></div><div class="form-actions"><button type="submit" class="button button-dark">Simular parecer</button></div></form><div id="ruleResult"></div></div>`;
    const register = state.mode==='sandbox'?'<div class="card"><h2>Cadastrar jurisdição</h2><p class="muted small">A operação será realizada pela analista Ana; o motor valida e registra a regra.</p>'+button('Carregar exemplo de Cora','loadCora','outline')+'<form data-form="registerRule"><div class="field mt-12"><label for="ruleYaml">Regra YAML</label><textarea id="ruleYaml" name="yaml" rows="12" required spellcheck="false"></textarea></div><div class="form-actions"><button type="submit" class="button button-dark">Cadastrar jurisdição</button></div></form></div>':'';
    return shell('Regras por jurisdição', 'Conheça os parâmetros aplicados pelo motor e simule a combinação das exigências.', content+register, 'rules', 'Transparência');
  }

  async function renderDemo() {
    const [clock, guide] = await Promise.all([api('/demo/relogio', { noPersona: true }), api('/demo/roteiro', { noPersona: true })]);
    if(clock.expira_em){state.expiresAt=clock.expira_em;saveState();}
    const journeys = guide.jornadas || [];state.journeys=journeys;
    const cards = journeys.map(j => {
      const visited=state.tourVisited[j.id]||[];
      return `<div class="rule-panel"><h3>${esc(j.titulo)}</h3><p class="small muted">${esc(j.resumo)}</p><div class="progress-track"><span style="width:${visited.length/Math.max(1,j.passos.length)*100}%"></span></div><p class="help-text">${visited.length} de ${j.passos.length} etapas abertas (não significa concluídas).</p><details><summary>Ver roteiro passo a passo</summary><ol class="tour-list">${j.passos.map((s,i)=>`<li><strong>${i+1}. ${esc(s.persona?personName(s.persona):'Sistema')}</strong><p>${esc(s.descricao)}</p><small>Resultado esperado: HTTP ${s.espera?.status||200}</small><div class="form-actions">${button('Ir para esta tela','tour:'+j.id+':'+i,'outline')}</div></li>`).join('')}</ol></details></div>`;
    }).join('');
    const content = `<div class="card"><div class="card-head"><div><h2>Sua sandbox</h2><p>Esta sessão usa um conjunto isolado de dados fictícios.</p></div>${badge(state.sandbox.slice(0,8), 'success')}</div><div class="data-row"><span>Identificador</span><strong class="hash">${esc(state.sandbox)}</strong></div><div class="data-row"><span>Expiração</span><strong>${state.expiresAt?esc(fmtDate(state.expiresAt)):'Data não informada pela API'}</strong></div><div class="form-actions">${button('Criar nova sandbox', 'createSandbox', 'outline')}${button('Ver perfis disponíveis', 'showPersonas', 'dark')}</div></div>
      <div class="card"><div class="card-head"><div><h2>Relógio da demonstração</h2><p>Horário de Brasília · permite avançar prazos sem esperar.</p></div>${badge(`${Number(clock.adiantado_em_dias || 0).toLocaleString('pt-BR')} dias adiantados`, 'info')}</div><div class="data-row"><span>Agora (Brasília)</span><strong>${fmtDate(clock.agora_brasilia)}</strong></div><div class="form-actions">${button('+1 dia', 'advanceClock:1', 'outline')}${button('+7 dias', 'advanceClock:7', 'outline')}${button('+30 dias', 'advanceClock:30', 'outline')}${button('Voltar ao presente', 'resetClock', 'light')}</div></div>
      <div class="card"><div class="card-head"><div><h2>Perfis de demonstração</h2><p>Alterne entre as pessoas e papéis para acompanhar as diferentes etapas.</p></div></div><div class="persona-grid">${state.personas.map(p => `<button class="persona-tile" data-action="switchPersona:${p.chave}"><span class="avatar">${esc(p.nome.split(' ').slice(0,2).map(w=>w[0]).join(''))}</span><span><strong>${esc(p.nome)}</strong><small>${esc(personRole(p))} · ${esc(p.jurisdicao)}</small></span></button>`).join('')}</div></div>
      <div class="card"><div class="card-head"><div><h2>Roteiros guiados</h2><p>Três jornadas descritas pela própria API do projeto.</p></div></div><div class="rule-grid">${cards}</div></div>
      <div class="card"><div class="card-head"><div><h2>Rotinas do sistema</h2><p>Ações controladas para simular tarefas periódicas.</p></div></div><div class="form-actions">${button('Verificar inatividade', 'checkInactivity', 'outline')}${button('Abrir busca ativa', 'runActiveSearch', 'outline')}${button('Limpar sandboxes expiradas', 'cleanSandboxes', 'outline')}</div></div>
      <div class="notice warning mt-16"><span class="notice-icon">!</span><div>O ambiente de demonstração não deve receber documentos verdadeiros, dados pessoais, chaves ou informações financeiras reais.</div></div>`;
    return shell('Ambiente de demonstração', 'Explore as jornadas, alterne entre perfis e controle o relógio da sandbox.', content, 'demo', 'Demonstração');
  }

  function personRole(p){
    if(p.tipo!=='cliente')return titleCase(p.tipo);
    if(['antonio','giulia'].includes(p.chave))return 'Titular';
    if(['helena','rui','joana','beatriz','paolo','elena','bianchi'].includes(p.chave))return 'Guardião';
    if(p.chave==='marco')return 'Representante legal';
    if(p.chave==='ines')return 'Investidora';
    if(p.chave==='otto')return 'Investidor sem cadastro';
    return 'Beneficiário / cidadão';
  }
  function renderDetails(obj){
    return '<div class="data-list">'+Object.entries(obj||{}).map(([k,v])=>{
      if(v==null)return '';
      if(typeof v==='object')return '<details><summary>'+esc(titleCase(k))+'</summary>'+renderDetails(v)+'</details>';
      return '<div class="data-row"><span>'+esc(titleCase(k))+'</span><strong>'+esc(k.endsWith('_usd')?fmtUsd(v):typeof v==='boolean'?(v?'Sim':'Não'):v)+'</strong></div>';
    }).join('')+'</div>';
  }
  function renderOffer(o,address,fromShare=false){
    const mine=Boolean(address&&o.vendedor===address), recipient=Boolean(address&&o.recebedor===address);
    const canAccept=o.sucessao?(recipient||state.mode==='sandbox'&&state.persona==='eduardo'||fromShare&&['citizen'].includes(state.role)):mine;
    const active=['ABERTA','COMPROMETIDA'].includes(o.estado);
    const proposals=(o.historico||[]).map(p=>`<div class="data-row"><span>Proposta #${p.proposta_id} · ${fmtUsd(p.preco_por_cota_usd)} por cota<small class="data-detail hash">${esc(p.comprador)} · ${fmtDate(p.instante)}</small></span><div>${badge(titleCase(p.estado),'info')}<div class="form-actions">${p.estado==='PENDENTE'&&o.estado==='ABERTA'&&canAccept?button('Aceitar','marketAccept:'+p.proposta_id,'dark'):''}${p.estado==='PENDENTE'&&address===p.comprador?button('Cancelar proposta','marketCancelProposal:'+p.proposta_id,'danger'):''}${p.estado==='ACEITA'&&!o.sucessao&&(mine||address===p.comprador)?button('Liquidar','marketSettle:'+p.proposta_id,'dark'):''}</div></div></div>`).join('');
    const f=o.faixa||{};
    return `<div class="card market-offer"><div class="card-head"><div><h2>Oferta #${o.id} · ${Number(o.quantidade||0).toLocaleString('pt-BR')} cotas</h2><p>${o.sucessao?'Oferta de sucessão':'Oferta comum'} · ${esc(o.disponivel?'Disponível para propostas':'Não disponível para novas propostas')}</p></div>${badge(titleCase(o.estado),'info')}</div><div class="stat-grid"><div class="stat"><span>Piso</span><strong>${fmtUsd(f.piso_usd)}</strong></div><div class="stat"><span>Referência</span><strong>${fmtUsd(f.referencia_usd)}</strong></div><div class="stat"><span>Teto</span><strong>${fmtUsd(f.cotacao_tela_usd)}</strong></div></div><h3>Histórico de propostas</h3>${proposals||'<p class="muted small">Nenhuma proposta.</p>'}${!fromShare&&o.estado==='ABERTA'&&o.disponivel&&address&&!mine&&!recipient?`<form data-form="marketPropose" data-id="${o.id}"><div class="field"><label>Preço por cota (USD)</label><input name="price" type="number" min=".01" step=".01" required value="${esc(f.referencia_usd||'')}"></div><div class="form-actions"><button type="submit" class="button button-dark">Propor compra</button></div></form>`:''}${active&&mine&&!o.sucessao?button('Cancelar oferta','marketCancelOffer:'+o.id,'danger'):''}${o.sucessao&&o.estado==='COMPROMETIDA'?'<p class="help-text">A liquidação sucessória depende da execução pelo cartório, após todos os requisitos.</p>':''}</div>`;
  }
  async function renderMarket() {
    const market = await api('/mercado');
    let wallet = null; try { wallet = await api('/mercado/minha-carteira'); } catch (e) { if (e.status !== 403) throw e; }
    const offers=(market.ofertas||[]).map(o=>renderOffer(o,wallet?.endereco)).join('');
    const movements=(wallet?.movimentos||[]).map(m=>`<div class="data-row"><span>${esc(titleCase(m.tipo))} · ${fmtDate(m.instante)}</span><strong>${m.entrada?'+':'−'}${m.ativo==='COTA'?Number(m.quantidade).toLocaleString('pt-BR')+' cotas':fmtUsd(m.quantidade)}</strong></div>`).join('');
    const own=wallet?`<div class="card"><h2>Minha carteira · ${esc(personName(state.persona))}</h2><p class="hash">${esc(wallet.endereco)}</p>${badge(wallet.aprovada?'Carteira aprovada':'Não aprovada',wallet.aprovada?'success':'danger')}<div class="data-row"><span>Cotas livres</span><strong>${wallet.livre}</strong></div><div class="data-row"><span>Reservadas</span><strong>${wallet.reservado_em_ofertas}</strong></div><div class="data-row"><span>Saldo em USD</span><strong>${fmtUsd(wallet.dolares_usd)}</strong></div><h3>Movimentos</h3>${movements||'<p class="muted small">Sem movimentos.</p>'}</div>`:'';
    const operations=wallet?`<div class="card"><h2>Operações de carteira</h2><form data-form="marketOffer"><div class="field"><label>Quantidade de cotas para oferta</label><input name="cotas" type="number" min="1" step="1" required></div><div class="form-actions"><button class="button button-dark" type="submit">Publicar oferta</button></div></form><form data-form="marketTransfer" class="mt-16"><div class="form-grid"><div class="field"><label>Carteira de destino</label><input name="para" required pattern="0x[0-9a-fA-F]{40}"></div><div class="field"><label>Quantidade de cotas</label><input name="cotas" type="number" min="1" step="1" required></div></div><div class="form-actions"><button class="button button-outline" type="submit" value="verify">Verificar transferência</button><button class="button button-dark" type="submit" value="send">Transferir</button></div><input type="hidden" name="de" value="${esc(wallet.endereco)}"><div id="transferResult"></div></form></div>`:'';
    const simulation=`<div class="card"><h2>Simular preço</h2><form data-form="marketSimulation"><div class="form-grid"><div class="field full"><label>Endereço do vendedor</label><input name="vendedor" value="${esc(wallet?.endereco||'')}" required></div><div class="field"><label>Cotas</label><input name="cotas" type="number" min="1" step="1" required></div><div class="field"><label>Preço por cota (opcional)</label><input name="preco_por_cota_usd" type="number" min=".01" step=".01"></div></div><div class="form-actions"><button class="button button-outline" type="submit">Simular</button></div></form><div id="marketResult"></div></div>`;
    const content=`<div class="notice"><div>${esc(market.regra_de_preco)}. As operações são sujeitas às validações da API.</div></div><div class="stat-grid mt-16"><div class="stat"><span>Cotação</span><strong>${fmtUsd(market.parametros.cotacao_tela_usd)}</strong></div><div class="stat"><span>Ofertas abertas</span><strong>${(market.ofertas||[]).filter(o=>o.estado==='ABERTA').length}</strong></div><div class="stat"><span>Carência</span><strong>${market.parametros.carencia_meses} meses</strong></div></div>${own}${offers||'<div class="card"><p>Não há ofertas publicadas.</p></div>'}${operations}${simulation}<div class="card"><h2>Carteiras e regras de bloqueio</h2>${button('Consultar carteiras','loadWallets','outline')}${button('Códigos de bloqueio','marketCodes','outline')}<div id="walletList"></div><div id="marketCodes"></div></div>`;
    return shell('Mercado secundário','Consulte a carteira, negocie cotas e acompanhe propostas.',content,'market');
  }
  async function renderMachines(){
    const data=await api('/maquinas',{noPersona:true});
    const cards=Object.entries(data).map(([name,rows])=>`<div class="card"><h2>${esc(titleCase(name))}</h2><div class="machine-list">${rows.map(r=>`<div class="machine-row"><span>${esc(titleCase(r.de))}</span><small>${esc(titleCase(r.acao))} →</small><span>${esc((r.para||[]).map(titleCase).join(' / '))}</span></div>`).join('')}</div></div>`).join('');
    return shell('Máquinas de estados','Transições permitidas pelas regras do sistema.',cards,'machines','Transparência');
  }
  async function renderCases(){
    const rows=await api('/casos');
    return shell('Lista de casos','Protocolos acessíveis à equipe.', '<div class="card">'+(rows.map(c=>'<div class="data-row"><span>'+esc(c.protocolo)+' · '+esc(personName(c.titular))+'</span><strong>'+esc(titleCase(c.estado))+'</strong>'+button('Acompanhar','teamCase:'+c.id,'outline')+'</div>').join('')||'<p>Nenhum caso registrado.</p>')+'</div>','cases');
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

  async function render() {
    const root = $('#mainContent');
    root.innerHTML = '<div class="page-loading"><span class="loader"></span><span>Carregando informações…</span></div>';
    try { if(!allowedPage(state.page)||(!state.sandbox&&!isPublicPage(state.page)))state.page=profileHome();alignTeamPersona();saveState();syncHistory();updateHeader(); root.innerHTML = await buildPage(); }
    catch (error) {
      root.innerHTML = shell('Não foi possível carregar esta página', 'Verifique se o servidor da API está em execução e tente novamente.', `<div class="card"><div class="notice danger"><span class="notice-icon">!</span><div>${esc(error.message)}</div></div><div class="form-actions">${button('Tentar novamente', 'refresh', 'dark')}${button('Voltar ao início', 'home', 'outline')}</div></div>`, state.page);
      explainError(error);
    }
    if (state.mode !== 'sandbox') {
      $$('[data-page], [data-action]', root).forEach(el => {
        const name = el.dataset.page || el.dataset.action?.split(':')[0];
        if (name === 'demo' || name === 'caseAssessor' || name === 'showPersonas' || (pages.some(p => p.id === name) && !allowedPage(name))) el.hidden = true;
      });
    }
    root.focus({ preventScroll: true });
    const caseSelect = $('#caseSelect');
    if (caseSelect) caseSelect.addEventListener('change', () => { state.caseId = Number(caseSelect.value); saveState(); render(); });
    const score = $('#facialScore'); if (score) score.addEventListener('input', () => { $('#facialValue').textContent = Number(score.value).toLocaleString('pt-BR', {minimumFractionDigits:2, maximumFractionDigits:2}); });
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
      const selectMatchingEventDocument = () => {
        const index = state.docs.findIndex(doc => doc.sobre === deceased.value && doc.tipo === 'atestado_obito');
        if (index >= 0) eventDoc.value = String(index);
      };
      selectMatchingEventDocument();
    }
  }

  async function doAction(action, element) {
    const [name, ...parts] = action.split(':');
    try {
      if (name === 'login') return openLogin(parts[0], parts[1] || '');
      if (name === 'authView') { state.authView=parts[0]==='register'?'register':'login'; return render(); }
      if (name === 'addBeneficiary' && state.page==='owner') { $('#beneficiaryRows').insertAdjacentHTML('beforeend',beneficiaryRow()); updateBeneficiaryRows(); return; }
      if (name === 'removeBeneficiary' && state.page==='owner') { const rows=$$('[data-beneficiary-row]'); if(rows.length>1) element.closest('[data-beneficiary-row]').remove(); updateBeneficiaryRows(); return; }
      if (name === 'exitPortal') { state.mode = 'portal'; state.role = ''; state.accountEmail=''; state.page = 'home'; state.caseId = null; state.quinhaoId = null; saveState(); return render(); }
      if (name === 'demo') return enterDemo();
      if (pages.some(p => p.id === name) && !allowedPage(name)) return openPage(name);
      if (state.mode !== 'sandbox' && ['createSandbox','showPersonas','switchPersona','caseAssessor','advanceClock','resetClock','checkInactivity','runActiveSearch','cleanSandboxes','verifyAudit','tamperAudit','anchorAudit'].includes(name)) throw new Error('Ação disponível apenas no sandbox.');
      switch (name) {
        case 'createSandbox': await createSandbox(); return;
        case 'services': state.page = 'services'; break;
        case 'refresh': break;
        case 'showPersonas': state.page = 'demo'; break;
        case 'switchPersona': state.persona = parts[0]; saveState(); updateHeader(); toast(`Perfil alterado para ${personName(state.persona)}.`); state.page = pageForPersona(state.persona); break;
        case 'openQuinhao': state.quinhaoId = Number(parts[0]); saveState(); state.page = 'quinhao'; break;
        case 'loadSimulation': state.quinhaoId = Number(parts[0]); state.page = 'simulation'; break;
        case 'sendDocument': {
          const id = Number(parts[0]); const doc = state.docs[Number(parts[1])];
          await api(`/quinhoes/${id}/documentos`, { method: 'POST', body: { documento: cleanDoc(doc) } });
          toast('Documento enviado para análise.', 'success'); state.quinhaoId = id; state.page = 'quinhao'; break;
        }
        case 'proofOfLife': {if(!window.confirm('Confirma que está vivo? Um caso sucessório aberto será revogado.'))return;const r=await api('/titular/prova-de-vida',{method:'POST',body:{}});toast(r.caso_revogado?'Prova de vida registrada. Caso #'+r.caso_revogado+' revogado.':'Confirmação de vida registrada.','success');state.page='owner';break;}
        case 'revokeInstruction': if(!window.confirm('Revogar a instrução vigente? O histórico será preservado.'))return; await api('/titular/instrucoes/revogar', { method: 'POST', body: {} }); toast('Instrução revogada.', 'success'); state.page = 'owner'; break;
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
          await api('/casos/' + id + '/confirmacoes', { method:'POST',body:{} });
          toast('Manifestação registrada.', 'success'); state.page = 'guardian'; break;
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
          const result = await api('/sistema/verificar-inatividade', { method: 'POST', body: {}, noPersona: true }); toast(`${result.alertas_abertos ?? 0} alerta(s) de prova de vida encontrado(s).`, 'success'); state.page = 'demo'; break;
        }
        case 'runActiveSearch': {
          const result = await api('/sistema/busca-ativa', { method: 'POST', body: {}, noPersona: true }); toast(`${result.buscas_abertas ?? 0} busca(s) ativa(s) atualizada(s).`, 'success'); state.page = 'assessor'; break;
        }
        case 'cleanSandboxes': {
          const result = await api('/sistema/limpar-sandboxes', { method: 'POST', body: {}, noSandbox: true, noPersona: true }); toast(`${result.removidos} sandbox(s) expiradas removidas.`, 'success'); state.page = 'demo'; break;
        }
        case 'verifyAudit': {
          const result = await api('/auditoria/verificar', { noPersona: true }); toast(result.integra ? 'A cadeia de hash está íntegra.' : `Falha na cadeia no evento ${result.quebra_no_seq}.`, result.integra ? 'success' : 'error'); state.page = 'audit'; break;
        }
        case 'tamperAudit': {
          const yes = window.confirm('Simular adulteração na trilha desta sandbox? Esta ação é intencional e altera um registro fictício.'); if (!yes) return;
          await api('/demo/simular-adulteracao', { method: 'POST', body: {}, noPersona: true }); toast('Adulteração simulada. Execute a verificação para visualizar a falha.', 'error'); state.page = 'audit'; break;
        }
        case 'anchorAudit': await api('/auditoria/ancorar', { method: 'POST', body: {} }); toast('Solicitação de ancoragem concluída.', 'success'); state.page = 'audit'; break;
        case 'useCode': {
          const code=parts[0];state.page='access';await render();const field=$('#accessCode');if(field){field.value=code;field.focus();}return;
        }
        case 'selectContest': state.caseId=Number(parts[0]);state.page='contest';break;
        case 'teamCase': state.caseId=Number(parts[0]);state.persona='carlos';state.page='protocol';break;
        case 'loadCora': {const r=await api('/regras/exemplo-C',{noPersona:true});$('#ruleYaml').value=r.yaml;return;}
        case 'tour': {
          const j=state.journeys.find(x=>x.id===parts[0]),i=Number(parts[1]),s=j?.passos[i];if(!s)return;
          state.tourVisited[j.id]=[...new Set([...(state.tourVisited[j.id]||[]),i])];
          if(s.persona)state.persona=s.persona;state.page=tourPage(s.rota,s.persona);break;
        }
        case 'marketAccept':
        case 'marketCancelProposal':
        case 'marketCancelOffer':
        case 'marketSettle': {
          if(!window.confirm('Confirma esta operação de mercado?'))return;
          const routes={marketAccept:'propostas/'+parts[0]+'/aceite',marketCancelProposal:'propostas/'+parts[0]+'/cancelamento',marketCancelOffer:'ofertas/'+parts[0]+'/cancelamento',marketSettle:'propostas/'+parts[0]+'/liquidacao'};
          await api('/mercado/'+routes[name],{method:'POST',body:{}});toast('Operação registrada.','success');break;
        }
        case 'marketCodes':{const rows=await api('/mercado/codigos',{noPersona:true});$('#marketCodes').innerHTML=rows.map(r=>'<div class="data-row"><strong>'+esc(r.codigo)+' · '+esc(r.nome)+'</strong><span>'+esc(r.motivo)+'</span></div>').join('');return;}
        case 'loadWallets': {
          const wallets = await api('/mercado/carteiras', { noPersona: true });
          const host = $('#walletList'); if (host) host.innerHTML = `<div class="table-wrap mt-12"><table><thead><tr><th>Endereço</th><th>Aprovação</th></tr></thead><tbody>${wallets.map(w => `<tr><td class="hash">${esc(w.endereco)}</td><td>${badge(w.aprovada?'Aprovada':'Não aprovada',w.aprovada?'success':'warning')}${state.mode==='sandbox'&&state.personas.find(p=>p.chave===state.persona)?.tipo==='analista'?`<form data-form="walletApproval" data-address="${esc(w.endereco)}"><input name="motivo" required placeholder="Motivo do cadastro"><button type="submit" value="${w.aprovada?'false':'true'}" class="button button-outline">${w.aprovada?'Reprovar':'Aprovar'}</button></form>`:''}</td></tr>`).join('')}</tbody></table></div>`;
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
    if (p.tipo === 'assessor') return 'assessor';
    if (p.tipo === 'analista') return 'analyst';
    if (p.tipo === 'executor') return 'executor';
    if (p.tipo === 'auditor') return 'audit';
    if (['antonio','giulia'].includes(key)) return 'owner';
    if (['helena','rui','joana','beatriz','paolo','elena','bianchi'].includes(key)) return 'guardian';
    if (['sofia','pedro','luca','chiara','marco'].includes(key)) return key === 'pedro' ? (state.caseId ? 'protocol' : 'reportDeath') : 'access';
    return ['ines','otto'].includes(key)?'market':'services';
  }

  async function handleForm(form) {
    const fd = new FormData(form);
    const get = key => fd.get(key);
    const values = Object.fromEntries(fd.entries());
    const submitter = form.querySelector('button[type="submit"]:focus');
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
          const result = await api('/publico/sou-beneficiario', { method: 'POST', body: { nome: get('nome'), data_nascimento: get('data_nascimento') }, noSandbox: true, noPersona: true });
          toast(result.mensagem, 'success'); form.reset(); return;
        }
        case 'access': {
          const result = await api('/acesso', { method: 'POST', body: { codigo: String(get('codigo')).trim().toUpperCase() } });
          state.quinhaoId = result.quinhao_id; saveState(); toast('Código aceito. Você já pode acompanhar seu quinhão.', 'success'); state.page = 'quinhao'; break;
        }
        case 'identity': {
          const doc = cleanDoc(state.docs[Number(get('identityIndex'))]);
          const other = fd.getAll('otherDocs').map(i => cleanDoc(state.docs[Number(i)])).filter(Boolean);
          const id = Number(form.dataset.id);
          const result = await api(`/quinhoes/${id}/identidade`, { method: 'POST', body: { documento: doc, placar_facial_simulado: Number(get('facialScore')), outros_documentos: other } });
          toast(`Identidade enviada. Estado atual: ${titleCase(result.estado)}.`, 'success'); state.quinhaoId = id; state.page = 'quinhao'; break;
        }
        case 'choice': {
          const id = Number(form.dataset.id); const saida = get('saida');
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
          await api('/titular/instrucoes', {method:'POST',body:{indicacoes:indications,guardioes:guards,observacao:get('observacao')||null}});
          toast('Nova versão publicada e registrada.','success'); state.page='owner'; break;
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
    if (pageButton) {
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
