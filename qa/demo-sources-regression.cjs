'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const html = fs.readFileSync(process.argv[2] || 'index.html', 'utf8');
const runtime = html.match(/function activateKnowledgeVersion\(key\)\{[\s\S]*?\n\}/)?.[0];
const source = {sourceUrl:'https://example.invalid/wiki/1', version:'1', title:'Test', text:'Sample instruction', effectiveFrom:'2026-01-01T00:00Z', scope:'Demo', key:'example'};
const state = {documents:[]};
const context = {
  role:'editor',
  window:{RuleShiftKB:{activate:()=>({status:'activated',state:[source]})}},
  kbVersions:()=>[],
  saveAction:callback=>{callback(state);return true;},
  el:()=>({}), uid:()=> 'test-id', now:()=> '2026-12-16T00:00Z'
};
assert.ok(runtime);
vm.runInNewContext(runtime+'\nactivateKnowledgeVersion("example")',context);
let failed = false;
function check(label, f) {
  try { f(); console.log('PASS',label); } catch (e) { failed = true; console.error('FAIL',label, e.message); }
}
for (const id of ['data-type','doc-origin']) {
  const control=html.match(new RegExp('<select id="'+id+'">([\\s\\S]*?)</select>'))?.[1];
  check(id + ' only offers synthetic records', () => {
    assert.ok(control);
    assert.deepEqual([...control.matchAll(/<option value="([^"]+)"/g)].map(x=>x[1]), ['demo']);
  });
}
check('newly activated demo snapshot is stored as synthetic', () => {
  assert.equal(state.documents[0].origin,'demo');
  assert.equal(state.documents[0].sourceName,'Учебный локальный снимок');
});
check('compatible legacy backup retains both existing origin values', () => {
  assert.ok(html.includes("const origin=o=>o==='demo'||o==='deidentified'"));
});
process.exitCode=Number(failed);
