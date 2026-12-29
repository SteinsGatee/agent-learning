import React, { useEffect, useRef, useState } from 'react'
import { createRoot } from 'react-dom/client'
import {
  Activity,
  AlertCircle,
  ArrowRight,
  Check,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  CircleCheck,
  Clock3,
  Columns2,
  Cpu,
  FlaskConical,
  LoaderCircle,
  Play,
  RotateCcw,
  SlidersHorizontal
} from 'lucide-react'
import { gsap } from 'gsap'
import Lenis from 'lenis'

const fmt = n => n.toLocaleString('zh-CN')
const time = n => (n >= 1000 ? (n / 1000).toFixed(2) + ' 秒' : fmt(n) + ' ms')
const percent = n => (100 * n).toFixed(1) + '%'
const versionName = { base: '原始模型', tuned: '微调策略', guided: '手动试跑' }
const motion = matchMedia('(prefers-reduced-motion: no-preference)')
const agentOrder = ['multi', 'personal', 'evolve']

// Three original vector miniatures share the same 120 × 98 drawing surface.
function SymbolArt({ id }) {
  const dark = '#164b41',
    green = '#74bda2',
    mint = '#d3e9d3',
    sand = '#ffedbf',
    orange = '#ff8b53'
  const node = (x, y, a, b) => (
    <g transform={`translate(${x} ${y})`}>
      <path fill={b} d="M-15 2v13l15 8 15-8V2L0-6Z" />
      <path fill={a} d="M-15 2 0-6 15 2 0 10Z" />
      <path d="M0 10v13M-9 9v4m4-2v4" />
    </g>
  )
  return (
    <svg
      className="miniature"
      viewBox="0 0 120 98"
      stroke={dark}
      strokeWidth="2.4"
      strokeLinecap="round"
      strokeLinejoin="round"
      fill="none"
      aria-hidden="true"
    >
      <ellipse cx="60" cy="87" rx="47" ry="5.5" fill={dark} opacity=".13" stroke="none" />
      {id === 'multi' && (
        <>
          <path d="M60 33v15L24 66m36-18 36 18M24 66l36 18 36-18" stroke={green} strokeWidth="5" />
          <circle cx="60" cy="48" r="4.5" fill={orange} />
          {node(60, 13, sand, orange)}
          {node(24, 56, '#e9f5db', green)}
          {node(96, 56, '#e9f5db', green)}
          <path d="m28 20-6-6m6 15H16m75-8 7-7m-6 16h11" stroke={orange} strokeWidth="3" />
          <path fill={orange} d="m48 73 12-6 12 6-12 6z" />
        </>
      )}
      {id === 'personal' && (
        <>
          <g transform="rotate(-8 55 52)">
            <rect x="17" y="20" width="72" height="66" rx="8" fill={green} />
            <rect x="17" y="15" width="72" height="66" rx="8" fill={sand} />
            <path d="M17 33v-9q0-9 9-9h54q9 0 9 9v9Z" fill={orange} />
            <path d="M33 10v12M53 10v12M73 10v12" strokeWidth="4" />
            <path d="M28 46h8m9 0h8m9 0h8M28 57h8m9 0h8m-25 11h8" />
            <path d="m46 66 4 4 6-8" strokeWidth="3" />
          </g>
          <circle cx="87" cy="64" r="24" fill={mint} />
          <circle cx="87" cy="64" r="18" fill="#fffcf1" />
          <path d="M87 52v12l10 5" strokeWidth="3" />
          <circle cx="87" cy="64" r="3" fill={orange} />
          <path d="M98 16v14m-7-7h14" stroke={orange} strokeWidth="3" />
        </>
      )}
      {id === 'evolve' && (
        <>
          <path d="M27 67C10 41 30 13 56 13h12M94 32c17 28-4 55-32 55h-8" stroke={green} strokeWidth="5" />
          <path d="m60 6 12 7-12 7M59 80l-12 7 12 7" stroke={green} strokeWidth="4" />
          <path d="M32 43 58 30l29 14v24L60 82 32 68Z" fill={mint} />
          <path d="M32 43 58 30l29 14-27 14Z" fill={sand} />
          <path fill={green} d="M60 58v24l27-14V44Z" />
          <path d="M60 44V28m0 8 15-14" strokeWidth="3" />
          <path d="M60 35Q36 34 40 14q20-3 20 21Z" fill={green} />
          <path d="M61 32Q60 9 87 12q-2 20-26 20Z" fill={orange} />
          <path d="m40 60 5 5 8-12" strokeWidth="3" />
        </>
      )}
    </svg>
  )
}

async function api(url, payload) {
  const response = await fetch(
    url,
    payload
      ? {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload)
        }
      : { cache: 'no-store' }
  )
  if (!response.headers.get('content-type')?.includes('json'))
    throw Error('没有收到本机训练服务的响应，请从服务提供的地址打开本页。')
  const data = await response.json()
  if (!response.ok || data.error) throw Error(data.error || '本机服务返回错误 ' + response.status)
  return data
}

function Masthead({ info }) {
  return (
    <header>
      <div className="frame mast">
        <div className="brand">
          <svg viewBox="0 0 40 40" width="39" height="39" aria-hidden="true">
            <rect width="40" height="40" rx="10" fill="#134239" />
            <path d="M5 30 17 8h6l12 22h-7L20 16l-8 14Z" fill="#f8edcf" />
            <circle cx="20" cy="27" r="4.5" fill="#ff8951" />
          </svg>
          <strong>Agent Atelier</strong>
          <span>本机训练台</span>
        </div>
        {info && (
          <div className="model">
            <Cpu size={17} />
            <b>{info.model}</b>
            <span>{info.engine}</span>
            <i />
            本机已连接
          </div>
        )}
      </div>
    </header>
  )
}

function Agents({ agents, active, select, busy }) {
  return (
    <div role="group" aria-label="选择智能体" className="agents">
      {agents.map(agent => (
        <button
          type="button"
          key={agent.id}
          className="agent"
          aria-pressed={agent.id === active}
          disabled={busy}
          onClick={() => select(agent.id)}
        >
          <SymbolArt id={agent.id} />
          <span className="agent-name">
            <strong>{agent.name}</strong>
            <span>{agent.about}</span>
          </span>
          {agent.id === active && (
            <i className="chosen">
              <Check size={14} />
            </i>
          )}
        </button>
      ))}
    </div>
  )
}

const defaults = scenario =>
  Object.fromEntries(scenario.fields.map(field => [field.id, String(field.value)]))
function Parameter({ field, value, change }) {
  const { type, label, options, min, max, step } = field
  return (
    <label className={type === 'text' ? 'long' : ''}>
      <span>{label}</span>
      {type === 'select' ? (
        <select value={value} onChange={change} required>
          {options.map(o => (
            <option key={o.value} value={o.value}>
              {o.label}
            </option>
          ))}
        </select>
      ) : (
        <input
          type={type}
          value={value}
          onChange={change}
          required
          min={min}
          max={max}
          step={step ?? (type === 'number' ? 1 : undefined)}
        />
      )}
    </label>
  )
}

function Editor({ agent, scenario, values, choose, change, run, busy }) {
  const choices = agent.cases
  const pos = choices.indexOf(scenario)
  const form = useRef(null)
  function cycle(dir) {
    choose(choices[(pos + dir + choices.length) % choices.length])
  }
  useEffect(() => {
    function key(e) {
      if ((e.metaKey || e.ctrlKey) && e.key === 'Enter' && !e.repeat && !e.isComposing && !busy) {
        e.preventDefault()
        form.current.requestSubmit()
      }
    }
    window.addEventListener('keydown', key)
    return () => window.removeEventListener('keydown', key)
  }, [busy])
  return (
    <form
      ref={form}
      className="sheet editor"
      onSubmit={e => {
        e.preventDefault()
        run(e.nativeEvent.submitter?.value === 'compare')
      }}
    >
      <div className="row">
        <h2>
          <SlidersHorizontal />
          场景设置
        </h2>
        <button type="button" className="subtle" disabled={busy} onClick={() => change(defaults(scenario))}>
          <RotateCcw size={14} />
          恢复默认
        </button>
      </div>
      <fieldset disabled={busy}>
        <div className="row field-title">
          <label htmlFor="case">任务场景</label>
          <small>
            {pos + 1} / {choices.length}
          </small>
        </div>
        <div className="case-picker">
          <select
            id="case"
            value={scenario.id}
            onChange={e => choose(choices.find(c => c.id === e.target.value))}
          >
            {choices.map(c => (
              <option key={c.id} value={c.id}>
                {c.label}
              </option>
            ))}
          </select>
          <button
            type="button"
            aria-label="上一个场景"
            disabled={choices.length === 1}
            onClick={() => cycle(-1)}
          >
            <ChevronLeft />
          </button>
          <button
            type="button"
            aria-label="下一个场景"
            disabled={choices.length === 1}
            onClick={() => cycle(1)}
          >
            <ChevronRight />
          </button>
        </div>
        {scenario.fields.length > 0 && (
          <div className="fields">
            {scenario.fields.map(field => (
              <Parameter
                key={field.id}
                field={field}
                value={values[field.id]}
                change={e => change({ ...values, [field.id]: e.target.value })}
              />
            ))}
          </div>
        )}
        <div className="commands">
          <button
            className="primary"
            type="submit"
            value="tuned"
            aria-keyshortcuts="Meta+Enter Control+Enter"
            title="Ctrl 或 ⌘ + Enter"
          >
            <Play size={16} fill="currentColor" />
            运行微调版
          </button>
          <button type="submit" value="compare">
            <Columns2 size={17} />
            对比原始模型
          </button>
        </div>
      </fieldset>
      <div className="hint">对比时依次运行微调版和原始模型，共用同一组参数。</div>
    </form>
  )
}

function Score({ label, n, total, tuned }) {
  return (
    <div className={'bar' + (tuned ? ' tuned' : '')}>
      <span>{label}</span>
      <progress value={n} max={total} aria-label={label + '测试完成数'} />
      <code>
        {n}/{total}
      </code>
      <b>{percent(n / total)}</b>
    </div>
  )
}

function Evaluation({ stats }) {
  return (
    <section className="sheet evaluation">
      <div className="row">
        <h2>
          <Activity />
          独立评测
        </h2>
        {stats?.test > 0 ? <small>全流程通过率</small> : <small>待评测</small>}
      </div>
      {stats?.test > 0 && (
        <>
          <div className="bars">
            <Score label="原始模型" n={stats.before} total={stats.test} />
            <Score label="微调策略" n={stats.after} total={stats.test} tuned />
          </div>
          <div className="data-line">
            <span>
              训练任务 <b>{fmt(stats.train)}</b>
            </span>
            <span>
              决策样本 <b>{fmt(stats.decisions)}</b>
            </span>
            <span>
              训练阶段 <b>{fmt(stats.rounds)}</b>
            </span>
          </div>
          {stats.trained?.outcomes && (
            <p className="lab-outcomes">
              微调后 ·{' '}
              {Object.entries(stats.trained.outcomes)
                .map(([label, n]) => label + ' ' + n)
                .join('　')}
            </p>
          )}
          {stats.without_memory && (
            <p className="lab-outcomes">
              两边都排除同一版本已撤回的操作。关闭此记忆后，原始模型通过 {stats.without_memory.base}/
              {stats.test}，微调版通过 {stats.without_memory.tuned}/{stats.test}。
            </p>
          )}
          {stats.challenge && (
            <p className="lab-outcomes">
              另编场景 · 原始 {stats.challenge.before} / {stats.challenge.total}，微调{' '}
              {stats.challenge.after} / {stats.challenge.total}
            </p>
          )}
        </>
      )}
    </section>
  )
}

function Step({ item, index, edit }) {
  const [value, pick] = useState('')
  const choices = [...item.choices].sort((a, b) => b.p - a.p).slice(0, 3)
  return (
    <details className="event">
      <summary>
        <span className="ordinal">{String(index + 1).padStart(2, '0')}</span>
        <span className="tool">
          <b>
            {item.manual ? '手动 · ' : ''}
            {item.action}
          </b>
          <span>{item.output}</span>
        </span>
        <span className="duration">{time(item.ms)}</span>
        <ChevronDown size={16} />
      </summary>
      <div className="transcript">
        <h4>调用前可见状态</h4>
        <p>{item.observation}</p>
        <h4>工具输出</h4>
        <p>{item.output}</p>
        {choices.length > 0 && (
          <>
            <h4>
              {item.manual ? '替换前的模型选择' : '候选动作'} · 前 {choices.length} 项
            </h4>
            {choices.map(c => (
              <div className="candidate" key={c.letter}>
                <span className="letter">{c.letter}</span>
                <span>{c.action}</span>
                <progress value={c.p} max={1} aria-label={c.action + ' 相对分数'} />
                <code>{percent(c.p)}</code>
              </div>
            ))}
            <small>分数只比较本步候选动作，不能用来估计任务成功率。</small>
          </>
        )}
        {edit && (
          <div className="redirect">
            <label>
              <b>换一步工具</b>
              <select
                aria-label={'第 ' + (index + 1) + ' 步改用工具'}
                value={value}
                disabled={edit.busy}
                onChange={e => pick(e.target.value)}
              >
                <option value="">选择其他工具</option>
                {Object.entries(edit.actions)
                  .filter(([code]) => code !== item.letter && !item.excluded.includes(code))
                  .map(([code, name]) => (
                    <option key={code} value={code}>
                      {code} · {name}
                    </option>
                  ))}
              </select>
            </label>
            <button
              type="button"
              disabled={!value || edit.busy}
              onClick={() => edit.go({ index, expected: item.letter, letter: value })}
            >
              从此步试跑
            </button>
            <small>只改这一步，后续仍由模型决定。原结果和评测分数保持不变。</small>
          </div>
        )}
      </div>
    </details>
  )
}

function RunResult({ version, run, edit }) {
  const title = versionName[version]
  const section = useRef(null)
  useEffect(() => {
    if (!run?.steps || !motion.matches) return
    const ctx = gsap.context(() => {
      gsap.fromTo(
        '.conclusion',
        { opacity: 0.7, y: 4 },
        { opacity: 1, y: 0, duration: 0.25, ease: 'power2.out' }
      )
    }, section)
    return () => ctx.revert()
  }, [run])
  if (!run || run.pending)
    return (
      <section className="awaiting">
        {run?.pending ? <LoaderCircle className="spin" /> : <Clock3 />}
        <b>{title}</b>
        <span>{run?.pending ? '本机正在运行…' : '等待微调版运行结束'}</span>
      </section>
    )
  if (run.error)
    return (
      <section className="fault" role="alert">
        <AlertCircle />
        <b>{title}未能运行</b>
        <p>{run.error}</p>
      </section>
    )
  return (
    <section ref={section} className="execution">
      <div className={'conclusion ' + (run.success ? 'pass' : 'fail')}>
        <div className="row">
          <h3>{title}</h3>
          <span className="status">
            {run.success ? <CircleCheck size={16} /> : <AlertCircle size={16} />}
            {run.success ? '任务完成' : '未完成'}
          </span>
        </div>
        <p>{run.summary}</p>
        <div className="run-meta">
          {run.steps.length} 步 <span>·</span> {time(run.ms)}
        </div>
      </div>
      {run.steps.length > 0 && (
        <div className="steps">
          <div className="row">
            <h3>工具轨迹</h3>
            <small>{edit ? '展开步骤可换工具试跑' : '展开查看输入和候选'}</small>
          </div>
          {run.steps.map((item, index) => (
            <Step key={index} item={item} index={index} edit={edit} />
          ))}
        </div>
      )}
    </section>
  )
}

function Results({ scenario, dirty, outputs, busy, edit }) {
  const active = outputs?.versions.find(v => outputs[v]?.pending)
  const actual = outputs?.versions.map(v => outputs[v]?.request).find(Boolean)
  const completed = outputs?.versions.filter(v => outputs[v]?.steps).length
  const message = active
    ? versionName[active] + '运行中'
    : !outputs
      ? '等待运行'
      : completed === 0
        ? '运行失败'
        : completed < outputs.versions.length
          ? '部分完成'
          : '运行结束'
  return (
    <section className="sheet results" id="results" aria-label="执行结果">
      <div className="row">
        <h2>
          <FlaskConical />
          执行结果
        </h2>
        <span className={'state' + (busy ? ' working' : '')} role="status">
          {message}
        </span>
      </div>
      <section className="request">
        <div>{actual ? '实际执行的需求' : dirty ? '场景原文 · 运行时应用新参数' : '场景原文'}</div>
        <p>{actual || scenario.request}</p>
      </section>
      {!outputs ? (
        <div className="intro">
          <svg
            width="226"
            height="78"
            viewBox="0 0 226 78"
            aria-hidden="true"
            fill="none"
            strokeWidth="1.8"
            strokeLinecap="round"
            strokeLinejoin="round"
          >
            <path d="M15 43h190" stroke="#95b5a2" strokeDasharray="3 6" />
            <g stroke="#447365" fill="#e4f0e4">
              <rect x="7" y="25" width="39" height="35" rx="7" transform="rotate(-8 26 42)" />
              <path d="m17 39 19-3m-18 11 12-2" />
              <rect x="83" y="13" width="60" height="60" rx="16" />
              <rect x="88" y="8" width="50" height="58" rx="13" fill="#fffdf6" />
              <path d="M99 26h28m-28 11h28m-28 11h28" />
              <circle cx="106" cy="26" r="4.4" fill="#ff9957" />
              <circle cx="120" cy="37" r="4.4" fill="#ff9957" />
              <circle cx="110" cy="48" r="4.4" fill="#ff9957" />
              <rect x="181" y="25" width="38" height="35" rx="7" transform="rotate(8 199 42)" />
              <circle cx="192" cy="42" r="2" fill="#447365" />
              <circle cx="200" cy="43" r="2" fill="#447365" />
              <circle cx="208" cy="44" r="2" fill="#447365" />
            </g>
            <path d="m147 12 5-6m0 16 10-4m-85-3-8-6" stroke="#e68549" strokeWidth="3" />
          </svg>
          <h3>准备好后，运行这项任务</h3>
          <p>这里会展示实际结果和每一步的工具选择。</p>
        </div>
      ) : (
        <div className={'output-grid' + (outputs.versions.length > 1 ? ' pair' : '')}>
          {outputs.versions.map(version => (
            <RunResult
              key={version}
              version={version}
              run={outputs[version]}
              edit={version === 'tuned' ? edit : null}
            />
          ))}
        </div>
      )}
    </section>
  )
}

function Workbench({ info }) {
  const agents = agentOrder.map(id => info.agents.find(a => a.id === id))
  const [active, select] = useState('multi')
  const [sessions, store] = useState(() =>
    Object.fromEntries(
      agents.map(a => {
        const scenario = a.cases[0]
        return [a.id, { scenario, values: defaults(scenario) }]
      })
    )
  )
  const [busy, setBusy] = useState(false)
  const locked = useRef(false)
  const agent = agents.find(a => a.id === active)
  const { scenario, values, outputs } = sessions[active]
  function update(patch) {
    store(all => ({ ...all, [active]: { ...all[active], ...patch } }))
  }
  async function run(compare, intervention = null) {
    if (locked.current) return
    locked.current = true
    setBusy(true)
    const versions = intervention ? ['guided'] : compare ? ['tuned', 'base'] : ['tuned']
    const state = intervention ? { versions: ['tuned', 'guided'], tuned: outputs.tuned } : { versions }
    const params = { agent: active, case: scenario.id, values, ...(intervention ? { intervention } : {}) }
    if (window.innerWidth <= 900)
      requestAnimationFrame(() => {
        document
          .getElementById('results')
          ?.scrollIntoView({ behavior: motion.matches ? 'smooth' : 'instant', block: 'start' })
      })
    try {
      for (const version of versions) {
        state[version] = { pending: true }
        update({ outputs: { ...state } })
        try {
          state[version] = await api('/api/run', { ...params, version })
        } catch (error) {
          state[version] = { error: error.message }
        }
        update({ outputs: { ...state } })
      }
    } finally {
      locked.current = false
      setBusy(false)
    }
  }
  return (
    <>
      <Agents agents={agents} active={active} busy={busy} select={select} />
      <div className="workspace">
        <Editor
          agent={agent}
          scenario={scenario}
          values={values}
          busy={busy}
          run={run}
          choose={item => update({ scenario: item, values: defaults(item), outputs: null })}
          change={values => update({ values, outputs: null })}
        />
        <Results
          edit={{ actions: agent.actions, busy, go: change => run(false, change) }}
          scenario={scenario}
          outputs={outputs}
          busy={busy}
          dirty={scenario.fields.some(f => values[f.id] !== String(f.value))}
        />
        <Evaluation stats={agent.stats} />
      </div>
      <footer>合成场景 · 推理在本机运行，工具操作只在内存中模拟。</footer>
    </>
  )
}

function App() {
  const [info, setInfo] = useState(null)
  const [error, setError] = useState('')
  async function connect() {
    setError('')
    try {
      setInfo(await api('/api/info'))
    } catch (e) {
      setError(e.message)
    }
  }
  useEffect(() => {
    connect()
    const media = matchMedia(
      '(pointer: fine) and (min-width: 901px) and (prefers-reduced-motion: no-preference)'
    )
    let scroller
    function apply() {
      scroller?.destroy()
      scroller = media.matches
        ? new Lenis({
            autoRaf: true,
            lerp: 0.18,
            prevent: node => ['INPUT', 'SELECT', 'TEXTAREA'].includes(node.tagName)
          })
        : null
    }
    apply()
    media.addEventListener('change', apply)
    return () => {
      media.removeEventListener('change', apply)
      scroller?.destroy()
    }
  }, [])
  return (
    <>
      <a href="#studio" className="skip">
        跳到本机训练台
      </a>
      <Masthead info={info} />
      <main id="studio" className="frame">
        <div className="row opening">
          <h1>选择智能体</h1>
          <span>合成任务 · 仅在内存中操作</span>
        </div>
        {info ? (
          <Workbench info={info} />
        ) : error ? (
          <div className="sheet connection fault" role="alert">
            <AlertCircle />
            <h2>无法连接本机服务</h2>
            <p>{error}</p>
            <button type="button" onClick={connect}>
              重新连接
            </button>
          </div>
        ) : (
          <div className="sheet connection" role="status">
            <LoaderCircle className="spin" />
            正在读取本机配置…
          </div>
        )}
      </main>
    </>
  )
}

createRoot(document.getElementById('root')).render(<App />)
