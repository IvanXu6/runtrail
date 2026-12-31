/**
 * In-memory state/serialization test for this project's own JavaScript.
 * No browser, Web server, GUI, network or disk writes. Does not test layout.
 */
import fs from 'node:fs';
import assert from 'node:assert/strict';
import vm from 'node:vm';
import {webcrypto} from 'node:crypto';

const read=f=>fs.readFileSync(new URL('../'+f,import.meta.url),'utf8');
const html=read('index.html');
const nodes=new Map();
const output=[];
const el=selector=>{
  if(!nodes.has(selector))nodes.set(selector,{
    hidden:false, value:'', style:{}, innerHTML:'',textContent:'',className:'',
    remove(){},focus(){},setAttribute(){},showModal(){},close(){},
  });
  return nodes.get(selector);
};
const radio=['0','1'].map(value=>({value}));
const document={
  documentElement:{},querySelector:el,body:{append(){}},
  querySelectorAll:selector=>selector==='[name=choose]'?radio:[],
  createElement:()=>({click(){},remove(){}})
};
el('#data').textContent=html.match(/<script type="application\/json" id="data">([^]*?)<\/script>/)[1];
const window={addEventListener(){}};
const context=vm.createContext({document,window,TextEncoder,crypto:webcrypto,Blob,
  URL:{createObjectURL(blob){output.push(blob);return 'blob:memory'},revokeObjectURL(){}},
  setTimeout:fn=>fn(),confirm:()=>true});
const run=code=>vm.runInContext(code,context);
const js=read('ui/desk.js');
assert.ok(html.includes(js));
await run(js);
assert.equal(window.__ready,true);
assert.match(el('#result').innerHTML,/<strong>B<\/strong>/);
assert.match(el('#work').innerHTML,/src\/refund.py/);
run('showFile("src/refund.py")');assert.match(el('#content').innerHTML,/12cfe1301dde/);
run('reportDetail()');assert.match(el('#content').innerHTML,/test_full_refund/);
radio[0].onchange();assert.match(el('#next').textContent,/不能沿用/);
const memo='先核实。<a>data only</a>';
el('#note').value=memo;el('#note').oninput();
el('#export').onclick();el('#handoff').onclick();
const ticket=JSON.parse(await output[0].text());
const md=await output[1].text();
assert.equal(ticket.review.selected,'A');
assert.equal(ticket.review.note,memo);
assert.match(md,/整体建议 · 仅 B 可参考原报告/);
assert.match(md,/人工选择 · A\s+A · 不能沿用原结果/);
assert.match(md,/操作者填写。请核实输入清单外的配置/);
assert.equal((md.match(/可参考原报告/g)||[]).length,1);
run('how()');assert.match(el('#content').innerHTML,/配置/);
assert.equal(JSON.parse(ticket.payload).assessment.matching.join(),'B');
for(const needle of [memo,'src/refund.py','refund.xml','test_full_refund','049b68f93cd8'])assert.ok(md.includes(needle));
run('current=1;draw();detail(1)');
assert.match(el('#content').innerHTML,/test_small_charge/);
assert.match(el('#content').innerHTML,/release/);
assert.match(el('#result').innerHTML,/优先在 B 重跑/);
assert.match(el('#result').innerHTML,/test_small_charge/);
assert.match(el('#next').textContent,/可暂不选目录/);
radio[1].onchange();
assert.match(el('#next').textContent,/test_small_charge/);
assert.match(run('plainMarkdown()'),/原报告未收录 · tests.test_capture::test_small_charge/);
assert.match(run('plainMarkdown()'),/优先在 B 重跑/);
run('current=2;draw()');
assert.match(el('#result').innerHTML,/缺少原始测试报告/);
assert.match(el('#result').innerHTML,/refund.xml · SHA-256 049b68f93cd8/);
radio[1].onchange();
assert.match(el('#next').textContent,/先找回 refund.xml/);
assert.match(el('#work').innerHTML,/src\/refund.py/);
assert.doesNotMatch(run('plainMarkdown()'),/当时通过|test_full_refund · passed/);
run('reportDetail()');assert.match(el('#content').innerHTML,/无法核实历史用例/);
run('current=3;draw();detail(1)');
assert.match(el('#result').innerHTML,/test_zero_is_rejected/);
assert.doesNotMatch(el('#result').innerHTML,/test_full_refund/);
assert.match(el('#content').innerHTML,/当时通过/);
assert.match(el('#content').innerHTML,/本次范围外的失败/);
radio[1].onchange();
assert.match(el('#next').textContent,/test_zero_is_rejected/);
assert.doesNotMatch(el('#next').textContent,/test_full_refund/);
const mixed=run('plainMarkdown()');
assert.match(mixed,/当时通过 · tests.test_refund::test_zero_is_rejected/);
assert.match(mixed,/本次范围外的失败 · tests.test_refund::test_full_refund/);
assert.doesNotMatch(mixed,/先查失败用例/);
const pick=async obj=>el('#pick').onchange({target:{files:[{size:4000,text:async()=>JSON.stringify(obj)}]}});
const edited=JSON.parse(ticket.payload);
edited.assessment.rows[0].caseHistory.passed.push('invented');
const payload=JSON.stringify(edited);
const sum=Buffer.from(await webcrypto.subtle.digest('SHA-256',new TextEncoder().encode(payload))).toString('hex');
await pick({...ticket,payload,sha256:sum});
assert.equal(el('#problem').hidden,false);
await pick(ticket);
assert.equal(el('#note').value,memo);
assert.equal(run('review().selected'),'A');
assert.equal(el('#problem').hidden,true);
await pick({...ticket,sha256:'0'.repeat(64)});
assert.equal(el('#problem').hidden,false);
assert.equal(run('review().selected'),'A');
assert.equal(el('#note').value,memo);
el('#lang').onclick();assert.match(el('#result').innerHTML,/matches/);
// Optional extra cases are JSON exports, never scripts.
for(const path of process.argv.slice(2)){
  const obj=JSON.parse(fs.readFileSync(path,'utf8')), saved=JSON.parse(obj.payload);
  await pick(obj);
  assert.equal(el('#problem').hidden,true);
  assert.equal(run('record().sha256'),obj.sha256);
  if(!saved.version){
    assert.match(el('#foot').innerHTML,/Original 1\.0\.0 advice/);
    assert.equal(run('record().payload'),obj.payload);
    continue;
  }
  const a=saved.assessment;
  if(saved.version==='1.0.1'){
    assert.match(el('#foot').innerHTML,/Original 1\.0\.1 advice/);
    assert.equal(run('record().payload'),obj.payload);
  }
  for(const lang of [1,0]){
    if(run('Number(en)')!==lang)el('#lang').onclick();
    if(!a.matching.length)assert.ok(el('#result').innerHTML.includes(run('e(overall())')));
    radio[0].onchange();
    assert.equal(el('#next').textContent,a.byFolder[0].next[lang]);
    const text=run('plainMarkdown()');
    assert.ok(text.includes(a.overview[lang])&&text.includes(a.scopeNotice[lang]));
    if(a.action==='recover_report')assert.ok(text.includes(a.expectedReport.sha256));
    if(a.action==='inspect_failures')assert.ok(text.includes(a.failedTests[0]));
    if(saved.version==='1.0.2'){
      if(!a.verifiedReport)assert.ok(!text.includes(lang?'Passed in XML':'当时通过'));
      for(const r of a.rows){
        for(const names of Object.values(r.caseHistory||{}))for(const name of names)assert.ok(text.includes(name));
      }
    }
  }
  if(!run('en'))el('#lang').onclick();
}
console.log('PASS: in-memory UI rendering, scoped handover, export, import, rollback, EN. Extra snapshots:',process.argv.length-2);
