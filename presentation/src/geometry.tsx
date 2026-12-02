// Irregular cross-sections describe a folded, tapering truss. Each station
// twists independently, leaving open bays between the translucent facets.
const stations = [
  {x:-2.72,y:-.16,z:.02,r:.09,twist:.3},
  {x:-2.03,y:.18,z:-.04,r:.63,twist:.56},
  {x:-1.18,y:.42,z:-.14,r:1.01,twist:.95},
  {x:-.19,y:.15,z:.07,r:1.28,twist:1.44},
  {x:.78,y:-.26,z:.13,r:1.02,twist:1.92},
  {x:1.73,y:-.17,z:.07,r:.73,twist:2.34},
  {x:2.62,y:.25,z:-.06,r:.12,twist:2.9},
]
const sides=5
export const coordinates = stations.flatMap(({x,y,z,r,twist},i)=>Array.from({length:sides},(_,j)=>{
  const angle=j*Math.PI*2/sides+twist
  return [x+Math.sin(j*2.4+i)*r*.27,y+Math.cos(angle)*r,z+Math.sin(angle)*r*.9]
}))
const bays = stations.slice(1).flatMap((_,i)=>Array.from({length:sides},(_,j)=>{
  const a=i*sides+j, b=i*sides+(j+1)%sides, c=a+sides, d=b+sides
  return [[a,b,c],[b,d,c]]
}).flat())
export const faces = [...bays,[3,12,19],[6,15,23],[10,17,27],[9,18,26],[14,20,31],[11,21,29],[7,16,25],[4,13,22]]
export const facets = bays.filter((_,i)=>[3,6,10,14,19,23,25,31,34,39,45,49,54,58].includes(i))
export function Fallback() {
  const p = (i:number) => [300+coordinates[i][0]*94+coordinates[i][2]*24,170-coordinates[i][1]*102+coordinates[i][2]*28]
  return <svg viewBox="0 0 600 340" aria-hidden="true">
    <defs><linearGradient id="fallback-crystal" x2="1" y2="1"><stop stopColor="#8eaeff"/><stop offset="1" stopColor="#d295ff"/></linearGradient></defs>
    {facets.map((face,i)=><polygon key={i} points={face.map(p).join(' ')} fill="url(#fallback-crystal)" fillOpacity={.12+(i%3)*.045}/>)}
    {faces.map((face,i)=><polygon key={i} points={face.map(p).join(' ')} fill="none" stroke="url(#fallback-crystal)" strokeOpacity={i>45?.29:.56} strokeWidth=".85"/>)}
    {coordinates.map((_,i)=><circle key={i} cx={p(i)[0]} cy={p(i)[1]} r={i%6===0?3:1.5} fill="#e3ddff"/>)}
  </svg>
}
