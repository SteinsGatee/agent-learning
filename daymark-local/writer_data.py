"""Synthetic, fact-bound Chinese editing examples. No user content in training."""
from dataclasses import dataclass
from random import Random
import re

SYSTEM=('用中文把给出的材料写成一段可以直接使用的工作正文。先说结论，保留数字、日期、限制和否定。'
        '只用现有事实，不代替用户承诺。不要引言、称呼、邮件标题或署名，这些由应用添加。')
CHANNEL={'chat':'工作消息','email':'工作邮件','summary':'项目小结','followup':'跟进提醒'}
TONE={'direct':'直接，省略客套','warm':'自然友好','formal':'正式，措辞克制'}

def prompt(channel,tone,length,ask,facts):
    return ('渠道 '+CHANNEL[channel]+'，'+TONE[tone]+'，'+('简短，直接说重点' if length=='short' else '分段说明')+
            '\n需要 '+ask.strip()+'\n已知内容\n'+facts.strip())

def tokens_for(tokenizer,text):
    chat=tokenizer.apply_chat_template([{'role':'system','content':SYSTEM},{'role':'user','content':text}],
            add_generation_prompt=True,tokenize=False,enable_thinking=False)
    return list(tokenizer.encode(chat,add_special_tokens=False))

@dataclass(frozen=True)
class Draft:
    channel:str
    text:str
    answer:str
    key:str

# Each row includes the decision, factual basis, and requested next step.
SCENES=[
 ('试卖先不上链接','库存表还有{n}处差异','请{when}前核对实物数量'),
 ('本周按原价卖','折扣申请还没通过','请先撤掉降价海报'),
 ('今天不放量','新版本还有{n}个阻塞问题','请{when}前更新修复进度'),
 ('首轮只开{n}个名额','客服值班表还缺人','请先确认晚班人选'),
 ('对账结果先别发','退款表漏了{n}笔','请{when}前补齐冲销记录'),
 ('先按现有预算跑','这轮获客成本上升了{n}%','请补一份渠道明细'),
 ('首批备货改为{n}件','到货时间延后了','请同步仓库和客服'),
 ('联机测试推迟到{when}','匹配服务还不稳定','请把日志发到项目群'),
 ('短片今天可以送审','字幕的{n}处错字已修正','请把最终文件放进共享目录'),
 ('上线窗口改到{when}','还有{n}组回归没跑完','请同步新的测试安排'),
 ('周会取消','本周没有新增决策项','请{when}前在群里更新进展'),
 ('给供应商的报价先不确认','运费还差{n}元没对上','请补充计费依据'),
 ('退款暂时不能判定到账','只有{n}条冲销记录','请再查一下原单'),
 ('订单导出恢复了','抽查的{n}笔都与后台一致','请继续观察下一批数据'),
 ('这次先用旧方案','新方案还有{n}项验收没过','请整理没通过的样例'),
 ('本轮先保留原模型','新模型的返工率高了{n}个百分点','请核实总成本'),
 ('本周只做性能优化','启动时间超出目标{n}毫秒','请{when}前补一份设备对照'),
 ('版本说明还不能公开','有{n}处文案待法务确认','请把外发状态改成待审核'),
 ('先核实这批货的条码','发现{n}个商品编码重复','请{when}前整理货号清单'),
 ('首屏改版先暂停','还差{n}份访谈反馈','请先整理已收到的意见'),
 ('演示改成线上','原定会议室临时停用','请{when}前发新的会议链接'),
 ('文档只开放给项目组','还没拿到外发许可','请先检查共享范围'),
 ('换货入口已恢复','积压的{n}单还在处理','请{when}前更新剩余单量'),
 ('今天按原排期发货','漏打的{n}张面单已补齐','请在交接前核对箱数'),
 ('渠道报表明天再发','海外数据只到{when}','请先标明实际覆盖时段'),
 ('这个改动需要回退','有{n}个原本通过的样例失败','请保留两轮对比结果'),
 ('新的关卡先放进内测','有{n}处路径还没验证','请{when}前完成可解性检查'),
 ('交付文件以第{n}版为准','旧版有遗漏','请把旧链接换掉'),
 ('先别开第二场直播','首场还有{n}个问题待处理','请把售后问题按优先级整理'),
 ('选品会改到{when}','样品还有{n}件没到','请同步最新签收状态'),
 ('这笔费用暂不确认','合同金额与清单相差{n}元','请发一下原始报价'),
 ('测试账号只给内部用','外部权限还没审批','请先收集使用需求'),
]
DEVELOP=[
 ('展位位置先保留','样板还有{n}块没到','请{when}前确认展板尺寸'),
 ('手册暂不付印','有{n}页需要替换','请重新导出校样'),
 ('明天的研讨会改到{when}','讲师行程有变','请更新邀请信息'),
 ('课程报名先暂停','还差{n}个座位','请核实场地容量'),
 ('排练按原计划进行','设备已经调试完毕','请{when}前确认到场名单'),
 ('新包装等抽检后再使用','样本中有{n}个封口不牢','请补一份质检表'),
 ('先不签收这批展具','实物少了{n}套','请重新对照装箱单'),
 ('访谈安排推迟到{when}','还有{n}位嘉宾没回复','请确认新的时间是否合适'),
]


def examples(split):
    train=split=='train'
    rng=Random(29122 if train else 29127)
    out=[]
    seen=set()
    modes=[('chat','direct','short')]*4+[('chat','warm','short'),('chat','formal','short'),
            ('email','formal','normal'),('summary','direct','normal'),('followup','warm','short'),('followup','direct','short')]
    for i,template in enumerate(SCENES if train else DEVELOP):
        for j,(fmt,tone,length) in enumerate(modes if train else [modes[k] for k in (0,2,4,6,7,8)]):
            n=rng.choice([2,3,4,5,6,7,8,11,12,20,28,36,48,52,70,100] if train else [9,13,21,37,55])
            when=rng.choice(['明天下午','周四17点','下周一','周五16:00','今天18点','明早10:30'] if train else ['下周三14:00','明天11点','周二傍晚'])
            outcome,reason,action=[p.format(n=n,when=when) for p in template]
            ask=rng.choice(['说清结果和要做的事','告诉团队最新决定','把这些材料整理好','工作群用，先说重点','保留所有关键事实'])
            if not train:ask='简明同步结果和后续动作'
            pieces=[('决定',outcome),('原因',reason),('行动',action)]
            if j==3:
                pieces.pop(rng.choice((1,2)))
            if (i+j)%4==0:
                pieces.sort(key=lambda t:t[0]=='决定',reverse=True)
            else:rng.shuffle(pieces)
            if (i+j)%5==1:
                facts='。'.join(s for _,s in pieces)+'。'
            elif (i+j)%3==0:
                facts='\n'.join(s for _,s in pieces)
            else:
                facts='\n'.join(k+'：'+s for k,s in pieces)
            if tone=='warm':
                action=action.replace('请','麻烦',1)
            if fmt=='followup':ask='请对方跟进这件事'
            if fmt=='summary':ask='提炼工作小结，按决定、依据、下一步分条'
            if fmt=='email':ask='写给合作伙伴，礼貌但简练'
            result=[outcome+'。']
            if any(k=='原因' for k,s in pieces):result.append(reason+'。')
            if any(k=='行动' for k,s in pieces):result.append(action+'。')
            if fmt=='summary':answer='\n'.join('• '+p for p in result)
            elif fmt=='email':answer=''.join(result[:-1])+'\n\n'+result[-1]+'谢谢。'
            else:answer=''.join(result)+('谢谢。' if tone=='warm' else '')
            text=prompt(fmt,tone,length,ask,facts)
            if text not in seen:
                out.append(Draft(fmt,text,answer,outcome))
                seen.add(text)
    return out
