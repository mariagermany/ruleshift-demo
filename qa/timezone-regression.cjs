'use strict';
const assert = require('node:assert/strict');
const kb = require('../kb-versions');
const appeal = require('../appeal-engine');
const vm=require('node:vm');
const fs=require('node:fs');
const passportCode = fs.readFileSync('index.html','utf8').match(/function validZone\(s\)\{[\s\S]*?\n\}/)[0];
const passportZone = vm.runInNewContext(passportCode+'\nvalidZone');
const source = {title:'Test',text:'A synthetic instruction.',version:'1',sourceUrl:'https://example.invalid/wiki/1'};
const statuses = [];
for(const [offset,valid] of [['+23:30',false],['-20:00',false],['+14:30',false],['-12:30',false],['-00:00',false],['+14:00',true],['-12:00',true],['+05:45',true],['+00:00',true],['Z',true]]){
 const effectiveFrom = '2026-02-01T09:00'+offset;
 const row = kb.apply([],{...source,effectiveFrom});
 if ((row.status==='new') !== valid) statuses.push('KB '+offset+' '+row.status);
 const result=appeal.evaluateGreeting({project:'demo-support',closeAt:'2026-02-01T09:00'+offset,returnedAt:'2026-02-01T09:05'+offset,firstAgentAt:'2026-02-01T09:06'+offset,customerGreeted:false,differentAgent:false,previousAgentSaidGoodbye:false,transferred:false});
 if (result.status !== (valid?'not_required':'review')) statuses.push('Appeals '+offset+' '+result.status);
 if (offset!=='Z' && passportZone('UTC'+offset)!==valid) statuses.push('Passport '+offset+' permits invalid or rejects valid');
}
assert.deepEqual(statuses,[]);
console.log('PASS 29 timezone assertions across KB, approvals and change passport');
