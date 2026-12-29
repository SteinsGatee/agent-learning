"""Response-only LoRA SFT on full Chinese drafts using a frozen prefix cache."""
import math
import time
from random import Random

import runtime
from runtime import RUNS,load_policy
from writer_data import examples, tokens_for
from policy import create_attention_mask, batches
from corpus import save_json
import mlx.core as mx
import mlx.nn as nn
import mlx.optimizers as optim


def prepare(p,samples):
    rows=[]
    eos=p.tokenizer.encode('<|im_end|>',add_special_tokens=False)
    assert len(eos)==1
    for example in samples:
        prefix=tokens_for(p.tokenizer,example.text)
        answer=list(p.tokenizer.encode(example.answer,add_special_tokens=False))+eos
        p.ids[example.text]=prefix+answer[:-1]
        rows.append((example.text,len(prefix)-1,answer))
    p.prefill([r[0] for r in rows],progress=True)
    return rows


def batch_data(p,rows):
    h,_=p.features([r[0] for r in rows])
    # The last prompt token predicts the first word. No padding or
    # instruction tokens are included in the loss.
    indices,positions,targets=[],[],[]
    for i,(_,start,y) in enumerate(rows):
        indices.extend([i]*len(y))
        positions.extend(range(start,start+len(y)))
        targets.extend(y)
    return h,mx.array(indices),mx.array(positions),mx.array(targets)


def forward(net,hidden,indices,positions,target):
    mask=create_attention_mask(hidden)
    for layer in net.layers[-6:]:
        hidden=layer(hidden,mask)
    h=net.model.norm(hidden[indices,positions])
    logits=net.model.embed_tokens.as_linear(h)
    # Full vocabulary cross-entropy, not a menu of canned sentences.
    return nn.losses.cross_entropy(logits.astype(mx.float32),target,reduction='mean')


def evaluate(p,rows):
    p.model.eval()
    total=0.
    n=0
    for group in batches(rows,3):
        x=batch_data(p,group)
        total+=forward(p.model,*x).item()*len(x[-1])
        n+=len(x[-1])
    return round(total/n,6)


def train():
    started=time.monotonic()
    p=load_policy()
    out=RUNS/'writer'
    train_samples=examples('train')
    dev_samples=examples('dev')
    assert set(v.text for v in train_samples).isdisjoint(v.text for v in dev_samples)
    dev=prepare(p,dev_samples)
    base=evaluate(p,dev)
    print('初始开发集逐词交叉熵',base,flush=True)
    training=prepare(p,train_samples)
    target_tokens=sum(len(t[-1]) for t in training)
    print('正文示范',len(training),'个，目标 tokens',target_tokens,flush=True)
    rng=Random(328)
    bands=list(batches(sorted(training,key=lambda r:len(p.ids[r[0]])),32))
    epochs=4
    total=epochs*sum(math.ceil(len(b)/4) for b in bands)
    optimizer=optim.AdamW(learning_rate=0.00009,weight_decay=0.01)
    grad=nn.value_and_grad(p.model,forward)
    history=[]
    best=base
    chosen=0
    step=0
    for epoch in range(1,epochs+1):
        p.model.train()
        data=[]
        for band in bands:
            rng.shuffle(band)
            data+=list(batches(band,4))
        rng.shuffle(data)
        summed=0
        for group in data:
            step+=1
            optimizer.learning_rate=0.00009*min(1,step/12)*(.2+.8*math.cos(step/total*math.pi/2)**2)
            x=batch_data(p,group)
            value,g=grad(p.model,*x)
            g,_=optim.clip_grad_norm(g,1.0)
            optimizer.update(p.model,g)
            mx.eval(value,p.model.trainable_parameters(),optimizer.state)
            if not math.isfinite(value.item()):raise ArithmeticError('non-finite loss')
            summed+=len(x[-1])*value.item()
            if step==1 or step%20==0:
                print('更新',step,'/',total,round(value.item(),5),round(mx.get_peak_memory()/2**30,2),'GiB',flush=True)
        loss=evaluate(p,dev)
        epoch_row=dict(epoch=epoch,train=round(summed/target_tokens,6),dev=loss,steps=step)
        print(epoch_row,flush=True)
        history.append(epoch_row)
        if loss<best:
            chosen,best=epoch,loss
            p.save(out)
        save_json(out/'training.json',dict(method='response-only',base=base,selected=chosen,train=len(training),
                  dev=len(dev),tokens=target_tokens,epochs=history,peakGiB=round(mx.get_peak_memory()/2**30,3),
                  seconds=round(time.monotonic()-started,2)))
    assert chosen
    p.activate(out)
    assert abs(evaluate(p,dev)-best)<1e-4
    print('已复载',chosen,'验证损失',best,flush=True)

if __name__=='__main__':
    train()
