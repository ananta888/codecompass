import {build} from 'esbuild';
import {readFileSync} from 'node:fs';
import {fileURLToPath} from 'node:url';
const file=p=>fileURLToPath(new URL(p,import.meta.url));
const read=p=>JSON.parse(readFileSync(file(p),'utf8'));
const result=await build({entryPoints:[file('../app/math-wiki.ts')],format:'esm',bundle:true,write:false});
const {WikiIndex}=await import('data:text/javascript;base64,'+Buffer.from(result.outputFiles[0].contents).toString('base64'));
const index=new WikiIndex([read('../wiki_data/seed/part-00000.json')]);
const report={};
for(const c of read('./cases.json')){
 const hits=index.search(c.q,c.context,3);
 report[c.i]={text:index.prompt(hits.slice(0,1),1,248),sources:hits.map(h=>({title:h.article.title,url:h.article.url,via:h.via}))};
}
console.log(JSON.stringify(report,null,2))
