// Testes de regressão de inicialização, com DOM e API simulados.
import { readFile } from 'node:fs/promises';

async function checkStartup(source) {
  const makeElement = (dataset = {}) => ({
    dataset, hidden: false, innerHTML: '', textContent: '',
    classList: { toggle() {}, add() {}, remove() {} },
    setAttribute() {}, addEventListener() {}, focus() {}, appendChild() {},
    querySelector() { return null; },
    querySelectorAll() { return [{dataset:{page:'owner'}},{dataset:{page:'faq'}}]; }
  });
  function fixture(saved = {}) {
    const required = ['mainContent','personaControl','demoRibbon','portalAccount','exitPortal','enterPortal','sandboxEntry','personaSelect','sandboxLabel','newSandbox','menuToggle','contrastToggle','fontUp','fontDown','toastRegion','mobileMenu'];
    const els = Object.fromEntries(required.map(id => ['#'+id, makeElement()]));
    const footer = [makeElement({page:'audit'}),makeElement({page:'faq'})];
    const doc = {
      querySelector(sel) { return els[sel] || (sel === 'footer [data-page]' ? footer[0] : null); },
      querySelectorAll(sel) { return sel === 'footer [data-page]' ? footer : sel === '.nav-link' ? [makeElement({page:'home'})] : []; },
      addEventListener() {}, createElement() { return makeElement(); }
    };
    const win = { sessionStorage: { getItem(k) { return saved[k] || null; }, setItem(k,v) { saved[k]=v; } }, setTimeout() {} };
    let calls = [];
    const fetch = async path => { calls.push(path); return {ok:true,text:async()=>JSON.stringify(path.endsWith('/personas')?[{chave:'pedro',nome:'Pedro',tipo:'cliente'}]:{})}; };
    const start = source.replace('  loadSession().catch(error => {','  return { loadSession, openLogin, render, state };\n  loadSession().catch(error => {');
    if (start === source) throw Error('Test hook missing');
    const app = new Function('document','window','fetch','AbortController','setTimeout','clearTimeout',start.replace('(() => {','return (() => {'))(doc,win,fetch,class {signal={};abort(){}},()=>1,()=>{});
    return {app,root:els['#mainContent'],footer,calls};
  }
  function assert(ok, msg) { if (!ok) throw Error(msg); }
  const fresh = fixture();
  await fresh.app.loadSession();
  assert(fresh.root.innerHTML.includes('Proteja o futuro.'),'Página inicial não renderizou');
  assert(fresh.calls.length === 0,'Página pública depende da API');
  assert(fresh.footer[0].hidden && !fresh.footer[1].hidden,'Visibilidade do rodapé incorreta');
  await fresh.app.openLogin('owner');
  assert(fresh.root.innerHTML.includes('Identifique-se'),'Entrada de titular não renderizou');
  const saved = fixture({'cd.sandbox':'teste','cd.persona':'pedro','cd.role':'citizen'});
  await saved.app.loadSession();
  assert(saved.root.innerHTML.includes('Olá, Pedro'),'Sessão existente não renderizou: '+saved.root.innerHTML.slice(0,300));
  assert(saved.calls.includes('/api/demo/personas'),'Sessão não consultou personas');
  return ['Página inicial sem API','Filtragem dos links','Entrada por perfil','Sessão existente restaurada'];
}

const source = await readFile(new URL('../src/app.js', import.meta.url), 'utf8');
for (const result of await checkStartup(source)) console.log('OK:', result);
