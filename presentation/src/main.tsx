import { lazy, Suspense, useEffect, useLayoutEffect, useRef, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { flushSync } from 'react-dom'
import '@fontsource-variable/geist'
import '@fontsource-variable/jetbrains-mono'
import './deck.css'
import { gsap, reduced } from './motion'
import { Fallback } from './geometry'
import { scenes, type Box } from './layout'
import { useScenePanels } from './ScenePanels'

const Network = lazy(() => import('./Network'))
const positions = ([left,top,width,height]:Box) => ({left,top,width,height})
const sculpturePosition = ([x,y,width,height]:Box) => ({x,y,scaleX:width/688,scaleY:height/319})
const lineOpacity = (scene:number) => scene===0 ? 0 : scene===1 ? .85 : .3
function circuit(i:number) {
  const layout=scenes[i]
  const [ox,oy,ow,oh]=layout.object
  const originX=ox+ow*.5, originY=oy+oh*.55
  return layout.boxes.map(([x,y,w,h])=>({originX,originY,x:x+(x<originX?w:0),y:y+h*.5}))
}
function DepthField() {
  return <svg className="depth-field" viewBox="0 0 688 319" aria-hidden="true">
    <defs><linearGradient id="plinth"><stop stopColor="#465cfa" stopOpacity="0"/><stop offset=".48" stopColor="#9477ed" stopOpacity=".57"/><stop offset="1" stopColor="#9065ef" stopOpacity="0"/></linearGradient></defs>
    <g fill="none" stroke="url(#plinth)">
      <ellipse cx="344" cy="242" rx="269" ry="46"/><ellipse cx="344" cy="248" rx="234" ry="39"/><ellipse cx="344" cy="256" rx="165" ry="26"/>
      <path d="M71 261 H617 M145 283 H544 M344 221 V298 M194 226 126 284 M494 226 562 284"/>
    </g>
    <path className="depth-ticks" d="M116 127 h8 m-4 -4 v8 M563 143 h8 m-4 -4 v8 M89 196 h6 m-3 -3 v6 M595 220 h6 m-3 -3 v6"/>
  </svg>
}
function App() {
  const viewport=useRef<HTMLDivElement>(null)
  const stage=useRef<HTMLElement>(null)
  const title=useRef<HTMLDivElement>(null)
  const object=useRef<HTMLDivElement>(null)
  const shells=useRef<(HTMLElement|null)[]>([])
  const paths=useRef<SVGGElement>(null)
  const timeline=useRef<gsap.core.Timeline|null>(null)
  const active=useRef(0)
  const requested=useRef(0)
  const links=useRef(circuit(0))
  const [scene,setScene]=useState(0)
  const [domain,setDomain]=useState(0)
  const [paused,setPaused]=useState(false)
  const [full,setFull]=useState(false)
  const [message,setMessage]=useState('')
  const items=useScenePanels(scene,domain,setDomain)
  const current=scenes[scene]
  function paint() {
    paths.current?.querySelectorAll('g').forEach((g,i)=>{
      const {originX,originY,x,y}=links.current[i]
      const mid=x+(originX-x)*.52
      const d=`M${x} ${y} C${mid} ${y} ${mid} ${originY} ${originX} ${originY}`
      g.querySelectorAll('path').forEach(path=>path.setAttribute('d',d))
      const node=g.querySelector('circle')!
      node.setAttribute('cx',String(x))
      node.setAttribute('cy',String(y))
    })
  }
  function place(i:number) {
    const target=scenes[i]
    target.boxes.forEach((box,j)=>gsap.set(shells.current[j],{...positions(box),opacity:box[3]>3?1:0}))
    gsap.set(object.current,{...sculpturePosition(target.object),opacity:target.light})
    gsap.set(paths.current,{opacity:lineOpacity(i)})
    links.current=circuit(i)
    paint()
  }
  function move(next:number) {
    if(next<0||next>=scenes.length) return
    requested.current=next
    if(timeline.current||next===active.current) return
    const previous=active.current
    const direction=next>previous?1:-1
    const target=scenes[next]
    if(previous===2&&next===3) setDomain(3)
    const root=stage.current!
    root.dataset.transitioning='true'
    root.setAttribute('aria-busy','true')
    const applyScene=()=>{
      active.current=next
      flushSync(()=>{
        if(next===2) setDomain(direction===1?0:3)
        setScene(next)
      })
    }
    const finish=()=>{
      timeline.current=null
      delete root.dataset.transitioning
      root.removeAttribute('aria-busy')
      if(requested.current!==next) move(requested.current)
    }
    if(reduced()) {place(next);applyScene();finish();return}
    const heading=title.current!
    const contents=shells.current.flatMap(shell=>shell?.firstElementChild?[shell.firstElementChild]:[])
    const tl=gsap.timeline({paused:true,onComplete:finish,defaults:{ease:'power3.inOut'}})
    timeline.current=tl
    target.boxes.forEach((box,i)=>tl.to(shells.current[i],{...positions(box),opacity:box[3]>3?1:0,duration:.94},i*.022))
    tl.to(object.current,{...sculpturePosition(target.object),opacity:target.light,duration:1.02},0)
    tl.to(paths.current,{opacity:lineOpacity(next),duration:.78},0)
    circuit(next).forEach((end,i)=>tl.to(links.current[i],{...end,duration:.95,onUpdate:paint},0))
    tl.to(heading,{y:-51*direction,clipPath:'inset(0% 0% 100% 0%)',duration:.36},0)
      .to(contents,{y:-10*direction,opacity:0,duration:.24},.11)
      .call(applyScene,[],.46)
      .set(heading,{y:39*direction,clipPath:'inset(100% 0% 0% 0%)'},.46)
      .set(contents,{y:12*direction},.46)
      .to(heading,{y:0,clipPath:'inset(0% 0% 0% 0%)',duration:.52},.46)
      .to(contents,{y:0,opacity:1,duration:.34},.63)
    tl.play()
  }
  async function fullscreen() {
    try {
      if(document.fullscreenElement) await document.exitFullscreen()
      else await document.documentElement.requestFullscreen()
      setMessage('')
    } catch {setMessage('Fullscreen is unavailable in this browser window.')}
  }
  useLayoutEffect(()=>{
    const root=viewport.current!
    const resize=()=>{
      const {width,height}=root.getBoundingClientRect()
      stage.current?.style.setProperty('--stage-scale',String(Math.min(width/1410,height/740)))
    }
    const observer=new ResizeObserver(resize)
    observer.observe(root)
    resize()
    place(0)
    return ()=>{observer.disconnect();timeline.current?.kill()}
  },[])
  useEffect(()=>{
    function keyboard(event:KeyboardEvent) {
      if(event.repeat||event.metaKey||event.ctrlKey||event.altKey) return
      if((event.target as HTMLElement)?.closest('input,select,textarea,[contenteditable]')) return
      const key=event.key.toLowerCase()
      if(key==='f'){event.preventDefault();void fullscreen();return}
      if(key==='p'){event.preventDefault();setPaused(value=>!value);return}
      if(!['arrowleft','arrowright',' ','home','end'].includes(key)) return
      event.preventDefault()
      move(key==='home'?0:key==='end'?scenes.length-1:requested.current+(key==='arrowleft'?-1:1))
    }
    const state=()=>setFull(Boolean(document.fullscreenElement))
    window.addEventListener('keydown',keyboard)
    document.addEventListener('fullscreenchange',state)
    return ()=>{window.removeEventListener('keydown',keyboard);document.removeEventListener('fullscreenchange',state)}
  },[])
  return <div className={`deck ${paused?'paused':''}`}>
    <header className="deck-header">
      <button className="brand mono" onClick={()=>move(0)} aria-label="Group 04, go to opening"><span>◇</span> GROUP 04</button>
      <span className="course mono">BOCCONI UNIVERSITY <i/> ADVANCED PYTHON — 30590</span>
      <button className="present mono" onClick={()=>void fullscreen()} aria-pressed={full}>⛶ {full?'Exit fullscreen':'Present'}</button>
    </header>
    <div ref={viewport} className="viewport">
      <main ref={stage} className="stage" data-scene={scene+1} aria-label={current.label}>
        <div ref={object} className="sculpture" aria-hidden="true">
          <div className="sculpture-floor"/><div className="sculpture-aura"/><DepthField/>
          <Suspense fallback={<Fallback/>}><Network paused={paused||reduced()} visible={!paused}/></Suspense>
        </div>
        <svg className="deck-wiring" viewBox="0 0 1280 720" aria-hidden="true"><g ref={paths}>{[0,1,2,3].map(i=><g key={i}><path/><path className="signal" pathLength="100"/><circle r="2.1"/></g>)}</g></svg>
        <div ref={title} className={`scene-title ${scene===0?'opening-title':''}`}>
          {scene!==0&&<p className="eyebrow mono"><i/>{current.label.toUpperCase()}</p>}
          <h1>{current.title.split('\n').map((line,i)=><span key={line} className={scene===0&&i===1?'iridescent':undefined}>{line}</span>)}</h1>
          {current.sub&&<p className="subtitle">{current.sub}</p>}
          {scene===0&&<button className="pill" onClick={()=>move(1)}>Begin presentation <span aria-hidden="true">›</span></button>}
        </div>
        {scene===0&&<div className="team mono"><span>Didac Bustamante Peroliu <b>— 3448644</b></span><span>Giada Monticelli <b>— 3272263</b></span><span>Gabriele Genovese</span><span>Francesco Serra</span></div>}
        {[0,1,2,3].map(i=><section key={i} ref={node=>{shells.current[i]=node}} className="panel-shell" aria-hidden={!items[i]}><div className="panel-content">{items[i]}</div></section>)}
      </main>
    </div>
    <footer className="deck-footer">
      <span className="scene-label mono" aria-live="polite">{String(scene+1).padStart(2,'0')} / {String(scenes.length).padStart(2,'0')} <i/> {current.label}</span>
      <nav aria-label="Scenes">{scenes.map(({label},i)=><button key={label} aria-label={`${i+1}. ${label}`} aria-current={scene===i?'step':undefined} onClick={()=>move(i)}/>)}</nav>
      <div className="deck-arrows"><button aria-label="Previous scene" onClick={()=>move(requested.current-1)} disabled={scene===0}>←</button><button aria-label="Next scene" onClick={()=>move(requested.current+1)} disabled={scene===scenes.length-1}>→</button></div>
    </footer>
    {message&&<span className="fullscreen-message" role="status">{message}</span>}
  </div>
}
createRoot(document.getElementById('root')!).render(<App/>)
