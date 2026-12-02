import { useLayoutEffect, useRef, useState, type ReactNode } from 'react'
import { cliCode, domains, experiment, lessons, limitations, money, principles, results, scenarioCode, workflow } from './deckContent'
import { gsap, reduced } from './motion'

export function Diagram({variant=0}:{variant?:number}) {
  const lines = ['M13 40 53 12 107 40 53 67 13 40 58 40 53 12 M58 40 53 67 M58 40 107 40','M14 39 30 14 47 39 30 65 14 39 M47 39 H74 L92 14 108 39 92 65 74 39 H108','M12 39 H53 L78 15 H107 M53 39 78 65 H107','M17 17 H103 V63 H17Z M38 17 V63 M73 17 V63 M17 39 H103']
  const nodes = [[[13,40],[53,12],[58,40],[107,40],[53,67]],[[14,39],[30,14],[47,39],[74,39],[92,65],[108,39]],[[12,39],[53,39],[78,15],[78,65],[107,15],[107,65]],[[17,17],[38,39],[73,39],[103,63]]]
  return <svg className="mini-diagram" viewBox="0 0 120 80" aria-hidden="true"><path d={lines[variant]}/><path d={lines[variant]} pathLength="100" className="signal"/>{nodes[variant].map(([x,y])=><circle key={x+','+y} cx={x} cy={y} r="2.1"/>)}</svg>
}
function Head({title,label}:{title:string;label?:string}) {
  return <div className="panel-head"><h2>{title}</h2>{label&&<span className="mono">{label}</span>}</div>
}
function Code({code}:{code:string}) {
  return <pre className="code">{code.split('\n').map((line,i)=><span className="code-line" key={i}><i aria-hidden="true">{i+1}</i><code>{line.split(/(def | in | None|Config|Product|ScenarioRun|np\.ndarray|\bBASELINE\b)/).map((part,j)=>j%2?<b key={j}>{part}</b>:part)}</code></span>)}</pre>
}
const simulationModules = [
  ['demand.py','Stochastic demand generation'],
  ['policies.py','Replenishment rules'],
  ['engine.py','Inventory dynamics'],
  ['metrics.py','Financial and operational performance'],
  ['scenarios.py · extensions/promotion.py','Experimental design and scenario comparison'],
]
const architecturePoints = [[400,45],[139,105],[192,222],[604,222],[661,105]]
function ArchitectureMap({active}:{active:number}) {
  const [name,modules,detail] = domains[active]
  return <><Head title={name} label={`DOMAIN 0${active+1}`}/><svg className={active===3?"architecture-map simulation-map":"architecture-map"} viewBox="0 0 800 248" role="img" aria-label="Five connected domains with shared models and money utilities at the center">
    {architecturePoints.map(([x,y],i)=><g key={i} className={active===i?'selected':''}><path d={`M400 133 L${x} ${y}`}/><path d={`M400 133 L${x} ${y}`} className="signal" pathLength="100"/><circle cx={x} cy={y} r={active===i?7:4}/><text x={x} y={y+(i===0?-16:20)}>{['Orchestration','Input','Persistence','Simulation','Reporting'][i]}</text></g>)}
    <g className="architecture-depth"><path d="M400 59 679 130 400 207 122 130Z M400 77 679 148 400 225 122 148Z M400 96 679 167 400 244 122 167Z"/></g><rect x="292" y="110" width="216" height="46" rx="4"/><text className="shared-map" x="400" y="138">Shared models and money</text>
  </svg><div className="domain-copy">{active===3?<dl className="simulation-modules">{simulationModules.map(([file,role])=><div key={file}><dt><code>{file}</code></dt><dd>{role}</dd></div>)}</dl>:<><span className="mono">{modules}</span><p>{detail}</p></>}</div></>
}
function ExecutionConfiguration({phase,run,reset}:{phase:number;run:()=>void;reset:()=>void}) {
  const running = phase>=0&&phase<workflow.length
  const fields = [['Configuration file','promotion.toml'],...experiment.filter(([name])=>name!=='Products')]
  return <><Head title="Simulation configuration"/><dl className="execution-fields">{fields.map(([label,value])=><div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}</dl><div className="execution-code"><Code code={cliCode}/></div><div className="execution-actions"><button className="pill run" onClick={run} disabled={running}>{phase===workflow.length?'Replay simulation':'Run simulation'}</button><button className="plain" disabled={phase<0} onClick={reset}>Reset</button></div></>
}
function ExecutionTable({phase,runId,onPhase}:{phase:number;runId:number;onPhase:(step:number)=>void}) {
  const group=useRef<HTMLDivElement>(null)
  useLayoutEffect(()=>{
    if (!runId || !group.current) return
    if (reduced()) {onPhase(workflow.length);return}
    const root=group.current
    const path=root.querySelector<SVGPathElement>('.run-path')!
    const trace=root.querySelector<SVGPathElement>('.run-trace')!
    const led=root.querySelector<SVGCircleElement>('.run-led')!
    const bars=root.querySelectorAll('.processing-bar')
    const length=path.getTotalLength()
    const context=gsap.context(()=>{
      gsap.set(trace,{strokeDasharray:length,strokeDashoffset:length})
      gsap.set(led,{x:12,y:20})
      const timeline=gsap.timeline({onComplete:()=>onPhase(workflow.length)})
      workflow.forEach((_,i)=>{
        const start=i*.56
        timeline.call(()=>onPhase(i),[],start)
        timeline.to(bars[i],{scaleX:1,duration:.42,ease:'power2.out'},start+.04)
        if(i<workflow.length-1) {
          timeline.to(led,{motionPath:{path,start:i/7,end:(i+1)/7},duration:.22,ease:'sine.inOut'},start+.34)
          timeline.to(trace,{strokeDashoffset:length*(1-(i+1)/7),duration:.22,ease:'sine.inOut'},start+.34)
        }
      })
    },root)
    return ()=>context.revert()
  },[runId,onPhase])
  return <><Head title="Execution workflow" label="ILLUSTRATIVE REPLAY"/><div ref={group} className="execution-table" data-phase={phase} role="table" aria-label="Execution workflow">
    <div className="execution-columns mono" role="row"><span role="columnheader">Step</span><span role="columnheader">Detail</span><span role="columnheader">Status</span></div>
    <div className="execution-rows">
      <svg viewBox="0 0 24 320" className="execution-line" aria-hidden="true"><path className="run-path" d="M12 20 V300"/><path className="run-trace" d="M12 20 V300"/><circle className="run-led" r="3.7"/></svg>
      {workflow.map(([name,detail],i)=>{
        const status=i<phase?'Complete':i===phase?'Running':'Queued'
        return <div className={`execution-row ${status.toLowerCase()}`} role="row" key={name}><i className="stage-node"/><span role="cell">{name}</span><span role="cell" className="detail">{i<=phase?detail:'—'}<i className="processing-bar"/></span><span role="cell"><b className="status mono">{status}</b></span></div>
      })}
    </div><p className="phase-note mono" role="status">{phase===workflow.length?'Workflow replay complete':phase<0?'Ready to replay':'Processing · '+workflow[phase][0]}</p>
  </div></>
}
const waterfallData = [
  ['Gross profit',5.46,0],['Holding costs',28.74,5.46],['Ordering costs',-14,34.20],['Operating result',20.20,0],
] as const
const resultData = results.flatMap(r=>[r.baseline,r.promotion])
const resultY=[43,76,150,183]
function AnalyticalChart({interpretation=false}:{interpretation?:boolean}) {
  const chart=useRef<SVGSVGElement>(null)
  const initial=useRef(true)
  const geometry=interpretation
    ? waterfallData.map(([,value,start],i)=>({x:48+i*182,y:215-Math.max(start,start+value)*4.6,width:108,height:Math.abs(value)*4.6}))
    : resultData.map((value,i)=>({x:113,y:resultY[i],width:value/3000*470,height:13}))
  useLayoutEffect(()=>{
    const rects=chart.current!.querySelectorAll('.analysis-bar')
    const first=initial.current
    initial.current=false
    const animation=gsap.timeline({defaults:{duration:reduced()?0:.63,ease:'power3.inOut'}})
    geometry.forEach((box,i)=>{
      if(first) gsap.set(rects[i],{attr:{...box,width:interpretation?box.width:0,height:interpretation?0:box.height}})
      animation.to(rects[i],{attr:box},i*.025)
    })
    return ()=>{animation.kill()}
  },[interpretation])
  return <><Head title={interpretation?'Fixed Quantity operating advantage':'Operating result'} label={interpretation?'PROMOTION · EUR':'EUR · ZERO BASELINE'}/>
    <svg ref={chart} className="analysis-chart" viewBox="0 0 760 254" role="img" aria-label={interpretation?'Fixed Quantity: €5.46 higher gross profit, €28.74 lower holding costs, €14.00 higher ordering costs, €20.20 net operating advantage.':results.map(r=>r.name+': baseline '+money(r.baseline)+', promotion '+money(r.promotion)).join('; ')}>
      <defs><linearGradient id="baseline-bar"><stop stopColor="#4355c3"/><stop offset="1" stopColor="#8499ff"/></linearGradient><linearGradient id="promotion-bar"><stop stopColor="#6544ce"/><stop offset="1" stopColor="#c0a1ff"/></linearGradient></defs>
      {interpretation?[215,169,123,77,31].map((y,i)=><g key={y}><path d={`M35 ${y} H723`}/><text x="28" y={y+4} textAnchor="end">{i*10}</text></g>):[113,270,426,583].map((x,i)=><g key={x}><path d={`M${x} 35 V211`}/><text x={x} y="233" textAnchor="middle">€{(i*1000).toLocaleString('en-IE')}</text></g>)}
      {geometry.map((_,i)=><rect className="analysis-bar" key={i} rx="1" fill={`url(#${interpretation?(i===2?'baseline':'promotion'):(i%2?'promotion':'baseline')}-bar)`}/>)}
      {interpretation?waterfallData.map(([label,value,start],i)=><g key={label} className="chart-label">
        <text x={102+i*182} y="237" textAnchor="middle">{label}</text>
        <text x={102+i*182} y={207-Math.max(start,start+value)*4.6} textAnchor="middle" className="chart-value">{i===3?'':value>0?'+':'−'}{money(Math.abs(value))}</text>
      </g>):<g className="chart-label"><text x="16" y="28" className="chart-value">Fixed Quantity</text><text x="16" y="134" className="chart-value">Order-Up-To</text>{resultData.map((value,i)=><g key={value}><text x="16" y={resultY[i]+11}>{i%2?'Promotion':'Baseline'}</text><text x="730" y={resultY[i]+11} textAnchor="end" className="chart-value">{money(value)}</text></g>)}</g>}
    </svg>
  </>
}
function Service({interpretation=false}:{interpretation?:boolean}) {
  return <><Head title={interpretation?'Service during promotion':'Promotion impact'} label={interpretation?'DEMAND FULFILMENT':'VS BASELINE'}/><div className="service-grid">
    {results.map(r=><article key={r.name}><h3>{r.name}</h3><strong>{interpretation?r.fill:'+'+money(r.impact)}</strong><p>{interpretation?`${r.lost} lost sales`:`+${r.change} · ${r.fill} fulfilment · ${r.lost} lost sales`}</p></article>)}
  </div>{!interpretation&&<p className="service-baseline">Baseline fulfilment was 100% for both policies.</p>}</>
}
export function useScenePanels(scene:number,domain:number,setDomain:(n:number)=>void):ReactNode[] {
  const [costView,setCostView]=useState(false)
  const [phase,setPhase]=useState(-1)
  const [runId,setRunId]=useState(0)
  const [revision,setRevision]=useState(0)
  useLayoutEffect(()=>{if(scene!==4){setPhase(-1);setRunId(0)}},[scene])
  function run() {const next=revision+1;setRevision(next);setPhase(0);setRunId(next)}
  function reset() {setRunId(0);setPhase(-1)}
  const note=(children:ReactNode)=><p className="ribbon">{children}</p>
  switch(scene) {
    case 0:return []
    case 1:return principles.map(([name,detail],i)=><article className="principle-content"><Diagram variant={i}/><div><h2>{name}</h2><p>{detail}</p></div></article>)
    case 2:return [<><Head title="Functional domains"/><div className="domain-list">{domains.map(([name],i)=><button key={name} aria-pressed={i===domain} onClick={()=>setDomain(i)}><i/><span className="mono">0{i+1}</span>{name}</button>)}</div></>,<ArchitectureMap active={domain}/>,note(<><code>models.py · money.py</code><span>Shared data structures and monetary utilities</span></>)]
    case 3:return [<><Head title="Independent scenario runner"/><div className="panel-copy"><p><code>run_scenarios()</code> runs every combination in memory, independently of the database and files.</p><div className="scenario-matrix"><span/><strong>Fixed Quantity</strong><strong>Order-Up-To</strong><b>Baseline</b><i/><i/><b>Promotion</b><i/><i/></div><p className="matrix-note">One demand path per scenario. Both policies receive the same demand.</p></div></>,<><Head title="Scenario runner" label="PYTHON EXCERPTS"/><Code code={scenarioCode}/></>,note('Seeded random generators make each comparison reproducible.')]
    case 4:return [<ExecutionConfiguration phase={phase} run={run} reset={reset}/>,<ExecutionTable phase={phase} runId={runId} onPhase={setPhase}/>,note(<code>python -m inventory_sim --config config/promotion.toml run-all</code>)]
    case 5:return [<><Head title="Promotion settings" label="SEED 2026"/><div className="promotion-stats"><article><strong>10%</strong><span>Price discount</span></article><article><strong>1.5×</strong><span>Demand multiplier</span></article></div><dl className="promotion-meta"><dt>Promoted products</dt><dd>Notebook and Pen</dd><dt>Simulation scope</dt><dd>8 products over 60 days</dd></dl></>,<PromotionTimeline/>,note('Only Notebook and Pen receive the discount and demand multiplier during days 15–30.')]
    case 6:return [<AnalyticalChart interpretation={costView}/>,<Service interpretation={costView}/>,note(costView?'Fixed Quantity led by €20.20 in this run. Its holding-cost savings and higher gross profit exceeded the additional ordering costs.':'Higher promotional demand offset lower unit margins for both policies under this configuration. Fixed Quantity maintained full demand fulfilment.'),<div className="analysis-controls" role="group" aria-label="Analytical view"><button aria-pressed={!costView} onClick={()=>setCostView(false)}>Promotion impact</button><button aria-pressed={costView} onClick={()=>setCostView(true)}>Cost & fulfilment</button></div>]
    case 7:return limitations.map(([name,detail,future],i)=><article className="limitation-line"><span className="mono">0{i+1}</span><div><h2>{name}</h2><p>{detail}</p></div><p className="future"><strong>Next test</strong>{future}</p></article>)
    case 8:return [...lessons.map(([name,detail],i)=><article className="reflection"><span className="mono">0{i+1}</span>{i<2&&<Diagram variant={i}/>}<h2>{name}</h2>{i===2&&<strong className="lesson-stat">376 <small>/ 20,000 runs</small></strong>}<p>{detail}</p></article>),note('Modular architecture helped us build together. Independent numerical checks established where the implementation needed correction.')]
    default:return []
  }
}
function PromotionTimeline() {
  const x=(day:number)=>137+(day-1)*10.5
  return <><Head title="Promotion window" label="60-DAY SIMULATION"/><svg className="promotion-timeline" viewBox="0 0 800 246" role="img" aria-label="Days 15 through 30: Notebook and Pen receive the promotion. The other six products continue at baseline settings.">
    <defs><linearGradient id="promotion-window" gradientUnits="userSpaceOnUse" x1="284" x2="452" y1="0" y2="0"><stop stopColor="#4c68df"/><stop offset="1" stopColor="#a56af0"/></linearGradient></defs>
    <rect x={x(15)} y="35" width="168" height="164" rx="4" className="window-zone"/>
    <text x={x(15)+84} y="23" textAnchor="middle" className="window-title">DAYS 15–30</text>
    {['Notebook','Pen','Other 6 products'].map((label,i)=><g key={label}><text x="12" y={76+i*54}>{label}</text><path d={`M${x(1)} ${70+i*54} H${x(60)}`}/>{i<2&&<path className="promotion-segment" d={`M${x(15)} ${70+i*54} H${x(30)+10.5}`}/>}</g>)}
    {[1,15,30,45,60].map(day=><g key={day}><path d={`M${x(day)} 196 v8`}/><text x={x(day)} y="224" textAnchor="middle">{day}</text></g>)}
  </svg><p className="promotion-caption">Baseline demand stays in place outside the highlighted period.</p></>
}