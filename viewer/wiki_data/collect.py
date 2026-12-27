"""Small German mathematics seed, resolved via MediaWiki article revision metadata."""
import concurrent.futures, json, re, sys, time, urllib.parse, urllib.request
from pathlib import Path
from lxml import html

def fetch(title):
    url='https://de.wikipedia.org/wiki/'+urllib.parse.quote(title,safe='()_-')
    try:
        req=urllib.request.Request(url,headers={'User-Agent':'CodeCompass-GraphRAG/1.0 (https://github.com/ananta888/codecompass)'})
        with urllib.request.urlopen(req,timeout=24) as r:
            raw=r.read().decode()
        def field(name):
            return json.loads(re.search('"wg'+name+'":("[^"]*"|[0-9]+)',raw)[1])
        title=field('PageName').replace('_',' ')
        revision=str(field('RevisionId'))
        root=html.fromstring(raw)
        body=max(root.xpath('//div[contains(@class,"mw-parser-output")]'),key=lambda x:len(x.xpath('.//p')))
        links=list(dict.fromkeys(a.get('title') for a in body.xpath('.//a[@title]') if ':' not in a.get('title')))
        cats=root.xpath('//*[@id="mw-normal-catlinks"]//li/a/text()')
        for node in body.xpath('.//sup[contains(@class,"reference")]|.//annotation|.//style|.//script|.//table|.//figure|.//span[contains(@class,"mw-editsection")]'):
            node.drop_tree()
        paragraphs=[]
        for p in body.xpath('.//p'):
            text=' '.join(p.text_content().split())
            if len(text)>55:paragraphs.append(text)
            if sum(map(len,paragraphs))>2100:break
        if not paragraphs or revision=='0':raise ValueError('no text')
        return dict(title=title,revision=revision,url='https://de.wikipedia.org/w/index.php?oldid='+revision,text='\n'.join(paragraphs),links=links,categories=cats)
    except Exception as e:
        print(title,str(e),file=sys.stderr,flush=True)
if __name__=='__main__':
    titles=Path(__file__).with_name('titles.txt').read_text().split()
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        for record in pool.map(fetch,titles):
            if record: print(json.dumps(record,ensure_ascii=False),flush=True)
