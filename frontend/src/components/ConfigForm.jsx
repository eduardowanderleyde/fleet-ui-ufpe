import React from 'react'

// id = nome do tópico ROS2 gravado (bate 1:1 com o que o backend aceita,
// ver backend/main.py); desc = explicação curta pra quem não é de robótica.
const ALL_TOPICS = [
  { id: 'scan',     desc: 'LiDAR — mapa dos obstáculos ao redor' },
  { id: 'odom',     desc: 'rodas — posição estimada contando giros' },
  { id: 'imu',      desc: 'inercial — aceleração e rotação' },
  { id: 'pose',     desc: 'posição corrigida pelo SLAM (mais precisa que odom)' },
  { id: 'amcl_pose', desc: 'posição no mapa pronto (AMCL) — modo do robô real e do mundo CBSoft' },
  { id: 'ground_truth_pose_clean', desc: 'posição real exata, sem erro de estimativa — só na simulação' },
  { id: 'ble_rssi', desc: 'força do sinal Bluetooth (BLE) — precisa do nó ble_rssi_publisher rodando' },
]

// Robô real: grava sempre isto (posição no mapa do AMCL, laser e rodas). Os
// outros tópicos da lista são da simulação ou não foram testados no robô.
export const ROBOT_TOPICS = ['scan', 'odom', 'amcl_pose']

const S = {
  label:    { fontSize: '0.73rem', fontWeight: 600, color: '#94a3b8', display: 'block', letterSpacing: '0.01em' },
  input:    { background: '#0d0f14', border: '1px solid #262e40', borderRadius: '7px', color: '#e6e9ef', padding: '0.42rem 0.6rem', fontSize: '0.82rem', outline: 'none', fontFamily: 'JetBrains Mono, monospace', width: '100%', boxSizing: 'border-box' },
  numInput: { background: '#0d0f14', border: '1px solid #262e40', borderRadius: '6px', color: '#e6e9ef', padding: '0.35rem 0.35rem', fontSize: '0.78rem', outline: 'none', fontFamily: 'JetBrains Mono, monospace', width: '100%', textAlign: 'center', boxSizing: 'border-box' },
  select:   { background: '#0d0f14', border: '1px solid #262e40', borderRadius: '7px', color: '#e6e9ef', padding: '0.4rem 0.55rem', fontSize: '0.82rem', outline: 'none', width: '100%', boxSizing: 'border-box' },
  section:  { background: '#161a22', border: '1px solid #242b3a', borderRadius: '10px', padding: '0.75rem 0.85rem', display: 'flex', flexDirection: 'column', gap: '0.6rem' },
  divider:  { height: '1px', background: '#202636', margin: '0.1rem 0' },
  field:    { display: 'flex', flexDirection: 'column', gap: '0.3rem', flex: 1 },
}

function btn(bg, color, disabled = false) {
  return { background: bg, color, border: `1px solid ${color}`, borderRadius: '7px', padding: '0.4rem 0.8rem', fontSize: '0.8rem', fontWeight: 600, cursor: disabled ? 'not-allowed' : 'pointer', opacity: disabled ? 0.55 : 1, fontFamily: 'inherit' }
}

function CmdToggle({ value, onChange }) {
  const labels = { record: 'Gravar', replay: 'Reproduzir' }
  return (
    <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '3px', padding: '3px', borderRadius: '9px', background: '#0d0f14', border: '1px solid #242b3a' }}>
      {['record', 'replay'].map(cmd => {
        const active = value === cmd
        return (
          <button
            key={cmd}
            type="button"
            onClick={() => onChange(cmd)}
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              justifyContent: 'center',
              gap: '0.35rem',
              padding: '0.42rem 0.5rem',
              fontSize: '0.78rem',
              fontWeight: 600,
              whiteSpace: 'nowrap',
              borderRadius: '6px',
              border: active ? '1px solid rgba(110, 231, 183, 0.35)' : '1px solid transparent',
              background: active ? '#065f46' : 'transparent',
              color: active ? '#6ee7b7' : '#8b92a8',
              cursor: 'pointer',
              fontFamily: 'inherit',
            }}>
            <span aria-hidden="true" style={{ fontSize: '0.72rem' }}>{cmd === 'record' ? '⏺' : '▶'}</span>
            <span>{labels[cmd]}</span>
          </button>
        )
      })}
    </div>
  )
}

// Pontos da rota escolhida para replay, só para ver: mesma numeração do mapa,
// com a distância desde o ponto anterior (no percurso_cbsoft, os 64 m e 31 m do "L").
function RoutePointsView({ poses }) {
  if (!poses?.length) return null
  const legs = poses.map((p, i) => i === 0 ? 0 : Math.hypot(p[0] - poses[i - 1][0], p[1] - poses[i - 1][1]))
  const total = legs.reduce((a, b) => a + b, 0)
  const num = { display: 'inline-flex', alignItems: 'center', justifyContent: 'center', width: '1.1rem', height: '1.1rem', borderRadius: '50%', background: '#4f46e5', color: '#eef2ff', fontSize: '0.64rem', fontWeight: 700, flexShrink: 0 }
  return (
    <div aria-label="Pontos da rota" style={{ display: 'flex', flexDirection: 'column', gap: '0.28rem', marginTop: '0.25rem', padding: '0.5rem 0.55rem', background: '#0d0f14', border: '1px solid #202636', borderRadius: '8px' }}>
      {poses.map((p, i) => (
        <div key={i} style={{ display: 'grid', gridTemplateColumns: '1.25rem minmax(0, 1fr) auto', alignItems: 'center', gap: '0.35rem', fontSize: '0.69rem', fontFamily: 'JetBrains Mono, monospace', color: '#cbd5e1' }}>
          <span style={num}>{i + 1}</span>
          <span style={{ whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>({p[0].toFixed(2)}, {p[1].toFixed(2)})</span>
          <span style={{ color: i === 0 ? '#6ee7b7' : '#64748b', fontSize: '0.66rem' }}>{i === 0 ? 'início' : `+${legs[i].toFixed(1)} m`}</span>
        </div>
      ))}
      <div style={{ borderTop: '1px solid #1e2535', marginTop: '0.15rem', paddingTop: '0.25rem', display: 'flex', justifyContent: 'flex-end' }}>
        <span style={{ fontSize: '0.68rem', color: '#94a3b8', fontFamily: 'JetBrains Mono, monospace', fontWeight: 600 }}>total {total.toFixed(1)} m</span>
      </div>
    </div>
  )
}

function WaypointList({ points, onChange }) {
  const update = (i, j, val) => onChange(points.map((p, pi) => pi === i ? p.map((v, vi) => vi === j ? parseFloat(val) || 0 : v) : p))
  const add    = ()  => onChange([...points, [0, 0, 0]])
  const remove = i   => onChange(points.filter((_, pi) => pi !== i))
  const move   = (i, delta) => {
    const next = [...points]
    const j = i + delta
    if (j < 0 || j >= next.length) return
    ;[next[i], next[j]] = [next[j], next[i]]
    onChange(next)
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '0.4rem' }}>
      {points.map((p, i) => (
        <div key={i} style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <span style={{ fontSize: '0.75rem', color: '#6366f1', width: '20px', textAlign: 'right', fontWeight: 700 }}>#{i + 1}</span>
          {['x', 'y', 'yaw'].map((lbl, j) => (
            <div key={lbl} style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '0.1rem' }}>
              <span style={{ fontSize: '0.65rem', color: '#4b5563' }}>{lbl}</span>
              <input type="number" step="0.1" value={p[j]} onChange={e => update(i, j, e.target.value)} style={S.numInput} />
            </div>
          ))}
          <div style={{ display: 'flex', gap: '0.2rem', marginTop: '0.9rem' }}>
            <button onClick={() => move(i, -1)} disabled={i === 0} style={{ ...btn('#161a22', '#2a3142', i === 0), padding: '0.2rem 0.45rem', fontSize: '0.75rem' }}>↑</button>
            <button onClick={() => move(i, 1)} disabled={i === points.length - 1} style={{ ...btn('#161a22', '#2a3142', i === points.length - 1), padding: '0.2rem 0.45rem', fontSize: '0.75rem' }}>↓</button>
            <button onClick={() => remove(i)} style={{ ...btn('#3a1a1a', '#f87171'), padding: '0.2rem 0.5rem', fontSize: '0.8rem' }}>✕</button>
          </div>
        </div>
      ))}
      <button onClick={add} style={{ ...btn('#161a22', '#6366f1'), padding: '0.3rem 0.75rem', fontSize: '0.8rem', alignSelf: 'flex-start', marginTop: '0.2rem' }}>
        + Waypoint
      </button>
    </div>
  )
}

function XYYaw({ value, onChange, label }) {
  const update = (i, val) => { const next = [...value]; next[i] = parseFloat(val) || 0; onChange(next) }
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '0.3rem' }}>
      {label && <span style={S.label}>{label}</span>}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, minmax(0, 1fr))', gap: '0.4rem' }}>
        {['x', 'y', 'yaw'].map((lbl, i) => (
          <div key={lbl} style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '0.12rem' }}>
            <span style={{ fontSize: '0.64rem', color: '#64748b', fontFamily: 'JetBrains Mono, monospace' }}>{lbl}</span>
            <input type="number" step="0.1" value={value[i]} onChange={e => update(i, e.target.value)} style={S.numInput} />
          </div>
        ))}
      </div>
    </div>
  )
}

export default function ConfigForm({
  cfg,
  onChange,
  currentPose,
  routeNames = [],
  routesLoading = false,
  routesError = null,
  onRefreshRoutes,
  routePoses = [],
  // Modo robô real: esconde o que é da simulação ou mexe no robô sem querer.
  robotMode = false,
}) {
  const set = (key, val) => onChange({ ...cfg, [key]: val })

  const toggleTopic = t => {
    const next = cfg.topics.includes(t) ? cfg.topics.filter(x => x !== t) : [...cfg.topics, t]
    set('topics', next)
  }

  const usarPoseAtual = () => {
    if (!currentPose?.valid) return
    set('initial_pose', [
      parseFloat(currentPose.x.toFixed(3)),
      parseFloat(currentPose.y.toFixed(3)),
      parseFloat(currentPose.yaw.toFixed(3)),
    ])
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '0.6rem' }}>

      <div style={S.section}>
        <CmdToggle value={cfg.command} onChange={v => set('command', v)} />

        {!robotMode && (
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '0.5rem' }}>
            <span style={S.label}>Robô</span>
            <select value={cfg.robot} onChange={e => set('robot', e.target.value)} style={{ ...S.select, width: '120px', padding: '0.32rem 0.5rem' }}>
              <option value="default">único</option>
              <option value="tb1">tb1</option>
              <option value="tb2">tb2</option>
            </select>
          </div>
        )}

        <div style={S.divider} />

        <div style={S.field}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <span style={S.label}>{cfg.command === 'replay' ? 'Rota para replay' : 'Nome da rota'}</span>
            {cfg.command === 'replay' && (
              <button onClick={onRefreshRoutes} disabled={routesLoading}
                style={{ background: 'none', border: 'none', color: routesLoading ? '#4b5563' : '#818cf8', cursor: routesLoading ? 'not-allowed' : 'pointer', fontSize: '0.7rem', padding: 0 }}>
                {routesLoading ? 'carregando…' : 'atualizar'}
              </button>
            )}
          </div>
          {cfg.command === 'replay' ? (
            <>
              <select value={cfg.route} onChange={e => set('route', e.target.value)} style={S.select}>
                <option value="">{routeNames.length ? 'selecione uma rota' : 'nenhuma rota encontrada'}</option>
                {cfg.route && !routeNames.includes(cfg.route) && <option value={cfg.route}>{cfg.route} (manual)</option>}
                {routeNames.map(route => <option key={route} value={route}>{route}</option>)}
              </select>
              {routesError && <span style={{ color: '#fbbf24', fontSize: '0.72rem' }}>Rotas indisponíveis: {routesError}</span>}
              <RoutePointsView poses={routePoses} />
            </>
          ) : (
            <input value={cfg.route} onChange={e => set('route', e.target.value)} placeholder="percurso_initial" style={S.input} />
          )}
        </div>
      </div>

      <div style={S.section}>
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
          <label style={{ display: 'flex', alignItems: 'center', gap: '0.45rem', cursor: 'pointer' }}>
            <input type="checkbox" checked={cfg.collect} onChange={e => set('collect', e.target.checked)} style={{ accentColor: '#6ee7b7', width: 15, height: 15, margin: 0 }} />
            <span style={{ fontSize: '0.8rem', color: cfg.collect ? '#6ee7b7' : '#8b92a8', fontWeight: 600 }}>Gravar bag</span>
          </label>
          {cfg.collect && !robotMode && (
            <span style={{ fontSize: '0.68rem', color: '#64748b', fontFamily: 'JetBrains Mono, monospace' }}>
              {cfg.topics.length}/{ALL_TOPICS.length}
            </span>
          )}
        </div>
        {cfg.collect && robotMode && (
          <span aria-label="Tópicos gravados" style={{ fontSize: '0.73rem', color: '#a0aec0', lineHeight: 1.4 }}>
            Grava <code>{ROBOT_TOPICS.join(', ')}</code>: laser, rodas e posição no mapa (de onde sai o CSV).
          </span>
        )}
        {cfg.collect && !robotMode && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.35rem' }}>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.3rem' }}>
              {ALL_TOPICS.map(({ id, desc }) => {
                const checked = cfg.topics.includes(id)
                return (
                  <label key={id} title={desc} style={{
                    display: 'inline-flex',
                    alignItems: 'center',
                    gap: '0.32rem',
                    cursor: 'pointer',
                    background: checked ? 'rgba(99,102,241,0.16)' : '#0d0f14',
                    border: `1px solid ${checked ? '#6366f1' : '#242b3a'}`,
                    borderRadius: '6px',
                    padding: '0.24rem 0.48rem',
                    maxWidth: '100%',
                  }}>
                    <input type="checkbox" checked={checked} onChange={() => toggleTopic(id)} style={{ accentColor: '#6366f1', margin: 0, width: 12, height: 12, flexShrink: 0 }} />
                    <span style={{ fontSize: '0.7rem', color: checked ? '#e6e9ef' : '#64748b', fontFamily: 'JetBrains Mono, monospace', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>{id}</span>
                  </label>
                )
              })}
            </div>
            {cfg.topics.includes('ble_rssi') && (
              <div style={{ marginTop: '0.2rem' }}>
                <span style={S.label}>Endereço BLE alvo</span>
                <input value={cfg.ble_target_address || ''} onChange={e => set('ble_target_address', e.target.value)}
                  placeholder="AA:BB:CC:DD:EE:FF" style={{ ...S.input, fontFamily: 'JetBrains Mono, monospace', marginTop: '0.2rem' }} />
              </div>
            )}
          </div>
        )}
      </div>

      <div style={S.section}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <span style={S.label}>Pose inicial</span>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.45rem' }}>
            {currentPose?.valid && (
              <span style={{ fontSize: '0.67rem', color: '#64748b', fontFamily: 'JetBrains Mono, monospace' }}>
                ({currentPose.x.toFixed(2)}, {currentPose.y.toFixed(2)})
              </span>
            )}
            <button onClick={usarPoseAtual} disabled={!currentPose?.valid}
              style={{ ...btn('#0d0f14', currentPose?.valid ? '#818cf8' : '#2a3142', !currentPose?.valid), fontSize: '0.7rem', padding: '0.18rem 0.48rem' }}>
              ⊕ Atual
            </button>
          </div>
        </div>
        <XYYaw value={cfg.initial_pose} onChange={v => set('initial_pose', v)} />
      </div>

      {(cfg.command === 'record' || !robotMode) && <div style={S.section}>
        {cfg.command === 'record' ? (
          <>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <span style={S.label}>Waypoints <span style={{ color: '#6366f1', fontWeight: 400 }}>— clica no mapa</span></span>
              <button onClick={() => set('points', [])}
                style={{ background: 'none', border: 'none', color: '#6b7280', cursor: 'pointer', fontSize: '0.72rem', padding: 0 }}>
                🗑 limpar
              </button>
            </div>

            {/* Coordenadas da simulação (ex.: 1,0): no mapa do hall caem a ~16 m do
                START, então somem no modo robô. */}
            {!robotMode && <div>
              <span style={{ ...S.label, marginBottom: '0.4rem' }}>Percursos predefinidos</span>
              <div style={{ display: 'flex', gap: '0.4rem', flexWrap: 'wrap' }}>
                {[
                  { label: 'Linha 1m',   pts: [[1,0,0],[2,0,0],[3,0,0]] },
                  { label: 'Linha 2m',   pts: [[0,1,0],[0,2,0],[0,3,0]] },
                  { label: 'Quadrado',   pts: [[1,0,0],[1,1,0],[0,1,0],[0,0,0]] },
                  { label: 'L',          pts: [[2,0,0],[4,0,0],[4,2,0]] },
                  { label: 'Zigzag',     pts: [[1,0,0],[2,1,0],[3,0,0],[4,1,0]] },
                ].map(({ label, pts }) => (
                  <button key={label} onClick={() => set('points', pts)}
                    style={{ background: '#0d0f14', border: '1px solid #2a3142', borderRadius: '6px',
                             color: '#8b92a8', cursor: 'pointer', fontSize: '0.72rem',
                             padding: '0.25rem 0.55rem', fontFamily: 'inherit' }}>
                    {label}
                  </button>
                ))}
              </div>
            </div>}

            <WaypointList points={cfg.points} onChange={v => set('points', v)} />
          </>
        ) : (
          <XYYaw label="Retornar ao início antes do replay" value={cfg.return_to_start} onChange={v => set('return_to_start', v)} />
        )}
      </div>}
    </div>
  )
}
