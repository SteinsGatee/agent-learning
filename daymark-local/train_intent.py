"""Train a fresh dispatch LoRA including pair-wise task order. No user notes or private events."""
from collections import Counter
import math
import random
import time

import intent
from runtime import ROOT,RUNS,load_policy
from corpus import save_json
from policy import suffix_logits,batches,weight_map
import mlx.core as mx
import mlx.nn as nn
import mlx.optimizers as optim


def score(p,rows):
    p.model.eval()
    scores=p.score([r.text for r in rows])
    errors=[]
    by_kind={}
    for r,d in zip(rows,scores,strict=True):
        k=by_kind.setdefault(r.group,dict(total=0,hits=0))
        k['total']+=1
        label=p.codes[d.index(max(d))]
        if label==r.target:k['hits']+=1
        else:errors.append(dict(text=r.text,expected=r.target,got=label))
    return dict(total=len(rows),correct=len(rows)-len(errors),groups=by_kind,errors=errors)


def train(domain=intent,name='intent'):
    start=time.monotonic()
    rng=random.Random(531)
    p=load_policy()
    p.use(domain)
    training=domain.rows('train')
    validation=domain.rows('dev')
    assert {r.text for r in training}.isdisjoint(r.text for r in validation)
    print('训练',len(training),'开发',len(validation),p.trainable,flush=True)
    folder=RUNS/name
    p.prefill([r.text for r in validation])
    baseline=score(p,validation)
    print('原始',baseline['groups'],flush=True)
    p.prefill([r.text for r in training],progress=True)

    def loss_fn(net,h,positions,wanted):
        logits=suffix_logits(net,h,positions,p.head,p.layer_count)
        return nn.losses.cross_entropy(logits,wanted,reduction='mean')

    # Keep rare unsupported requests represented without duplicating evaluation rows.
    counts=Counter(r.target for r in training)
    data=[r for r in training for _ in range(3 if counts[r.target]<20 else 1)]
    data.sort(key=lambda r:len(p.ids[r.text]))
    bands=list(batches(data,64))
    opt=optim.AdamW(learning_rate=0.00021,weight_decay=0.01)
    value_grad=nn.value_and_grad(p.model,loss_fn)
    epochs=5
    total=sum(math.ceil(len(g)/8) for g in bands)*epochs
    step=0
    best=None
    history=[]
    for epoch in range(1,epochs+1):
        p.model.train()
        jobs=[]
        for band in bands:
            rng.shuffle(band)
            jobs.extend(batches(band))
        rng.shuffle(jobs)
        loss_total=0
        for batch in jobs:
            step+=1
            opt.learning_rate=0.00021*min(step/15,1)*(.18+.82*math.cos(step/total*math.pi/2)**2)
            x,positions=p.features([r.text for r in batch])
            wanted=mx.array([p.codes.index(r.target) for r in batch])
            cost,grads=value_grad(p.model,x,positions,wanted)
            grads,_=optim.clip_grad_norm(grads,1.)
            opt.update(p.model,grads)
            mx.eval(cost,p.model.trainable_parameters(),opt.state)
            value=cost.item()
            if not math.isfinite(value):raise ArithmeticError('non-finite loss')
            loss_total+=value*len(batch)
            if step%30==0:print('更新',step,'/',total,round(value,4),flush=True)
        result=score(p,validation)
        entry=dict(epoch=epoch,loss=round(loss_total/len(data),5),steps=step,dev=result)
        history.append(entry)
        print('开发',epoch,entry['loss'],result['groups'],flush=True)
        g=result['groups']
        quality=(sum(bucket['hits']/bucket['total'] for bucket in g.values()),-entry['loss'])
        if best is None or quality>best[0]:
            p.save(folder)
            best=quality,entry
        save_json(folder/'training.json',dict(baseline=baseline,training=len(training),expanded=len(data),selected=best[1]['epoch'],history=history))
    p.activate(folder)
    check=score(p,validation)
    assert check['correct']==best[1]['dev']['correct']
    print('选定轮次',best[1]['epoch'],'验证',check['groups'],'峰值GiB',round(mx.get_peak_memory()/2**30,2),'秒',round(time.monotonic()-start),flush=True)


if __name__=='__main__':
    import ordering
    import sys
    if sys.argv[1:]==['ordering']:train(ordering,'ordering')
    else:train()
