'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

const script = fs.readFileSync(process.argv[2] || 'index.html', 'utf8');
const namedHandler = script.match(/function resetDemo\(\)\s*\{[\s\S]*?\n\}/)?.[0];
const oldHandler = script.match(/el\('reset-data'\)\.addEventListener\('click',\(\)=>\{([^\n]*?)\}\);el\('restore-docs'\)/)?.[1];
assert.ok(namedHandler || oldHandler, 'Cannot locate Reset demo handler');
function attempt({failure, signedIn, accepted}) {
  let records = 2, queue = 1;
  const messages = [];
  const context = {
    role: signedIn ? 'editor' : 'viewer',
    confirm: () => accepted, seed: () => [],
    persist: (next) => {
      if (failure) throw new Error('test save error');
      records = next.length;
    },
    localStorage: {removeItem:()=>{queue = 0;}},
    rehearsalKey: 'test-queue', rehearsalCount: () => {}, passportDrafts: new Map(), fillStoredPolicies: () => {},
    renderAll: () => {},
    notice: (text, type) => messages.push({text,type}),
  };
  vm.runInNewContext(namedHandler ? namedHandler + '\nresetDemo()' : '(()=>{' + oldHandler + '})()', context);
  return {records, queue, messages};
}

for (const conditions of [
  {failure:true,signedIn:true,accepted:true},
  {failure:false,signedIn:false,accepted:true},
  {failure:false,signedIn:true,accepted:false},
]) {
  const {records, queue} = attempt(conditions);
  assert.equal(records, 2);
  assert.equal(queue, 1);
}
const {records, queue} = attempt({failure:false,signedIn:true,accepted:true});
assert.equal(records, 0);
assert.equal(queue, 0, 'Demo reset promised to remove all created records, but retained the local queue');
console.log('PASS queue reset, without changes for cancelled, viewer and failed resets');
