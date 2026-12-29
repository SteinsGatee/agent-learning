"""Learn precedence from annotated names, without using the names as labels."""
import re
from intent import Row, _TOPICS

NAME="排程依赖"
INSTRUCTION="只根据任务原话判断先后顺序。任务甲和任务乙可以出现在任何位置。并列、无关、未说顺序时保持独立。"
ACTIONS={"A":"没有先后依赖","C":"甲完成后才能做乙","D":"乙完成后才能做甲"}


def observation(text,left,right):
    positions=[text.find(title) for title in (left,right)]
    if min(positions)>=0 and left!=right and left not in right and right not in left:
        marked=text.replace(left,'【甲】').replace(right,'【乙】')
        return '任务关系：'+marked
    return '原话：'+text+'\n甲是'+left+'，乙是'+right


def rows(split):
    train=split=='train'
    phrases = {
        'A': ['X跟Y都要做，顺序不限','安排X半小时，Y一小时','X和Y并行处理','周五之前做完X、Y，谁先都行','X与Y没有依赖关系','X、Y分开安排','X 45分钟；Y 30分钟','时间够的话把X和Y都排进来','X和Y任选先后','X与Y相互独立','X和Y各做1小时','做X，也记一下Y','X和Y都不着急，先后随便','X和Y两个任务不用等对方','X、Y要在明天下午前完成','做完X就休息，Y不受影响'],
        'C':['先X再Y','先完成X，接着Y','X做完才能Y','只有X结束才可以Y','办妥X之后我再做Y','X好了再Y','弄完X才轮到Y','X是Y的前置任务','按顺序安排X和Y','今天先X，明天接着Y','X排到Y前面','X 30分钟，完成后再Y一小时','X结束接Y','先处理X，然后再处理Y','先把X做好，最后Y','X完成，接下来Y','X之后才能Y','X优先，然后Y','先做X，再做Y','X是Y的前提','依次安排X、Y','X好了才可以开始Y','需要X做完，我再Y','X结束后Y'],
        'D':['X要等Y','X等Y做好再开始','X的前提是Y','X不能早于Y','X之前先Y','先别X，Y得先完成','想X必须先Y','X放在Y之后','X排到Y后面','X要在Y完工后才能进行','要X就得先Y','X前得先做Y','X得等Y完成','X要到Y做完以后才行','X之前，先把Y做完','X依赖Y','X的前置任务是Y','X前先完成Y','X需要Y先做好','X要等到Y结束后'],
    } if train else {
        'A':['给X和Y各留一段时间，前后不重要','X与Y两件事没有顺序要求','X一小时和Y四十五分钟，互不影响','X和Y放在这周，安排时间随意'],
        'C':['X办完之后才轮到Y','先用半小时X，之后Y','等X这件事搞定才可以做Y','按这个顺序，X和Y'],
        'D':['X开始以前，必须先把Y处理好','计划X要等Y结束以后','X的前置是Y','想做X，Y得先搞定']
    }
    items=[]
    for goal,lines in phrases.items():
        for i,s in enumerate(lines):
            for extra in (['','周五，','这两件事请记一下，'] if train else ['', '帮我排一下，']):
                a,b,*_= _TOPICS[split][i%len(_TOPICS[split])]
                raw=extra+s.replace('X',a).replace('Y',b)
                items += [Row(observation(raw,a,b),goal,'pair'),
                          Row(observation(raw,b,a),{'A':'A','C':'D','D':'C'}[goal],'pair')]
    return list({x.text:x for x in items}.values())
