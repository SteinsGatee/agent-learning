"""Frozen synthetic evaluation. No calendar, workspace database or private notes."""
import json
import re
import unicodedata
from collections import Counter
import intent
import ordering
import draft_logic
from assistant_engine import Model,relation,resolve
from runtime import ROOT,RUNS
from corpus import save_json


def compact(s):
    return re.sub(r'\s+','',unicodedata.normalize('NFKC',s))


def evaluate():
    model=Model()
    scores={}
    commands=json.loads((ROOT/'unseen_commands.json').read_text())
    with open(ROOT/'unseen_writing.json') as src:
        drafts=json.load(src)
    assert len(drafts)==32 and len({x['id'] for x in drafts})==len(drafts)
    for group in ('command','pair','swap'):
        sample=[x for x in commands if x['group']==group]
        domain=intent if group=='command' else ordering
        inputs= [intent.command(x['text']) if group=='command' else
                  ordering.observation(x['text'],x['left'],x['right']) for x in sample]
        decisions=model.infer('intent' if group=='command' else 'ordering',inputs)
        selected=[code for code,_ in decisions]
        expected=[x['target'] for x in sample]
        correct=sum(a==b for a,b in zip(selected,expected))
        if group=='command':
            task=lambda k:'plan' if k in intent.PLAN else 'draft' if k in intent.FORMATS else 'search' if k=='J' else 'clarify'
            final=[resolve(code,c['text']) for c,code in zip(sample,selected)]
            hits=sum(f['action']==task(t) and (t not in intent.FORMATS or f['format']==intent.FORMATS[t]) for f,t in zip(final,expected))
        else:
            hits=sum(relation(x['text'],x['left'],x['right'],c)==x['target'] for x,c in zip(sample,selected))
        scores[group]={'total':len(sample),'raw':correct,'app':hits}
        print(group,scores[group],flush=True)
    profile=dict(name='Akuya',tone='direct',length='short',signature='',avoid=[],examples=[],greeting='',rules='先给结论，再给下一步，简短直接，不寒暄。')
    results=[]
    for x in drafts:
        req=x['request']
        prep=draft_logic.prepare(req,profile,[])
        raw=model.infer('writer',draft_logic.body_prompt(prep)) if prep['facts'] else ''
        result=draft_logic.finish(prep,raw)
        text=compact(result['text'])
        required=all(compact(f) in text for f in x['required'])
        prohibited=any(compact(f) in text for f in x['forbidden'])
        body=result['text']
        for header in (prep['brief']['subject'],prep['brief']['greeting'],prep['brief']['audience']):
            if header and body.startswith(header):body=body[len(header):].lstrip('，,、：: \n')
        body=re.sub('^(?:你好|您好|大家好|各位好)[，。！\n ]*','',body)
        first=re.split('[。！？\n]',body.strip(),1)[0]
        lead=compact(x['lead']) in compact(first)
        results.append(dict(id=x['id'],mode=result['mode'],channel=req['format'],required=required,forbidden=prohibited,
                    first=lead,passed=bool(required and not prohibited and lead),text=result['text'],raw=raw,warnings=result['warnings']))
        if len(results)%8==0:print('已核对',len(results),'份合成草稿',flush=True)
    for name,sample in [('writing',results),('chat',[x for x in results if x['channel']=='chat'])]:
        scores[name]={'total':len(sample),'facts':sum(x['required'] for x in sample),
            'forbidden':sum(x['forbidden'] for x in sample),'first':sum(x['first'] for x in sample),
            'passed':sum(x['passed'] for x in sample),'modes':dict(Counter(x['mode'] for x in sample))}
        print(name,scores[name],flush=True)
    save_json(RUNS/'evaluation.json',scores)
    save_json(RUNS/'writing-examples.json',results)


if __name__=='__main__':
    evaluate()
