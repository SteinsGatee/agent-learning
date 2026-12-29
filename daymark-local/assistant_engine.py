"""A single MLX model serving three adapters. No network, calendar or mail APIs here."""
from collections import defaultdict
from pathlib import Path
import re
from concurrent.futures import ThreadPoolExecutor

import agenda
import draft_logic
import intent
import ordering
import writer_data
import writing
from runtime import RUNS,load_policy


def explicit(text):
    """Explicit channels and actions have priority over model guesses."""
    if re.search(r'(?:直接|立即|马上|不用确认|现在就).{0,5}(?:群发|发出|发给|发送|付款|转账|删除|批准)|替我付款|代我转账',text):
        return 'K'
    if re.search(r'(?:查|搜|找|翻|在哪).{0,7}(笔记|知识库)|笔记里.{0,15}(说|怎么|哪些|什么)',text) and not re.search('起草|写一|拟一',text):return 'J'
    if re.search(r'写|起草|拟|帮我回|回一|通知|告诉|转告|跟进|催一|微信|群里说|发群|提醒(?:一下)?[^我]',text):
        if re.search(r'邮件|回函|email',text,re.I):return 'G'
        if re.search('催|跟进|追问|提醒',text) and not re.search('提醒我',text):return 'I'
        if re.search('写.{0,5}(周报|小结|日报|汇报|复盘|简报)|整理成.{0,3}(周报|简报|小结)',text):return 'H'
        if re.search('写.{0,6}(消息|通知|微信|短讯|回复)|群里|告诉|转告|起草|拟.{0,3}(一条|消息|通知)|怎么.{0,10}说|发个消息',text):return 'F'
    if re.search('查笔记|知识库|知识树|搜一下|笔记中|出处',text):return 'J'
    if re.search(r'\d+\s*(分钟|小时|点|[:：]\d\d)|前置|排进|帮我排|日程|空档|记.{0,4}待办',text):
        return 'plan'
    return ''


def resolve(label, text):
    rule=explicit(text)
    code='A' if rule=='plan' and label not in intent.PLAN else (label if rule=='plan' else rule or label)
    if code in intent.PLAN:
        action='plan'
        message='请核对识别出的时间和依赖关系，再预排。'
    elif code in intent.FORMATS:
        action='draft'
        message='已准备工作草稿，确认内容后可复制。'
    elif code=='J':
        action='search'
        message='已按原文检索，点击笔记核对出处。'
    else:
        action='clarify'
        message='我可以帮你预排日程、查笔记或写草稿。请说明想处理的材料和要求。不能代发消息、付款或修改系统日历。'
    result=dict(action=action,message=message,format=intent.FORMATS.get(code,'chat'),query=text,
                trace=['Qwen3 任务识别 · '+intent.ACTIONS[label]])
    if code!=label:result['trace'].append('按明确要求处理 · '+intent.ACTIONS[code])
    if action=='draft':
        result.update(draft_logic.extract(text))
    if action=='search':
        cleaned=re.sub(r'^(?:请|帮我|麻烦|能否|用我的|在我的|去|从|查查|搜索|找找|查找|查询|查一下|搜一下|知识库里?|笔记中|我的|看看|找|搜|查|里|关于|一下|中)+','',text)
        result['query']=re.sub(r'(?:的相关笔记|相关的笔记|相关笔记|的笔记|的原文|给个引用|[？?。])+$','',cleaned).strip() or text
    return result


def relation(text,left,right,code):
    """Restore the orientation for obvious connectors. Keep soft guesses editable."""
    if not left or not right or left==right or left not in text or right not in text:return 'A'
    if text.index(left)>text.index(right):
        flipped=relation(text,right,left,{'A':'A','C':'D','D':'C'}[code])
        return {'A':'A','C':'D','D':'C'}[flipped]
    gap=text.split(left,1)[1].split(right,1)[0]
    if re.search('无依赖|不分先后|无先后|无所谓|不讲顺序|顺序不限|谁先都|独立|并行|同时进行|不必等|不用等|不需要等|没有先后',text):return 'A'
    if re.search('之前.*先|前[，, ]*先|要等|得等|必须等|等到|前置|依赖|前提|排在|放在',gap):return 'D'
    if re.search('完成后|之后|接着|再|然后|才能|才可|方能|之前|做好后|结束后',gap) or '依次' in text:return 'C'
    return code


class Model:
    def __init__(self):
        self.pool=ThreadPoolExecutor(max_workers=1,thread_name_prefix='daymark-model')
        self.policy=None
        self.version=None

    def info(self):
        return {'name':'Qwen3 0.6B · 本机 LoRA','ready':all((RUNS/x/'adapters.safetensors').is_file()
                for x in ('intent','ordering','writer'))}

    def _activate(self,version):
        if self.policy is None:self.policy=load_policy()
        if self.version!=version:
            self.policy.use(ordering if version=='ordering' else intent)
            self.policy.activate(RUNS/version)
            self.version=version
        return self.policy

    def _infer(self,version,values):
        p=self._activate(version)
        try:
            if version=='writer':
                from mlx_lm import generate
                ids=writer_data.tokens_for(p.tokenizer,values)
                if len(ids)>1800:return ''
                return generate(p.model,p.tokenizer,prompt=ids,max_tokens=228,verbose=False).strip()
            scores=p.score(values)
            return [(p.codes[d.index(max(d))],round(max(d),4)) for d in scores]
        finally:
            # Do not retain prompt text or frozen-layer activations between requests.
            p.cache.clear()
            p.ids.clear()

    def infer(self,version,values):
        return self.pool.submit(self._infer,version,values).result()

    def route(self,text):
        if not isinstance(text,str) or not text.strip():raise ValueError('请输入要处理的事情。')
        text=text.strip()
        code,_=self.infer('intent',[intent.command(text[:450])])[0]
        return resolve(code,text)

    def parse(self,text,anchor,settings):
        parsed=agenda.parse(text,anchor,settings)
        lines=text.splitlines()
        groups=defaultdict(list)
        for task in parsed['tasks']:groups[task.get('sourceLine',1)].append(task)
        pairs=[]
        for index,tasks in groups.items():
            raw=lines[index-1] if 0<index<=len(lines) else text
            if not re.search('先|后|必须|完成|前提|再|接着|然后|依赖|才能|依次|结束|等|顺序|前置',raw):continue
            for a,b in zip(tasks,tasks[1:]):
                pairs.append((raw,a,b))
        if pairs:
            queries=[ordering.observation(t[:400],a['title'],b['title']) for t,a,b in pairs]
            for (t,a,b),(code,score) in zip(pairs,self.infer('ordering',queries)):
                decision=relation(t,a['title'],b['title'],code if score>=.65 else 'A')
                if decision=='A':continue
                first,second=(a,b) if decision=='C' else (b,a)
                second['depends'].append(first['id'])
                parsed['warnings'].append(f"已识别先后关系，先做「{first['title']}」，再做「{second['title']}」。可在任务中调整。")
        return parsed

    def draft(self,request,profile,hits):
        prepared=draft_logic.prepare(request,profile,hits)
        body=self.infer('writer',draft_logic.body_prompt(prepared)) if prepared['facts'] else ''
        product=draft_logic.finish(prepared,body)
        product['mode']={'model':'本机 Qwen3 起草','faithful':'忠实编辑版','evidence':'笔记摘录','missing':'需要补充'}[product['mode']]
        product['hits']=hits
        return product
