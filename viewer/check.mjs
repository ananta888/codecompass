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

const {demos,demoKind,experiments,isDiscrete,explanation}=await compile('function-demos');
const expected={Summe:['sum',3,4],Subtraktion:['difference',1,1],Multiplikation:['product',2,-2],Betrag:['absolute',3,3],Sinus:['sine',0,1],Exponentialfunktion:['exponential',2,.5],Differentialrechnung:['derivative',3,2],Integralrechnung:['integral',2,-2],'Komplexe Zahl':['complex',Math.sqrt(5),Math.sqrt(5)],Division:['ratio',4,2],Potenz:['power',2.25,-3.375]};
for(const [title,[key,before,after]] of Object.entries(expected)){
 assert.equal(demoKind(title),key);
 const d=demos[key],e=experiments[key];
 assert.ok(Math.abs(d.f(...e.from)-before)<1e-10);
 assert.ok(Math.abs(d.f(...e.to)-after)<1e-10);
 assert.ok(explanation[key].length>25&&!explanation[key].includes('=>'));
}
assert.equal(demoKind('Riemann-Integral'),'square');
assert.equal(demoKind('Nullstelle'),'square');
assert.equal(demoKind('Integralrechnung in Riemann-Flächen'),'square');
assert.equal(isDiscrete('power'),true);
assert.equal(isDiscrete('sine'),false);
for(const [kind,d] of Object.entries(demos)) {
 const e=experiments[kind];
 for(const p of [d.start,e.from,e.to]){
  assert.ok(p[0]>=d.x[0]&&p[0]<=d.x[1]&&p[1]>=d.y[0]&&p[1]<=d.y[1]);
  assert.ok(Number.isFinite(d.f(...p)));
 }
}
console.log('27 function experiments: verified mappings, bounds and numerical comparisons');

const {predictionFor}=await compile('function-demos');
for(const kind of Object.keys(demos)){
 for(let level=0;level<5;level++){
  const p=predictionFor(kind,level);
  assert.equal(p.choices.length,3);assert.equal(new Set(p.choices).size,3);
  assert.ok(p.correct>=0&&p.correct<3);
  assert.ok(Math.abs((p.after-p.before)-p.delta)<1e-10);
  if(level<2){const delta=Number(p.delta.toFixed(kind==='zeta'?5:3));assert.equal(p.correct,delta>0?0:delta<0?1:2)}
  else assert.equal(Number(p.choices[p.correct].replace(',','.')),Number(p.delta.toFixed(kind==='zeta'?5:3)));
 }
}
console.log('135 guided prediction variants verified against actual experiment values');

const newExpected={"Logarithmus":["logarithm",2,1],"Determinante":["determinant",3,0],"Skalarprodukt":["dot",3,0],"Euklidische Norm":["norm",1.4142135623730951,2.8284271247461903],"Euklidischer Abstand":["norm",1.4142135623730951,2.8284271247461903],"Satz des Pythagoras":["pythagoras",5,7.211102550927978],"Varianz (Stochastik)":["variance",4,0],"Wahrscheinlichkeit":["probability",0.2,0.32],"Bedingte Wahrscheinlichkeit":["conditional",0.4,0.25],"Lineare Funktion":["linear",3,5],"Quadratische Funktion":["quadratic",4,-4],"Kreis":["sector",1.5707963267948966,6.283185307179586],"Wurzel (Mathematik)":["sqrt",2,4]};
for(const [title,[key,before,after]] of Object.entries(newExpected)){assert.equal(demoKind(title),key);const e=experiments[key],d=demos[key];assert.ok(Math.abs(d.f(...e.from)-before)<1e-10);assert.ok(Math.abs(d.f(...e.to)-after)<1e-10);}
console.log('12 topic-specific Wiki experiments verified');
