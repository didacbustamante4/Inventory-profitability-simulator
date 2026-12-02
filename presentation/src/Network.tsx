import { Component, useEffect, useMemo, useRef, type ReactNode } from 'react'
import { Canvas, useFrame, useThree } from '@react-three/fiber'
import { Line } from '@react-three/drei/core/Line.js'
import { AdditiveBlending, BufferGeometry, Color, DataTexture, Float32BufferAttribute, Group, Vector3 } from 'three'
import { coordinates, faces, facets, Fallback } from './geometry'

const vertices = coordinates.map(p=>new Vector3(...p))
const edges = [...new Map(faces.flatMap(face=>face.map((a,i)=>{
  const b=face[(i+1)%3]
  return [[Math.min(a,b),Math.max(a,b)].join(':'),[a,b]] as const
}))).values()]
const ridge=[0,5,10,15,20,25,30]
const frontColor = new Color('#b79afc')
const backColor = new Color('#4c70cf')
const wires = edges.flatMap(edge=>edge.flatMap(i=>vertices[i].toArray()))
const colors = edges.flatMap(edge=>edge.flatMap(i=>backColor.clone().lerp(frontColor,(vertices[i].z+1.4)/2.8).toArray()))
const glass = facets.flatMap(face=>face.flatMap(i=>vertices[i].toArray()))
const glassColors=facets.flatMap((face,i)=>face.flatMap(()=>new Color(i%2?'#765aff':'#4c79ff').toArray()))
const signalRoutes = [ridge,[1,6,11,16,21,26,31],[3,8,13,18,23,28,33]]
const lightPixels=new Uint8Array(32*32*4)
for(let i=0;i<32*32;i++){
  const distance=Math.hypot(i%32-15.5,Math.floor(i/32)-15.5)/15.5
  lightPixels.set([145,124,255,Math.round(210*Math.max(0,1-distance)**3)],i*4)
}
const nodeLight=new DataTexture(lightPixels,32,32)
nodeLight.needsUpdate=true

function Crystal({paused,onFirstFrame}:{paused:boolean;onFirstFrame:()=>void}) {
  const invalidate=useThree(state=>state.invalidate)
  useEffect(()=>{
    if(paused) return
    const timer=window.setInterval(()=>invalidate(),1000/30)
    return ()=>window.clearInterval(timer)
  },[invalidate,paused])
  const ready=useRef(false)
  const group=useRef<Group>(null)
  const signals=useRef<Group>(null)
  const time=useRef(0)
  const buffers=useMemo(()=>[[wires,colors],[glass,glassColors]].map(([p,c])=>new BufferGeometry()
    .setAttribute('position',new Float32BufferAttribute(p,3)).setAttribute('color',new Float32BufferAttribute(c,3))),[])
  useFrame(({camera},delta)=>{
    if(!ready.current){ready.current=true;onFirstFrame()}
    if(paused||!group.current||!signals.current)return
    time.current+=Math.min(delta,.045)
    const t=time.current
    group.current.rotation.set(-.12+Math.sin(t*.37)*.22,.19+Math.sin(t*.27)*.4,.055+Math.sin(t*.24)*.09)
    camera.position.x=Math.sin(t*.28)*.21
    camera.lookAt(0,0,0)
    signals.current.children.forEach((signal,i)=>{
      const route=signalRoutes[i]
      const progress=(t*.8+i*2.19)%(route.length-1)
      const step=Math.floor(progress)
      signal.position.lerpVectors(vertices[route[step]],vertices[route[step+1]],progress%1)
    })
  })
  return <group ref={group} rotation={[-.12,.19,.055]}>
    <mesh geometry={buffers[1]}><meshBasicMaterial vertexColors transparent opacity={.32} side={2} depthWrite={false}/></mesh>
    <lineSegments geometry={buffers[0]}><lineBasicMaterial vertexColors transparent opacity={.72}/></lineSegments>
    <Line points={ridge.map(i=>vertices[i])} color="#adc3ff" lineWidth={1.2} transparent opacity={.84}/>
    {vertices.map((v,i)=><mesh key={i} position={v}><sphereGeometry args={[i%6===0?.035:.016,7,7]}/><meshBasicMaterial color={i%6===0?'#f6efff':'#9ba8ed'}/></mesh>)}
    {[6,10,14,17,21,24,28].map(i=><sprite key={i} position={vertices[i]} scale={[.43,.43,1]}><spriteMaterial map={nodeLight} transparent depthWrite={false} blending={AdditiveBlending}/></sprite>)}
    <group ref={signals}>{signalRoutes.map((_,i)=><mesh key={i}><sphereGeometry args={[.034,7,7]}/><meshBasicMaterial color="#ffffff"/></mesh>)}</group>
  </group>
}
class NetworkBoundary extends Component<{children:ReactNode},{failed:boolean}> {
  state={failed:false}
  static getDerivedStateFromError(){return {failed:true}}
  render(){return this.state.failed?<Fallback/>:this.props.children}
}
export default function Network({paused,visible}:{paused:boolean;visible:boolean}) {
  const host=useRef<HTMLDivElement>(null)
  return <NetworkBoundary><div ref={host} className="network-host">
    <div className="network-preview"><Fallback/></div>
    <Canvas fallback={<Fallback/>} dpr={[1,1.4]} frameloop="demand" resize={{offsetSize:true}} camera={{position:[0,0,6.8],fov:36}} gl={{alpha:true,antialias:true,powerPreference:'low-power'}}>
      <Crystal paused={paused||!visible} onFirstFrame={()=>{if(host.current) host.current.dataset.ready='true'}}/>
    </Canvas>
  </div></NetworkBoundary>
}
