// Authored teaching materials. No text here is presented as a real company's data.
export function storefront() {
  return {
    topic: '夏季上新复盘 · 首周成交与履约',
    concurrency: 3,
    agents: [
      {
        id: 'a1',
        name: '数据分析员',
        kind: 'metrics',
        query: '首周成交额 支付订单 成交转化率',
        required: '',
        doc: null,
        limit: 3,
        deps: [],
      },
      {
        id: 'a2',
        name: '风险研究员',
        kind: 'risk',
        query: '延期发货 缺货 售后 投诉',
        required: '',
        doc: null,
        limit: 2,
        deps: [],
      },
      {
        id: 'a3',
        name: '行动编辑',
        kind: 'next',
        query: '本周计划 物流 复盘安排',
        required: '',
        doc: null,
        limit: 2,
        deps: [],
      },
    ],
    sources: [
      {
        name: '销售周报.md',
        text: [
          '# 夏季上新 · 第 1 周',
          '首周成交额为 128,400 元。',
          '首周支付订单为 1,284 单。',
          '首周成交转化率为 3.8%。',
          '轻量背包和折叠水杯的同单购买集中在周末。',
          '建议下次把工作日和周末的渠道效果分开看。',
        ].join('\n'),
      },
      {
        name: '仓配交接.txt',
        text: [
          '首周支付订单为 1,248 单。',
          '首周发出包裹 1,187 件。',
          '沿海仓延期发货集中在周五，补货到仓比计划晚了一天。',
          '折叠水杯的缺货风险尚未解除。',
          '物流组负责在周三前复核未发件，优先处理延期订单。',
        ].join('\n'),
      },
      {
        name: '复盘纪要.md',
        text: [
          '# 周一例会',
          '首周成交额为 128,400 元。',
          '新客反馈集中在背带调节和水杯清洁方式。',
          '售后投诉中，延期发货的反馈最多。',
          '本周计划由客服组更新水杯清洗指南。',
          '下一步由运营组核对支付时间和出库时间，分开记录两个口径。',
        ].join('\n'),
      },
    ],
  };
}

export function playtest() {
  return {
    topic: '纸舟计划 · 试玩反馈与下轮修复',
    concurrency: 2,
    agents: [
      {
        id: 'a1',
        name: '体验研究员',
        kind: 'facts',
        query: '玩家 操作 关卡 引导 反馈',
        required: '',
        doc: null,
        limit: 2,
        deps: [],
      },
      {
        id: 'a2',
        name: '性能分析员',
        kind: 'metrics',
        query: '帧时 延迟 内存',
        required: '',
        doc: 1,
        limit: 3,
        deps: [],
      },
      {
        id: 'a3',
        name: '测试负责人',
        kind: 'next',
        query: '复测 验收 修复 流程',
        required: '',
        doc: null,
        limit: 2,
        deps: ['a1', 'a2'],
      },
    ],
    sources: [
      {
        name: '试玩记录.md',
        text: [
          '# 纸舟计划试玩',
          '第一关多数玩家能独立找到顺流方向。',
          '第二关的逆流提示容易与背景混在一起。',
          '玩家反馈连续轻扫时方向操作偶尔丢失。',
          '下一轮试玩前，美术负责增大提示与河面颜色的对比度。',
        ].join('\n'),
      },
      {
        name: '设备测量.txt',
        text: [
          '中端机平均帧时 18 毫秒。',
          '连续转向输入延迟 96 毫秒。',
          '切换场景耗时 230 毫秒。',
          '测试组需要在相同场景复测连续转向，验收输入延迟。',
        ].join('\n'),
      },
      {
        name: '版本计划.md',
        text: [
          '操作逻辑将改为逐个消费轻扫输入。',
          '开发组计划先修复连续操作丢失，再复测第二关首通流程。',
          '第二关验收应包含色弱提示测试。',
        ].join('\n'),
      },
    ],
  };
}
