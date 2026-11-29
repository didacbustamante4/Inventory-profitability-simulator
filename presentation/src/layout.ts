export type Box = readonly [x:number,y:number,width:number,height:number]
const folded: Box = [632,520,16,3]
export const scenes: {label:string; title:string; sub?:string; boxes:Box[]; object:Box; light:number}[] = [
  {label:'Opening',title:'INVENTORY & PROFITABILITY\nSIMULATOR.',sub:'A modular, configuration-driven command-line application for stochastic inventory simulation.',boxes:[folded,folded,folded,folded],object:[203,231,874,438],light:1},
  {label:'Principles',title:'Four principles. One system.',sub:'How we translated the assignment into software that could evolve.',boxes:[[0,256,336,138],[55,449,335,145],[946,254,334,139],[889,449,391,145]],object:[319,217,644,416],light:.84},
  {label:'Architecture',title:'Five domains.\nOne integrated application.',boxes:[[0,280,350,348],[375,258,905,369],[378,643,902,43],folded],object:[635,150,655,469],light:.43},
  {label:'Design decision',title:'One baseline.\nFour simulations.',sub:'Separating computation from I/O makes the scenarios reproducible and comparable.',boxes:[[0,290,449,302],[475,265,805,376],[0,613,449,44],folded],object:[864,10,394,268],light:.48},
  {label:'Execution',title:'From request to result.',boxes:[[0,216,490,466],[513,216,767,466],[0,153,1280,46],folded],object:[902,-16,378,222],light:.29},
  {label:'Promotion experiment',title:'What changes during a promotion?',sub:'We tested whether an assumed demand increase can offset the lower unit margin.',boxes:[[0,265,426,342],[449,248,831,359],[449,625,831,49],folded],object:[885,8,395,253],light:.42},
  {label:'Results & interpretation',title:'Promotion improved operating result.',boxes:[[0,225,760,395],[780,225,500,395],[0,637,1280,54],[0,159,1280,45]],object:[937,-15,342,205],light:.27},
  {label:'Limitations',title:'What this experiment can tell us.',boxes:[[0,236,847,124],[32,369,815,124],[64,503,783,134],folded],object:[793,188,562,460],light:.56},
  {label:'Lessons learned',title:'What building this application\ntaught us.',boxes:[[0,279,354,274],[375,302,393,274],[790,236,490,359],[0,619,1280,56]],object:[849,7,438,267],light:.46},
]
