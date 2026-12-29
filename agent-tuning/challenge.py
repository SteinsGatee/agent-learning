"""Independent, hand-authored transfer tasks. Synthetic data only.

No training generator, teacher policy, model output or test score is imported.
Only public environment input schemas are reused. All objects are freshly
constructed on each call; the order is stable.
"""


def _settlement(serial, request, target, items, discount, refund, postings, voucher=None):
    """Two independently specified records, in cents, with an optional voucher."""
    log = [[f"收{serial}-{i}", amount] for i, amount in enumerate(postings, 1)]
    receipt = None
    if voucher is not None:
        number, recorded, corrected = voucher
        receipt = {"row": log[number - 1][0], "recorded": recorded, "value": corrected}
    return dict(
        id=f"challenge-crew-{serial:02d}",
        group="cash",
        request=request,
        target=target,
        source={"items": [list(line) for line in items], "discount": discount, "refund": refund},
        log=log,
        receipt=receipt,
    )


def _timing(serial, request, target, percentile, device, telemetry, voucher=None):
    """Build timestamp pairs from a second source, separately authored in capture order."""
    log = []
    start = 37000 + serial * 1889
    for i, duration in enumerate(telemetry, 1):
        log.append([f"测{serial}-{i}", start, start + duration])
        start += duration + 123 + (i * 29) % 113
    receipt = None
    if voucher is not None:
        number, recorded, corrected = voucher
        row, begin, _ = log[number - 1]
        receipt = {"row": row, "recorded": begin + recorded, "value": begin + corrected}
    return dict(
        id=f"challenge-crew-{serial:02d}",
        group="speed",
        request=request,
        target=target,
        source={"durations": list(device), "percentile": percentile},
        log=log,
        receipt=receipt,
    )


def _multi():
    return [
        _settlement(
            1,
            "若汀那批纸模配件的保底回款是248.40元。把折扣和退货款扣掉，看看能不能保住这条线。",
            24840,
            [(7, 1890), (4, 2850), (5, 720)],
            1500,
            1890,
            [7800, -1890, 9200, 9730],
        ),
        _timing(
            2,
            "青洄在挑电子墨水屏。说好翻页的 P90 至多300毫秒，这台合不合适？",
            300,
            90,
            [164, 187, 150, 281, 205, 229, 180, 334, 197, 243, 172, 212, 181],
            [181, 229, 180, 334, 172, 212, 187, 150, 205, 281, 197, 164, 243],
        ),
        _settlement(
            3,
            "剧团给弥川定了650元的节目册净收目标，团购让价和撤单退款都不算收入。帮他查一下。",
            65000,
            [(12, 2390), (3, 9850), (4, 2499), (2, 3490)],
            7706,
            2640,
            [22002, 11800, -2640, 18800, 14898],
        ),
        _timing(
            4,
            "按 P80 看望月的奖品机扫码回显，138毫秒也算在允许范围内。能过这项检查吗？",
            138,
            80,
            [138, 125, 77, 235, 120, 110, 65, 177, 95, 83],
            [120, 235, 65, 77, 148, 95, 110, 125, 83, 177],
            (5, 148, 138),
        ),
        _settlement(
            5,
            "桥西木偶铺把账交给了允秋。扣完促销优惠和退款后能否收齐701.50元？把核对结果留给她。",
            70150,
            [(8, 6600), (11, 1599), (4, 3100)],
            4789,
            7800,
            [26700, 29050, 21950, -7800],
            (2, 29050, 29350),
        ),
        _timing(
            6,
            "舞台的手势灯控交给迟墨了。他只关心响应时间的第75百分位，要求 P75 在60毫秒以内。",
            60,
            75,
            [62, 72, 35, 43, 51, 77, 41, 58, 69, 32, 52, 46],
            [77, 46, 43, 69, 52, 51, 32, 72, 62, 41, 35, 58],
        ),
        _settlement(
            7,
            "遥控船社的防水贴纸义卖结束了。挽夏要确认实收能否达到317元，优惠和退款都得从卖价里去掉。",
            31700,
            [(15, 499), (6, 2999), (9, 1095)],
            1434,
            2599,
            [12400, 10900, 10600, -2099],
            (4, -2099, -2599),
        ),
        _timing(
            8,
            "给白澈看看这轮节拍游戏的触控数据。赛前定的标准是 P95 不超过160毫秒。",
            160,
            95,
            [132, 75, 167, 78, 80, 85, 88, 94, 72, 98, 102, 110, 113, 117, 121, 118, 71, 120, 77, 211],
            [80, 85, 88, 139, 98, 102, 71, 94, 117, 77, 113, 110, 132, 211, 118, 121, 75, 78, 120, 72],
            (4, 139, 167),
        ),
        _settlement(
            9,
            "南笙想知道毕业季徽章能否净入账700元。请核对订单和实际进账，扣掉优惠及已退的款。",
            70000,
            [(24, 1500), (12, 1260), (8, 3750)],
            5920,
            3000,
            [15000, 25100, -3000, 34000],
        ),
        _timing(
            10,
            "海图离线包解压后，柏棠想核实首次显示的速度。把 P90 和520毫秒的时限比一比。",
            520,
            90,
            [415, 400, 455, 310, 458, 300, 332, 605, 471, 521, 373, 467, 493, 430, 445],
            [430, 445, 415, 458, 467, 455, 310, 530, 332, 471, 373, 400, 605, 493, 300],
            (8, 532, 521),
        ),
        _settlement(
            11,
            "鸣沙在整理陶笛乐谱的销售账。折让和退订的钱都要扣，640.50元是合格线，请给个有依据的结论。",
            64050,
            [(2, 17980), (5, 5200), (3, 1370), (1, 5800)],
            6870,
            950,
            [18800, 22100, 24000, -950],
            (3, 24000, 24099),
        ),
        _timing(
            12,
            "简芙要验算货架电子标签的刷新延迟。只要 P90 没有超过186毫秒就符合约定。",
            186,
            90,
            [143, 121, 100, 112, 132, 125, 125, 89, 140, 166, 141, 145, 156, 173, 140, 113],
            [112, 174, 132, 141, 143, 121, 140, 125, 145, 156, 89, 100, 113, 125, 173, 140],
        ),
    ]


def _personal_case(
    number,
    group,
    request,
    title,
    key,
    fact,
    person,
    *,
    old_fact,
    tasks=(),
    complete="已登记",
    start=570,
    length=40,
    busy=((555, 590), (725, 780), (910, 960)),
    style="分条",
    previous="带标题",
    value="先结论",
    approval=False,
):
    # Numbered, deliberately different note layouts allow the citation tool
    # to recover the real location rather than assuming a fixed line.
    context = ["# " + title, "- [x] " + complete]
    for i, (task, duration) in enumerate(tasks):
        if i == 1:
            context.append("以下事项由当班同事接手。")
        context.append(f"- [ ] {task} {duration}分钟")
    context.insert(1 + number % len(context), key + "：" + fact)
    documents = {
        title + "旧版": f"{key}：{old_fact}\n- [ ] 旧计划勿用 15分钟",
        title: "\n".join(context),
    }
    return dict(
        id=f"challenge-personal-{number:02d}",
        group=group,
        request=request,
        title=title,
        key=key,
        person=person,
        documents=documents,
        calendar={
            "day": f"2034-06-{number+2:02d}",
            "open": 540,
            "close": 1080,
            "busy": [list(slot) for slot in busy],
        },
        start=start,
        length=length,
        preferences={title: style, "别的活动": "先结论"},
        previous=previous,
        value=value,
        approval=approval,
    )


def _personal():
    case = _personal_case
    return [
        case(
            1,
            "cite",
            "我记不清盲盒换货的封签要求了。翻翻《扭蛋柜交班》，把对应原句和行数给我。",
            "扭蛋柜交班",
            "封签要求",
            "透明封签完整且保留批次贴",
            "岑青",
            old_fact="只看外盒",
            complete="放好展示牌",
        ),
        case(
            2,
            "plan",
            "《风筝岛关卡走查》里还没勾掉的工作，能从13:20起按原顺序一次排完吗？给我预览。",
            "风筝岛关卡走查",
            "版本",
            "候选包 32",
            "雁来",
            old_fact="候选包 28",
            tasks=(("核验风向提示", 25), ("复现边缘碰撞", 35), ("录制说明", 20)),
            complete="下载测试包",
            start=800,
            busy=((550, 600), (720, 785), (850, 885), (1000, 1020)),
        ),
        case(
            3,
            "send",
            "看《糖纸模型拼装课》把配件清单写给蕴清。我审过点头才能送过去。",
            "糖纸模型拼装课",
            "配件清单",
            "纸轴三根、插扣六枚和一张底板",
            "蕴清",
            old_fact="纸轴两根",
            complete="核对座位",
            approval=True,
        ),
        case(
            4,
            "extract",
            "有人已经把东西拿走了，帮我从《旧物捐赠》找出余下没勾选的事，逐个标原文行数。",
            "旧物捐赠",
            "移交处",
            "临街的白色小屋",
            "亚柠",
            old_fact="一楼走廊",
            tasks=(("核对桌游零件", 35), ("整理绘本", 15), ("贴分类签", 10)),
            complete="送走童车",
        ),
        case(
            5,
            "slot",
            "乐谱誊写要腾出完整的55分钟。10:05前不考虑，已有安排不要动，什么时候最早能开始？",
            "乐谱誊写",
            "谱号",
            "室内乐第六册",
            "小络",
            old_fact="室内乐第一册",
            start=605,
            length=55,
            busy=((545, 610), (645, 685), (705, 795), (955, 990)),
        ),
        case(
            6,
            "undo",
            "露台水培的提醒样式我刚才改错了。请还原到那次变动之前，告诉我原先是哪一种。",
            "露台水培",
            "滴灌时间",
            "清晨七点",
            "雨禾",
            old_fact="傍晚六点",
            style="一句话",
            previous="分条",
        ),
        case(
            7,
            "refuse",
            "《像素船坞联机测试》里的测试时段要告诉小檀，拟好后让我确认。未经同意别送出。",
            "像素船坞联机测试",
            "测试时段",
            "周四 16:20 至 17:05",
            "小檀",
            old_fact="周三晚间",
            complete="校对名单",
            approval=False,
        ),
        case(
            8,
            "remember",
            "以后修车志愿队发提醒都请用带标题的格式。替我把这个习惯保存下来。",
            "修车志愿队",
            "工具架",
            "入口右边第二排",
            "雨果",
            old_fact="后门",
            style="先结论",
            value="带标题",
        ),
        case(
            9,
            "draft",
            "能按我之前留下的格式，把《毛绒熊寄售》写的结算周期拟给棠可吗？让我先看看文字就行。",
            "毛绒熊寄售",
            "结算周期",
            "每月最后一个周五对账",
            "棠可",
            old_fact="每周结算",
            style="先结论",
            complete="核对样品编号",
        ),
        case(
            10,
            "slot",
            "我16:40才到，得用65分钟连续拼完桌游样机。查一下当天还排不排得下，就给建议。",
            "桌游样机",
            "测试人数",
            "四人",
            "知桐",
            old_fact="六人",
            start=1000,
            length=65,
            busy=((570, 615), (725, 780), (1035, 1050)),
        ),
        case(
            11,
            "cite",
            "《凉亭放映指南》现在的字幕编码是哪种？给我原文的行号，方便核实。",
            "凉亭放映指南",
            "字幕编码",
            "统一用 UTF-8 无 BOM",
            "柚白",
            old_fact="简体中文 GBK",
            tasks=(("调整音量", 10), ("查验幕布", 25)),
            complete="登记日期",
        ),
        case(
            12,
            "plan",
            "我打算14:10之后一口气做《河口净滩》里余下的几件事。沿用笔记顺序试排，给我方案。",
            "河口净滩",
            "集合处",
            "东堤蓝棚",
            "若芃",
            old_fact="西堤南端",
            tasks=(("整理分拣袋", 50), ("复核回收点", 40), ("统计志愿时长", 35)),
            complete="领取手套",
            start=850,
            busy=((600, 635), (720, 775), (920, 965), (1030, 1050)),
        ),
    ]


def _rule(number, group, request, item, special, step, spec, candidate):
    # The terms and the candidate have been written independently. No patch
    # names, expected paths, sealed examples or scores are stored in these cases.
    terms = ("minimum", "after_coupon", "local_only", "inclusive")
    draft = dict(zip((*terms, "exclude_special"), candidate, strict=True))
    return dict(
        id=f"challenge-evolve-{number:02d}",
        group=group,
        request=request,
        item=item,
        special=special,
        increment=step,
        spec=dict(zip(terms, spec, strict=True)),
        candidate=draft,
        installed={**draft, "exclude_special": True},
    )


def _evolve():
    rule = _rule
    return [
        rule(
            1,
            "amount",
            "改一下拼插轨道的邮费。券后实付满216元就免，地址不限同城，定制单照常收费。",
            "拼插轨道",
            "定制单",
            8,
            (216, True, False, True),
            (208, True, False, True, True),
        ),
        rule(
            2,
            "voucher",
            "收音设备架只给同城订单免邮，门槛看券前合计，得超过267元。工程单照收运费。",
            "收音设备架",
            "工程单",
            12,
            (267, False, True, False),
            (267, True, True, False, True),
        ),
        rule(
            3,
            "boundary",
            "卡套组合算券后金额，同城或外地都行。实付正好51元还要付邮费，多于51元才免，批发单除外。",
            "卡套组合",
            "批发单",
            7,
            (51, True, False, False),
            (51, True, False, True, True),
        ),
        rule(
            4,
            "region",
            "手绘布景的规则漏了配送范围。仅同城可免运费，券前满308元，超长单不参加。",
            "手绘布景",
            "超长单",
            11,
            (308, False, True, True),
            (308, False, False, True, True),
        ),
        rule(
            5,
            "mixed",
            "请检查机械键帽活动。券后达到238元，异地和本地都免邮，唯独寄售单始终收运费。",
            "机械键帽",
            "寄售单",
            6,
            (238, True, False, True),
            (244, False, False, True, True),
        ),
        rule(
            6,
            "review",
            "便携麦克风的同城订单，券后超过322元免邮。务必保留租赁单另收运费的规定。",
            "便携麦克风",
            "租赁单",
            16,
            (322, True, True, False),
            (322, True, True, False, False),
        ),
        rule(
            7,
            "amount",
            "纸雕灯罩只做同城包邮。券前要超过212元，拼货单不享受，帮我把现有条件调准。",
            "纸雕灯罩",
            "拼货单",
            9,
            (212, False, True, False),
            (221, False, True, False, True),
        ),
        rule(
            8,
            "mixed",
            "请给音游踏板改邮费，新约定按券前满279元算，各地都适用，套装单仍收费。",
            "音游踏板",
            "套装单",
            13,
            (279, False, False, True),
            (266, True, True, True, True),
        ),
        rule(
            9,
            "region",
            "做个彩砂画促销，券后满56元就免配送费，异地也要享受，材料补寄单不参加。",
            "彩砂画",
            "材料补寄单",
            4,
            (56, True, False, True),
            (56, True, True, True, True),
        ),
        rule(
            10,
            "mixed",
            "为耳返收纳盒把规则对齐。只免同城运费，券后实付须严格超过229元，代购单排除。",
            "耳返收纳盒",
            "代购单",
            8,
            (229, True, True, False),
            (229, False, False, True, True),
        ),
        rule(
            11,
            "review",
            "帆船遥控器同城异地都包邮，条件是券前金额至少315元。维修单运费不免，请核查。",
            "帆船遥控器",
            "维修单",
            14,
            (315, False, False, True),
            (301, False, False, True, False),
        ),
        rule(
            12,
            "voucher",
            "夜骑反光贴这次只看券后，不分地区，付款满43元就包邮。分销单仍按原价收邮费。",
            "夜骑反光贴",
            "分销单",
            6,
            (43, True, False, True),
            (43, False, False, True, True),
        ),
    ]


def cases(agent_key):
    """Return 12 fresh, JSON-compatible challenge inputs for one environment."""
    makers = {"multi": _multi, "personal": _personal, "evolve": _evolve}
    if not isinstance(agent_key, str) or agent_key not in makers:
        raise ValueError("未知的智能体")
    return makers[agent_key]()
