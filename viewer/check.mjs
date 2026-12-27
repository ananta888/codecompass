import {build} from 'esbuild';
import assert from 'node:assert/strict';
async function compile(name){
 const r=await build({entryPoints:['app/'+name+'.ts'],bundle:true,format:'esm',write:false});
 return import('data:text/javascript;base64,'+Buffer.from(r.outputFiles[0].contents).toString('base64'));
}
const {Atlas,normalize}=await compile('atlas');
const {magnitude,zeros}=await compile('zeta');
for(const t of zeros)assert.ok(magnitude(.5,t)<1e-10);
const graph=new Atlas(normalize({nodes:[{id:'a',domain:'X'},{id:'b',domain:'Y'},{id:'c',domain:'Y'}],edges:[{source:'a',target:'b'},{source:'a',target:'c'}]},'test'));
assert.equal(graph.overview.edges[0].multiplicity,2);
assert.equal(graph.around('b').nodes.length,2);
assert.equal(graph.around('a').edges.length,2);
assert.throws(()=>normalize({nodes:[{id:'a'},{id:'a'}],edges:[]},'dup'));
assert.throws(()=>normalize({nodes:[{id:'a'}],edges:[{source:'a',target:'b'}]},'bad'));
console.log('OK');
