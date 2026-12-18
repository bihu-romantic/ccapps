// Verify the actual page batch controller with isolated API and DOM substitutes.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const html = fs.readFileSync('ccAPPSdb/quote/templates/quote/ctp.html', 'utf8');
const source = html.slice(html.indexOf('const checked=new Set();'), html.indexOf('function resultSummary(row)'));
function row(id, status='inquiry', priority=10) {
  return {id, name:id, status, due:'2026-12-01', request_options:{priority}};
}
function setup(rows, request) {
  const nodes = new Map();
  function $(id) {
    if (!nodes.has(id)) nodes.set(id, {textContent:'', children:[], replaceChildren(){this.children=[];}, appendChild(child){this.children.push(child);}});
    return nodes.get(id);
  }
  const context = {all:rows, filtered:rows, page:1, size:8, selected:null, busy:false,
    $, quantityText:String, moneyText:String, options:r=>r.request_options, document:{createElement:()=>({textContent:''}),querySelectorAll:()=>[]}};
  vm.createContext(context);
  vm.runInContext(source, context);
  Object.assign(context, {requestQuote:request, buttons(){}, draw(){}, show(){}, message(){}});
  vm.runInContext('all.forEach(row=>checked.add(row.id))', context);
  return context;
}
(async()=>{
  let active=0, peak=0, stock=1;
  const order=[];
  const c=setup([row('B','inquiry',20),row('A','inquiry',10),row('C','canceled',30)], async(action,{id})=>{
    active++;peak=Math.max(peak,active);order.push(id);
    await new Promise(resolve=>setTimeout(resolve,5));active--;
    if(!stock)throw Error('成本数据异常');stock--;
    return {...row(id,'quoted'),quote_data:{total_with_tax:100}};
  });
  await c.bulkExecute('quote');
  assert.deepEqual(order,['A','B']);assert.equal(peak,1);
  assert.equal(c.all.find(r=>r.id==='A').status,'quoted');
  assert.match(c.$('ctp-batch-summary').textContent,/成功 1 条，失败 1 条，跳过 1 条/);
  assert.equal(vm.runInContext("checked.has('A')",c),true);
  assert.equal(vm.runInContext("checked.has('B')",c),true);
  let calls=[];
  const confirm=setup([row('inquiry'),row('priced','quoted')],async(action,{id})=>{calls.push(id);return row(id,'confirmed');});
  await confirm.bulkExecute('confirm');assert.deepEqual(calls,['priced']);
  assert.match(confirm.$('ctp-batch-summary').textContent,/成功 1 条，失败 0 条，跳过 1 条/);
  calls=[];
  const disconnected=setup([row('A'),row('B')],async(action,{id})=>{calls.push(id);const error=Error('响应未知');error.uncertain=true;throw error;});
  await disconnected.bulkExecute('quote');assert.deepEqual(calls,['A']);assert.equal(disconnected.busy,false);
  assert.match(disconnected.$('ctp-batch-summary').textContent,/成功 0 条，失败 1 条，跳过 1 条/);
  assert.equal(vm.runInContext('checked.size',disconnected),2);
  console.log('PASS: sequential batch prices, priority order, per-row failures, confirmation guards, unknown-response stop, selection retention.');
})().catch(error=>{console.error(error);process.exitCode=1;});
