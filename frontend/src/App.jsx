import { useCallback, useEffect, useState } from 'react'

const tabs = ['证册廊', '卡点台', '辅证匣', '收口灯', '禁偷渡', '演练步', '对读栏', '班况条']

async function api(path, opts) {
  const res = await fetch(path, {
    headers: { 'Content-Type': 'application/json' },
    ...opts,
  })
  if (!res.ok) {
    const t = await res.text()
    throw new Error(t || res.statusText)
  }
  return res.json()
}

function Badge({ ok, text }) {
  return <span className={`badge ${ok ? 'ok' : 'bad'}`}>{text}</span>
}

export default function App() {
  const [tab, setTab] = useState('证册廊')
  const [busy, setBusy] = useState(false)
  const [flash, setFlash] = useState('')
  const [status, setStatus] = useState(null)
  const [catalog, setCatalog] = useState(null)
  const [gaps, setGaps] = useState([])
  const [aux, setAux] = useState([])
  const [limits, setLimits] = useState(null)
  const [scanHits, setScanHits] = useState([])
  const [drills, setDrills] = useState([])
  const [drillRows, setDrillRows] = useState([])
  const [compare, setCompare] = useState([])
  const [exportText, setExportText] = useState('')
  const [fateRows, setFateRows] = useState([])

  const refreshStatus = useCallback(async () => {
    setStatus(await api('/api/status'))
  }, [])

  const loadTab = useCallback(
    async (name) => {
      setBusy(true)
      setFlash('')
      try {
        if (name === '班况条' || name === '证册廊') await refreshStatus()
        if (name === '证册廊') setCatalog(await api('/api/catalog'))
        if (name === '卡点台') {
          const g = await api('/api/gaps')
          setGaps(g.缺口 || [])
        }
        if (name === '辅证匣') {
          const a = await api('/api/aux')
          setAux(a.辅证 || [])
        }
        if (name === '收口灯' || name === '禁偷渡' || name === '对读栏') {
          const r = await api('/api/check/run', { method: 'POST' })
          setLimits(r.门槛)
          setScanHits(r.扫描?.扫描命中 || [])
          setCompare(r.扫描?.条目 || [])
          setFateRows(r.对读两行 || [])
          await refreshStatus()
        }
        if (name === '演练步') {
          const d = await api('/api/drills')
          setDrills(d.演练 || [])
        }
      } catch (e) {
        setFlash(String(e.message || e))
      } finally {
        setBusy(false)
      }
    },
    [refreshStatus],
  )

  useEffect(() => {
    loadTab(tab)
  }, [tab, loadTab])

  async function runCheck() {
    setBusy(true)
    setFlash('')
    try {
      const r = await api('/api/check/run', { method: 'POST' })
      setLimits(r.门槛)
      setScanHits(r.扫描?.扫描命中 || [])
      setCompare(r.扫描?.条目 || [])
      setFateRows(r.对读两行 || [])
      setFlash(`扫描完成 · 耗时 ${r.扫描?.耗时毫秒 ?? '-'} ms`)
      await refreshStatus()
    } catch (e) {
      setFlash(String(e.message || e))
    } finally {
      setBusy(false)
    }
  }

  async function runDrill(code) {
    setBusy(true)
    setFlash('')
    try {
      const r = await api('/api/drill/run', {
        method: 'POST',
        body: JSON.stringify({ 编号: code }),
      })
      setLimits(r.门槛)
      setDrillRows((prev) => [r.结果, ...prev].slice(0, 20))
      setFlash(`${r.结果.标题} · ${r.结果.核对通过 ? '核对通过' : '未过'}`)
      await refreshStatus()
    } catch (e) {
      setFlash(String(e.message || e))
    } finally {
      setBusy(false)
    }
  }

  async function runAllDrills() {
    setBusy(true)
    setFlash('')
    try {
      const r = await api('/api/drill/run-all', { method: 'POST' })
      setDrillRows(r.明细 || [])
      setLimits(r.门槛)
      setFlash(`整批演练 · 未过 ${r.未过条数} · 耗时 ${r.耗时毫秒} ms`)
      await refreshStatus()
    } catch (e) {
      setFlash(String(e.message || e))
    } finally {
      setBusy(false)
    }
  }

  async function exportSummary() {
    setBusy(true)
    setFlash('')
    try {
      const r = await api('/api/export/summary')
      setExportText(r.正文 || '')
      setFlash(r.整包通过 ? '摘要已导出 · 门闩全过' : '摘要已导出 · 仍有门未过')
    } catch (e) {
      setFlash(String(e.message || e))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="shell">
      <header className="brand">
        <h1>证阶</h1>
        <p>阶梯引理观测台：看证册、卡点、辅证与收口门闩。页面只展示表格与摘要，不堆原始数据块。</p>
      </header>

      <nav className="nav">
        {tabs.map((name) => (
          <button
            key={name}
            type="button"
            className={tab === name ? 'on' : ''}
            onClick={() => setTab(name)}
          >
            {name}
          </button>
        ))}
      </nav>

      <main className="panel">
        {tab === '证册廊' && (
          <>
            <h2>证册廊</h2>
            <p className="lead">六个引理包入册。先看包况，再到卡点台与收口灯核对。</p>
            <div className="row">
              <button className="action secondary" disabled={busy} onClick={() => loadTab('证册廊')}>
                刷新证册
              </button>
            </div>
            {status && (
              <div className="kpis">
                <div className="kpi"><span>包数</span><strong>{status.包数}</strong></div>
                <div className="kpi"><span>已收口</span><strong>{status.已收口}</strong></div>
                <div className="kpi"><span>未收口</span><strong>{status.未收口}</strong></div>
                <div className="kpi"><span>偷渡句</span><strong>{status.偷渡句}</strong></div>
              </div>
            )}
            <table>
              <thead>
                <tr>
                  <th>编号</th>
                  <th>包名</th>
                  <th>说明</th>
                  <th>条目</th>
                  <th>已收口</th>
                  <th>未收口</th>
                </tr>
              </thead>
              <tbody>
                {(catalog?.包 || []).map((p) => (
                  <tr key={p.编号}>
                    <td>{p.编号}</td>
                    <td>{p.包名}</td>
                    <td>{p.说明}</td>
                    <td>{p.条目数}</td>
                    <td>{p.已收口}</td>
                    <td>{p.未收口}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </>
        )}

        {tab === '卡点台' && (
          <>
            <h2>卡点台</h2>
            <p className="lead">尚未收口的缺口标题。底座会故意留下卡点供演练扫描。</p>
            <div className="row">
              <button className="action secondary" disabled={busy} onClick={() => loadTab('卡点台')}>
                扫描缺口
              </button>
            </div>
            <table>
              <thead>
                <tr>
                  <th>包</th>
                  <th>标题</th>
                  <th>角色</th>
                  <th>状态</th>
                  <th>期望</th>
                </tr>
              </thead>
              <tbody>
                {gaps.map((g, i) => (
                  <tr key={`${g.标题}-${i}`}>
                    <td>{g.包编号}</td>
                    <td>{g.标题}</td>
                    <td>{g.角色}</td>
                    <td><Badge ok={false} text={g.状态} /></td>
                    <td>{g.期望收口}</td>
                  </tr>
                ))}
                {!gaps.length && (
                  <tr><td colSpan={5} className="muted">当前没有未收口缺口。</td></tr>
                )}
              </tbody>
            </table>
          </>
        )}

        {tab === '辅证匣' && (
          <>
            <h2>辅证匣</h2>
            <p className="lead">辅助条目是否已齐。主条目收口常依赖这里的台阶。</p>
            <div className="row">
              <button className="action secondary" disabled={busy} onClick={() => loadTab('辅证匣')}>
                刷新辅证
              </button>
            </div>
            <table>
              <thead>
                <tr>
                  <th>包</th>
                  <th>标题</th>
                  <th>状态</th>
                </tr>
              </thead>
              <tbody>
                {aux.map((a, i) => (
                  <tr key={`${a.标题}-${i}`}>
                    <td>{a.包编号}</td>
                    <td>{a.标题}</td>
                    <td>
                      <Badge ok={a.状态 === '已收口'} text={a.状态} />
                    </td>
                  </tr>
                ))}
                {!aux.length && (
                  <tr><td colSpan={3} className="muted">暂无辅助条目。</td></tr>
                )}
              </tbody>
            </table>
          </>
        )}

        {tab === '收口灯' && (
          <>
            <h2>收口灯</h2>
            <p className="lead">多门同时看：进程、偷渡、异常缺口、耗时。任一门红整次未完成。</p>
            <div className="row">
              <button className="action" disabled={busy} onClick={runCheck}>跑收口</button>
              <button className="action secondary" disabled={busy} onClick={exportSummary}>
                导出收口摘要
              </button>
            </div>
            <table>
              <thead>
                <tr>
                  <th>门闩</th>
                  <th>结果</th>
                  <th>说明</th>
                </tr>
              </thead>
              <tbody>
                {limits &&
                  Object.entries(limits).map(([k, g]) => (
                    <tr key={k}>
                      <td>{k}</td>
                      <td><Badge ok={!!g.通过} text={g.通过 ? '通过' : '未过'} /></td>
                      <td>{g.说明}</td>
                    </tr>
                  ))}
              </tbody>
            </table>
            {exportText && (
              <>
                <h2 style={{ marginTop: '1.2rem' }}>摘要正文</h2>
                <div className="export-box">{exportText}</div>
              </>
            )}
          </>
        )}

        {tab === '禁偷渡' && (
          <>
            <h2>禁偷渡</h2>
            <p className="lead">扫描未收口标记与偷渡句命中行。偷渡句必须为 0。</p>
            <div className="row">
              <button className="action" disabled={busy} onClick={runCheck}>重新扫描</button>
            </div>
            <div className="kpis">
              <div className="kpi">
                <span>偷渡句</span>
                <strong className={status?.偷渡句 ? 'bad' : 'ok'}>{status?.偷渡句 ?? '-'}</strong>
              </div>
              <div className="kpi">
                <span>命中行</span>
                <strong>{scanHits.length}</strong>
              </div>
            </div>
            <table>
              <thead>
                <tr>
                  <th>包名</th>
                  <th>种类</th>
                  <th>行号</th>
                  <th>说明</th>
                </tr>
              </thead>
              <tbody>
                {scanHits.map((h, i) => (
                  <tr key={`${h.包名}-${h.行号}-${i}`}>
                    <td>{h.包名}</td>
                    <td>{h.种类}</td>
                    <td>{h.行号}</td>
                    <td>{h.说明}</td>
                  </tr>
                ))}
                {!scanHits.length && (
                  <tr><td colSpan={4} className="muted">本轮无扫描命中（或尚未跑扫描）。</td></tr>
                )}
              </tbody>
            </table>
          </>
        )}

        {tab === '演练步' && (
          <>
            <h2>演练步</h2>
            <p className="lead">内置卡点演练。跑完看收口灯，不要只看一页。</p>
            <div className="row">
              <button className="action" disabled={busy} onClick={runAllDrills}>跑全部演练</button>
              <button className="action secondary" disabled={busy} onClick={() => loadTab('演练步')}>
                刷新列表
              </button>
            </div>
            <table>
              <thead>
                <tr>
                  <th>编号</th>
                  <th>标题</th>
                  <th>说明</th>
                  <th>期望</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {drills.map((d) => (
                  <tr key={d.编号}>
                    <td>{d.编号}</td>
                    <td>{d.标题}</td>
                    <td>{d.说明}</td>
                    <td>{d.期望}</td>
                    <td>
                      <button
                        className="action secondary"
                        disabled={busy}
                        onClick={() => runDrill(d.编号)}
                      >
                        跑演练
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            {!!drillRows.length && (
              <>
                <h2 style={{ marginTop: '1.2rem' }}>最近结果</h2>
                <table>
                  <thead>
                    <tr>
                      <th>编号</th>
                      <th>标题</th>
                      <th>结果</th>
                      <th>耗时</th>
                      <th>说明</th>
                    </tr>
                  </thead>
                  <tbody>
                    {drillRows.map((r, i) => (
                      <tr key={`${r.编号}-${i}`}>
                        <td>{r.编号}</td>
                        <td>{r.标题}</td>
                        <td>
                          <Badge ok={!!r.核对通过} text={r.核对通过 ? '通过' : '未过'} />
                        </td>
                        <td>{r.耗时毫秒} ms</td>
                        <td>{r.说明}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </>
            )}
          </>
        )}

        {tab === '对读栏' && (
          <>
            <h2>对读栏</h2>
            <p className="lead">期望收口集合与实得状态逐条对拍。</p>
            <div className="row">
              <button className="action" disabled={busy} onClick={runCheck}>重新对读</button>
              <button className="action secondary" disabled={busy} onClick={exportSummary}>
                导出收口摘要
              </button>
            </div>
            {fateRows.length > 0 && (
              <div className="fate-panel">
                <h3>命运两行 · 接口导出与页面对读同轮同值</h3>
                <div className="fate-lines">
                  {fateRows.map((f) => (
                    <div className="fate-line" key={f.锚}>
                      <span className="fate-axis">{f.轴}</span>
                      <Badge ok={f.实得 === '已收口'} text={f.实得} />
                      <code className="fate-literal">{f.行}</code>
                      <span className="fate-title">{f.标题}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}
            <table>
              <thead>
                <tr>
                  <th>包</th>
                  <th>标题</th>
                  <th>角色</th>
                  <th>实得</th>
                  <th>期望</th>
                </tr>
              </thead>
              <tbody>
                {compare.map((r, i) => (
                  <tr key={`${r.标题}-${i}`}>
                    <td>{r.包编号}</td>
                    <td>{r.标题}</td>
                    <td>{r.角色}</td>
                    <td>
                      <Badge ok={r.状态 === '已收口'} text={r.状态} />
                    </td>
                    <td>{r.期望收口}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            {exportText && <div className="export-box" style={{ marginTop: '1rem' }}>{exportText}</div>}
          </>
        )}

        {tab === '班况条' && (
          <>
            <h2>班况条</h2>
            <p className="lead">服务计数与说明。确认观测台连得上证明工程。</p>
            <div className="row">
              <button className="action secondary" disabled={busy} onClick={() => loadTab('班况条')}>
                刷新班况
              </button>
            </div>
            {status && (
              <div className="kpis">
                <div className="kpi"><span>扫描次数</span><strong>{status.扫描次数}</strong></div>
                <div className="kpi"><span>演练次数</span><strong>{status.演练次数}</strong></div>
                <div className="kpi"><span>进程异常</span><strong>{status.进程异常}</strong></div>
                <div className="kpi"><span>已收口</span><strong>{status.已收口}</strong></div>
                <div className="kpi"><span>未收口</span><strong>{status.未收口}</strong></div>
                <div className="kpi"><span>偷渡句</span><strong>{status.偷渡句}</strong></div>
              </div>
            )}
            <p className="muted">{status?.说明}</p>
          </>
        )}

        {flash && <p className="flash">{flash}</p>}
      </main>
    </div>
  )
}
