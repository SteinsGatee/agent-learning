"""Local paragraph search. No network calls or access to a home directory."""
from collections import Counter, defaultdict
from copy import deepcopy
from dataclasses import dataclass
import json
import math
from pathlib import Path
import re
import unicodedata
from urllib.parse import unquote

SITE = "https://steinsgatee.github.io/akuya-knowledge/#"
VIDEO = "https://www.bilibili.com/video/"
PERSONAL = "我的笔记"
_HAN = re.compile(r"[\u3400-\u9fff]+")
_TOKENS = re.compile(r"[a-z0-9]+(?:[.-][a-z0-9]+)*|[\u3400-\u9fff]+")
_BV = re.compile(r"(?<![A-Za-z0-9])BV[A-Za-z0-9]{10}(?![A-Za-z0-9])", re.I)

# Search vocabulary, not an answer table. Aliases map to shared index tokens.
_TERMS = (
    ("agent", "agents", "智能体"),
    ("多智能体", "multi agent", "multi-agent", "agent teams", "agent swarm", "多代理", "多智能体协作"),
    ("mcp", "model context protocol", "模型上下文协议"),
    ("工具调用", "函数调用", "tool calling", "function calling", "调用工具"),
    ("agent loop", "智能体循环", "代理循环", "工具循环"),
    ("自我进化", "自进化", "递归自我改进", "rsi", "自我改进", "self improvement"),
    ("rag", "检索增强生成", "检索增强", "检索问答"),
    ("embedding", "embeddings", "嵌入向量", "文本向量", "向量化"),
    ("trace", "tracing", "运行轨迹", "链路追踪", "调用轨迹", "执行轨迹", "追踪"),
    ("知识库", "资料库", "文档库"),
    ("上下文", "context"),
    ("长期记忆", "长期信息", "长时记忆", "long term memory", "跨会话"),
    ("记忆", "memory", "memories"),
    ("评测", "评估", "eval", "evals", "evaluation"),
    ("大模型", "llm", "语言模型"),
    ("moe", "混合专家", "专家混合"),
    ("attention", "注意力机制", "注意力"),
    ("开源权重", "开放权重", "open weights"),
    ("qwen", "千问", "通义千问", "qwen3", "qwen3-coder"),
    ("skill", "skills", "技能", "技能包"),
    ("人工审批", "操作审批", "人工确认", "批准", "授权", "审批"),
    ("电商", "网店", "线上商店", "ecommerce", "电商平台"),
    ("售后", "退货", "退换货", "退钱", "退款", "refund"),
    ("客服", "客户服务", "customer service"),
    ("线索管理", "销售线索", "潜在客户", "销售跟进", "leads"),
    ("roi", "投资回报", "投入产出", "回报率", "投资收益率"),
    ("返工", "重做", "返工率", "改稿", "rework"),
    ("盈亏平衡", "盈亏线", "临界点", "打平", "不划算", "划不来", "回本"),
    ("订阅", "续费", "subscription"),
    ("登录", "登入", "身份认证", "登陆", "sign in", "login"),
    ("行级安全", "rls", "row level security", "行级权限"),
    ("实时", "realtime", "real time"),
    ("部署", "上线", "deploy", "deployment"),
    ("pull request", "pr", "合并请求"),
    ("三维", "3d", "three.js", "threejs"),
    ("deep research", "深度研究", "深度调研"),
    ("产品经理", "pm", "product manager"),
    ("合伙人", "联合创始人", "cofounder", "co-founder", "找队友"),
    ("融资", "募资", "筹资", "fundraising"),
    ("护城河", "竞争壁垒", "产品壁垒", "竞争优势"),
    ("用户访谈", "客户访谈", "用户调研", "访谈用户", "访谈客户"),
    ("优先级", "优先顺序", "排优先", "轻重缓急"),
)
_PATTERNS = tuple(
    re.compile("|".join(r"(?<![a-z0-9])" + re.escape(a) + r"(?![a-z0-9])"
                         if a[0].isascii() else re.escape(a) for a in sorted(group, key=len, reverse=True)))
    for group in _TERMS
)
_STOP = set("怎么 如何 为什么 哪个 哪些 我们 可以 自己 一个 还有 这个 一下 关于 什么 想要 需要 里面 相关 笔记 知识 这里 帮我 给我 找到 给出 介绍 一篇 一段 看到 对应 这样 是否 时候 如果 之后 进行 最后 以及 应该 提到 不同 使用 读懂 根据 一份 能否".split())
_FILLER = re.compile(
    r"帮我|给我|麻烦|请问|查一下|找一下|找几篇|告诉我|知识库里|参考资料|知识库中|相关笔记|"
    r"写一封|写一条|帮忙|发给|整理成|提到的|请查|搜一下|我想知道|说明一下|解释一下|"
    r"请用我的语气|给(?:领导|同事|大家|团队|同学)|写一段|发个邮件|说一下|讲一下|解释|复述"
)
_LIVE = re.compile(r"(?:今天|昨日|昨天|这周|本周|上周|本月|上个月|今年|目前|本季度|当前).{0,12}"
                   r"(?:进展|进度|回款|库存|销售额|订单量|客户名单|汇率|成交额|发货|出勤|退款额)")
_LATIN_STOP = {"a", "an", "the", "how", "to", "of", "in", "and", "what", "is", "with", "for", "on"}


def _norm(text):
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def _tokens(text, *, expand=True):
    """Chinese unigrams/bigrams with lower unigram weight and intact technical terms."""
    result = Counter()
    for term in _TOKENS.findall(text):
        if _HAN.fullmatch(term):
            for i, char in enumerate(term):
                if char not in "的了我你他她们这那在把和也有是请吗呢从给与为要用":
                    result[char] += 1
                if i and term[i-1:i+1] not in _STOP:
                    result[term[i-1:i+1]] += 1
        elif term not in _LATIN_STOP:
            result[term] += 1
            if "-" in term or "." in term:
                result.update(t for t in re.split(r"[.-]", term) if t not in _LATIN_STOP)
    if expand:
        for i, pattern in enumerate(_PATTERNS):
            if pattern.search(text):
                result["@" + str(i)] += 1
    return result


def _local_points(body):
    """Each paragraph stays a verbatim substring of the submitted short note."""
    heading, paragraphs = "正文", []
    for raw in body.splitlines():
        line = raw.strip()
        if not line:
            continue
        if section := re.match(r"^#{1,6}\s+(.+)$", line):
            heading = section[1]
            continue
        paragraphs.append([heading, line])
    if not paragraphs:
        paragraphs.append(["正文", body.strip()])
    return paragraphs


@dataclass(frozen=True)
class _Passage:
    ident: str
    position: int
    heading: str
    normalized: str
    length: int


class Library:
    """A snapshot of explicit sources. Search returns one best passage per article."""
    def __init__(self, root: Path, personal=None):
        root = Path(root)
        notes, paths, projects = (json.loads((root / f"{stem}.json").read_text(encoding="utf-8"))
                                  for stem in ("notes", "paths", "projects"))
        routes, tools = defaultdict(list), defaultdict(list)
        for path in paths:
            for index in path["ids"]:
                routes[index].append(path["name"])
        for link in projects["questions"]:
            tool = projects["tools"][link["tool"]]
            tools[link["bv"]].append(tool["name"])
        self._articles = {}
        self._passages = []
        self._ids = {}
        self._by_article = defaultdict(list)
        self._postings = defaultdict(list)
        self._meta = {}
        self._topics = {}
        self._public_count = len(notes)
        self._public_points = sum(len(note["points"]) for note in notes)
        for note in notes:
            ident = note["bv"]
            article = dict(id=ident, title=note["title"], group=note["group"], lead=note["lead"],
                           points=note["points"], tags=list(note["tags"]), url=SITE + ident,
                           source=VIDEO + ident + "/", practice=note["practice"])
            # Route, project and video titles are retrieval hints only.
            self._add(article, routes[note["index"]], tools[ident], note["source"])
        for note in personal or []:
            ident, title, body = note["id"], note["title"], note["text"]
            if not re.fullmatch(r"local-[\w.-]+", ident) or not title.strip() or not body.strip():
                raise ValueError("本机笔记需要唯一的 local- 编号、标题和正文。")
            points = _local_points(body)
            article = dict(id=ident, title=title.strip(), group=PERSONAL, lead=points[0][1],
                           points=points, tags=list(note.get("tags", [])), url="", source="", practice="")
            self._add(article, [], [], "")

        self._avg = sum(p.length for p in self._passages) / max(1, len(self._passages))
        self._idf = {term: math.log(1 + (len(self._passages) - len(postings) + .5) /
                                     (len(postings) + .5)) for term, postings in self._postings.items()}

    def _add(self, article, routes, tools, source):
        ident = article["id"]
        if _norm(ident) in self._ids or not article["points"]:
            raise ValueError("笔记编号重复或缺少正文要点。")
        self._ids[_norm(ident)] = ident
        self._articles[ident] = article
        self._meta[ident] = [_norm(s) for s in [article["title"], *article["tags"], *tools, *routes]]
        self._topics[ident] = {t for t in _tokens(_norm(article["title"])) if t.startswith("@")}
        metadata = Counter()
        for value, weight in [(article["title"], 2.3), (" ".join(article["tags"]), 1.7),
                              (" ".join(tools), 1.6), (article["group"], .35),
                              (" ".join(routes), .22), (source, .38),
                              (article["lead"][:360] if article["url"] else "", .48)]:
            for k, n in _tokens(_norm(value)).items():
                metadata[k] += min(2, n) * weight
        for number, (heading, text) in enumerate(article["points"]):
            norm = _norm(text)
            body, head = _tokens(norm), _tokens(_norm(heading))
            p = len(self._passages)
            self._by_article[ident].append(p)
            self._passages.append(_Passage(ident, number, _norm(heading), norm, sum(body.values())))
            for term in body.keys() | head.keys() | metadata.keys():
                # Keep field evidence separate for length normalization and auditing.
                self._postings[term].append((p, body[term], head[term], metadata[term]))

    def stats(self):
        return {
            "count": len(self._articles), "public": self._public_count,
            "personal": len(self._articles) - self._public_count, "points": self._public_points,
            "groups": list(dict.fromkeys(a["group"] for a in self._articles.values())),
        }

    def _identify(self, ident):
        key = _norm(unquote(str(ident))).rstrip("/")
        if key in self._ids:
            return self._ids[key]
        if match := _BV.search(key):
            if match[0] in self._ids:
                return self._ids[match[0]]
        raise KeyError("未找到这篇笔记。")

    def detail(self, id):
        return deepcopy(self._articles[self._identify(id)])

    def _hit(self, index, score):
        passage = self._passages[index]
        a = self._articles[passage.ident]
        section, text = a["points"][passage.position]
        return dict(id=a["id"], title=a["title"], group=a["group"], tags=a["tags"][:],
                    url=a["url"], source=a["source"], section=section, text=text,
                    score=round(float(score), 5))

    def verify(self, hit):
        """Validate the exact passage and its provenance, not the relevance score."""
        if not isinstance(hit, dict) or (ident := hit.get("id")) not in self._articles:
            return False
        a = self._articles[ident]
        return all(hit.get(k) == a[k] for k in ("title", "group", "tags", "url", "source")) and [
            hit.get("section"), hit.get("text")
        ] in a["points"]

    def _rank(self, text, only=None):
        q = _norm(_FILLER.sub(" ", text)).strip(" ?？。！!：:《》「」“”")
        if not q:
            return []
        terms = _tokens(q)
        scores, strong = defaultdict(float), Counter()
        phrases = {chunk[i:i+3] for chunk in _HAN.findall(q) for i in range(len(chunk)-2)
                   if "的" not in chunk[i:i+3]}
        key_terms = [t for t in terms if len(t) > 1 and not t.startswith("@")]
        # A product number absent from the index must not silently resolve to
        # a nearby article about a different product.
        if not only:
            labels = [t for t in key_terms if re.search("[a-z]", t)]
            if any(re.fullmatch(r"[a-z]+\d[\w.-]*", t) and t not in self._idf for t in labels):
                return []
            if labels and not any(t in self._idf and (t in labels or t.startswith("@")) for t in terms):
                return []
        single = len(q) == 1
        for term in sorted(terms):
            if term not in self._postings:
                continue
            unigram = len(term) == 1 and _HAN.fullmatch(term)
            weight = .12 if unigram and not single else .66 if term.startswith("@") else 1
            for index, frequent, heading, meta in self._postings[term]:
                passage = self._passages[index]
                if only and passage.ident != only:
                    continue
                # BM25 with b=.75 for body text. Headings and article metadata
                # have their own weights and do not depend on paragraph length.
                norm = .25 + .75 * passage.length / max(self._avg, 1)
                tf = frequent / norm + 2 * min(heading, 2) + meta
                score = 2.2 * tf / (1.2 + tf)
                if frequent or heading:
                    score += .6
                scores[index] += weight * self._idf[term] * score
                if not unigram or single:
                    strong[index] += 1
        ranked = []
        concepts = {t for t in terms if t.startswith("@")}
        personal_only = not only and _LIVE.search(q) and not re.search("如何|怎么|方法|技巧|规则|笔记", q)
        for index in strong:
            p = self._passages[index]
            if personal_only and not p.ident.startswith("local-"):
                continue
            score = scores[index]
            meta = self._meta[p.ident]
            matches = sum(t in p.heading or t in p.normalized for t in phrases)
            if not only and not matches and not any(m and m in q for m in meta):
                if strong[index] < max(1, math.ceil(len(key_terms) / 4)):
                    continue
            score += 2.4 * min(6, matches)
            score += 2.5 * len(concepts & self._topics[p.ident])
            if q in p.normalized or q in p.heading:
                score += 5
            if p.heading == q:
                score += 9
            if q == meta[0] or (len(meta[0]) >= 3 and meta[0] in q):
                score += 40
            elif q in meta:
                score += 8
            if p.ident.startswith("local-"):
                score *= 1.10
            ranked.append((index, score))
        return sorted(ranked, key=lambda pair: (-pair[1], pair[0]))

    def get(self, id, query=""):
        ident = self._identify(id)
        ranked = self._rank(query, only=ident) if query.strip() else []
        return self._hit(*ranked[0]) if ranked else self._hit(self._by_article[ident][0], 1.0)

    def search(self, query, limit=5):
        if limit < 1 or not query.strip():
            return []
        text = unquote(query)
        direct = _BV.findall(text) + re.findall(r"local-[a-z0-9_.-]+", text, re.I)
        if direct:
            ids = list(dict.fromkeys(self._ids.get(_norm(code)) for code in direct))
            clean = _BV.sub(" ", text)
            return [self.get(code, clean) for code in ids if code][:limit]
        for ident, meta in self._meta.items():
            if _norm(text) == meta[0]:
                return [self.get(ident, text)]
        hits, seen, excerpts = [], set(), set()
        for index, score in self._rank(text):
            p = self._passages[index]
            if p.ident in seen or p.normalized in excerpts:
                continue
            hits.append(self._hit(index, score))
            seen.add(p.ident)
            excerpts.add(p.normalized)
            if len(hits) >= limit:
                break
        return hits
