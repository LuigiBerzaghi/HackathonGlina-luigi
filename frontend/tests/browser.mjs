import assert from 'node:assert/strict';
import { chromium } from 'playwright';

const base = process.env.TEST_BASE_URL || 'http://127.0.0.1:8765';
const browser = await chromium.launch({headless:true});
const sandboxes = new Set();
const visible = l => l.waitFor({state:'visible',timeout:30000});
async function journey(id, viewport, total) {
  const context = await browser.newContext({viewport});
  const page = await context.newPage();
  const errors = [];
  page.on('pageerror',e=>errors.push(e.message));
  page.on('dialog',d=>d.accept());
  const panel = page.locator('#tourPanel');
  const progress = n=>panel.locator('[role="progressbar"][aria-valuenow="'+n+'"]');
  const next = panel.locator('[data-action="tourNext:'+id+'"]');
  const check = async()=>{
    await page.locator('.page-loading').waitFor({state:'detached',timeout:30000});
    assert.equal(await page.getByRole('heading',{name:'Não foi possível carregar esta página'}).count(),0);
    assert.equal(await page.getByRole('heading',{name:'Não foi possível iniciar o portal'}).count(),0);
    assert.equal(await page.getByRole('heading',{name:'Esta tela não é deste perfil'}).count(),0);
    assert.deepEqual(errors,[]);
  };
  let n=1, choices=0, dossier=false;
  try {
    await page.goto(base);
    await page.getByRole('button',{name:/Experimentar agora/}).click();
    const start=page.locator('[data-action="tourStart:'+id+'"], [data-action="tourNext:'+id+'"]').first();
    await visible(start);await start.click();
    await visible(progress(1));await check();
    assert.equal(Number(await progress(1).getAttribute('aria-valuemax')),total);
    const sb=await page.evaluate(()=>sessionStorage.getItem('cd.sandbox'));
    assert(sb&&!sandboxes.has(sb),'Sandbox não isolada');
    sandboxes.add(sb);
    for(n=2;n<=total;n++){
      await visible(next);await next.click();await visible(progress(n));await check();
      if(id==='sofia'&&n===7){
        await page.reload();await visible(progress(n));await check();
        assert.equal(await page.evaluate(()=>sessionStorage.getItem('cd.sandbox')),sb);
      }
      if(await page.locator('.dossier').count())dossier=true;
      const form=page.locator('form[data-form="choice"]');
      if(await form.count()){
        const radios=form.locator('input[name="saida"]');
        assert(await radios.count()>0);
        const checked=form.locator('input[name="saida"]:checked');
        if(choices===0){
          assert.equal(await checked.count(),0,'Nenhuma saída deve ser pré-selecionada');
          assert.equal(await form.evaluate(f=>f.checkValidity()),false);
          if(id==='moretti'){assert.equal(await radios.count(),1);assert.equal(await radios.first().getAttribute('value'),'custodia_menor');}
        }
        choices++;
      }
      const review=page.getByRole('button',{name:'Rever escolha',exact:true});
      if(choices>0 && await review.count() && !(await form.count())){
        await review.click();await visible(form);await check();
        const checked=form.locator('input[name="saida"]:checked');
        assert.equal(await checked.count(),1,'Escolha registrada não restaurada');
        assert.equal(await checked.getAttribute('value'),id==='sofia'?'venda_secundario':'custodia_menor');
        choices++;
      }
    }
    await visible(panel.getByText('Jornada concluída.',{exact:true}));
    if(id!=='extras'){assert(choices>=2,'Escolha não verificada');assert(dossier,'Comprovante ausente');}
    console.log('Chromium: '+id+' — '+total+' etapas; sandbox isolada, sem erros de página');
  }catch(e){
    await page.screenshot({path:'frontend/tests/browser-failure.png',fullPage:true}).catch(()=>{});
    console.error('Jornada:',id,'passo:',n,await page.locator('#mainContent').innerText().catch(()=>''));
    throw e;
  }finally{await context.close();}
}
try {
  await journey('sofia',{width:390,height:844},29);
  await journey('moretti',{width:1280,height:800},18);
  await journey('extras',{width:390,height:844},11);
  assert.equal(sandboxes.size,3);
}finally{await browser.close();}
