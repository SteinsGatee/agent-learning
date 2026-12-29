// Original SVG artwork. Drawing coordinates are independent of learner input.
const iconPaths={
 tools:'M7 17 17 7M8 3H5a2 2 0 0 0-2 2v3m13-5h3a2 2 0 0 1 2 2v3M8 21H5a2 2 0 0 1-2-2v-3m18 0v3a2 2 0 0 1-2 2h-3M10 7h7v7',
 rag:'M16 10a6 6 0 1 1-12 0 6 6 0 1 1 12 0Zm-2 5 6 6M7 8h6m-6 4h4',
 context:'m3 7 9-4 9 4-9 4ZM3 12l9 4 9-4M3 17l9 4 9-4',
 gate:'M12 2 4 6v6q0 6 8 10 8-4 8-10V6zM8 12l3 3 5-6',
 parallel:'M4 4h5v5H4zM4 15h5v5H4zm11-6h5v5h-5zM9 6.5h2q1 0 1 1v9q0 1-1 1H9m3-6h3',
 goal:'M3 4v16h18M6 15l4-6 4 3 6-8M15 4h5v5',
 guide:'M12 6Q7 3 2 5v14q5-2 10 1 5-3 10-1V5q-5-2-10 1Zm0 0v14',
 export:'M12 3v11m-4-4 4 4 4-4M4 15v5h16v-5',
 upload:'M12 15V4m-4 4 4-4 4 4M4 15v5h16v-5',
 replay:'M4 10a8.3 8.3 0 1 1 .5 6M4 4v6h6m2-3v5l3 2',
 arrow:'M4 12h16m-6-6 6 6-6 6',previous:'M20 12H4m6-6-6 6 6 6',
 check:'m4 12 5 5L20 6', close:'m6 6 12 12M6 18 18 6', compare:'M4 4h16v16H4zm8 0v16m-4-9v4m8-7v7',
 play:'M6 4v16l14-8z',code:'M7 6 2 12l5 6m10-12 5 6-5 6M14 4l-4 16',
 bolt:'m13 2-10 12h8l-1 8 10-12h-8Z',reset:'M4 9a8 8 0 1 1 .2 7M4 3v6h6',
 open:'M7 17 18 6M8 6h10v10',nav:'M4 6h16M4 12h16M4 18h16',
}
export const icon=name=>'<svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><path d="'+iconPaths[name]+'"/></svg>'
export const logo='<svg class="logo" viewBox="0 0 54 52" aria-hidden="true"><path fill="#174b45" d="m27 1 24 13v25L27 51 3 39V14Z"/><path fill="#f8975a" d="m27 5 19 10-19 10L8 15Z"/><path fill="#eff1d7" d="m8 20 16 8v16L8 36zm38 0v16l-16 8V28Z"/><path d="M14 27v6m25-6v6" stroke="#174b45" stroke-width="3.3"/></svg>'

const cream='#fff2cd', moss='#74c9ad', ink='#103834', deep='#245c52', coral='#ff9862', gold='#ffd078'
const path=(d,fill='none',stroke=ink,w=2.2)=>'<path d="'+d+'" fill="'+fill+'" stroke="'+stroke+'" stroke-width="'+w+'"/>'
const dot=(cx,cy,r,fill,stroke=ink)=>'<circle cx="'+cx+'" cy="'+cy+'" r="'+r+'" fill="'+fill+'" stroke="'+stroke+'" stroke-width="2"/>'
const box=(x,y,w,h,r,c,s=ink)=>'<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" rx="'+r+'" fill="'+c+'" stroke="'+s+'" stroke-width="2.2"/>'
const scale=(x,y,k,content)=>'<g transform="translate('+x+' '+y+') scale('+k+')">'+content+'</g>'
function gear(x,y,r,col){
  return scale(x,y,r/20,Array.from({length:8},(_,i)=>'<g transform="rotate('+i*45+')">'+box(-4,-21,8,12,2,col)+'</g>').join('')+dot(0,0,16,col)+dot(0,0,7,deep))
}
function frame(body) {
  return '<svg viewBox="0 0 180 136" aria-hidden="true" stroke-linecap="round" stroke-linejoin="round" class="illustration">'+
    '<ellipse cx="88" cy="120" rx="59" ry="6" fill="#002e2b" opacity=".42"/>'+
    path('M18 120h144m-118 6h13m66 0h19','none','#83ab9699',1)+body+'</svg>'
}

export function robot() {
  const arm = box(24,74,16,27,8,moss)+dot(32,77,7,gold)+dot(32,99,8,cream)+
    path('M32 99l-3 8m3-8 6 7','none',ink,2)
  return frame(
    path('M47 42 32 29v-5M116 34V20l13-5','none',moss,3)+
    dot(31,23,4,coral)+dot(130,14,5,coral)+
    path('M60 91 55 110 67 111 76 95M100 94l7 18h16l-6-22',moss)+
    box(45,107,28,11,4,cream)+box(103,107,30,11,4,cream)+
    box(42,61,90,40,13,deep)+box(49,57,76,43,11,cream)+
    arm+path('M136 81q14-3 18-17','none',ink,13)+path('M136 81q14-3 18-17','none',moss,8)+dot(132,79,8,gold)+
    path('m148 65-4-10 8-6 1 9 6 1 4-8 4 9-8 8z',cream)+
    box(60,74,31,16,3,ink)+path('M65 83h4l2-5 4 9 3-5h8','none',moss,1.8)+
    dot(108,82,7,coral)+dot(108,82,2,cream)+
    box(34,39,108,25,6,moss)+
    '<g class="visor">'+box(42,24,93,49,14,deep)+box(42,21,89,48,13,cream)+
    box(51,30,71,30,12,ink)+
    path('M57 44q3-10 12-10h28','none','#4b7970',2)+
    '<g class="eyes">'+box(66,38,6,14,3,gold,gold)+box(101,38,6,14,3,gold,gold)+'</g>'+
    path('M82 49q5 4 10 0','none',cream,2)+
    path('M55 64h12m38 0h13','none',coral,2.5)+'</g>'+
    path('m149 29 6-8m0 15 10-1m-22-14v-8','none',gold,2))
}

function cabinet(){
  const drawers=Array.from({length:3},(_,i)=>{
    const y=47+22*i
    return box(38,y,72,19,2,i===1?gold:cream)+box(62,y+4,24,8,1,'#fcf6dc')+
      path('M44 '+(y+7)+'h8m34 4h16','none',ink,1.2)
  }).join('')
  return frame(path('M29 108V38l24-17h86l1 71-24 19Z',moss)+
    path('m115 38 24-17v72l-24 19Z',deep)+
    path('m30 38 25-18h85l-25 18Z',cream)+
    box(29,38,87,75,3,moss)+drawers+
    '<g class="lens">'+path('m136 84 20 26','none',ink,14)+path('m136 84 20 26','none',coral,9)+
    dot(120,70,25,cream)+dot(120,70,19,moss)+
    path('m111 70 6 6 12-14','none',ink,4)+path('M106 65q4-10 15-9','none',cream,2.5)+'</g>'+
    path('M18 49v11m-5-5h10m123-29 8-7m-6 16 13-3','none',gold,2))
}

function parcel(){
  return frame(path('m34 62 54-22 56 22v41l-56 16-54-18Z',gold)+
    path('m87 79 57-17v41l-57 16Z',coral)+
    path('m34 62 54-24 56 24-57 17Z',ink)+
    path('m34 62-11-15 54-23 11 14Zm54-24 13-15 55 21-12 18Z',cream)+
    box(66,22,44,45,7,moss)+path('m83 29-4 11 10 3-3 13 13-18-10-2 3-7Z',cream)+
    path('m34 62-13 16 55 18 11-17Zm53 17 12 15 56-16-11-16Z',cream)+
    box(44,91,24,11,1,cream)+path('M49 94v5m4-5v5m3-5v5m5-5v5','none',ink,1.5)+
    path('M117 94v10m8-13v10m-10-5 2-4 3 3m2-3 3-4 3 3','none',ink,2)+
    path('M52 16v11m-5-5h10m76-10 5 10m5-3-7 8','none',gold,2))
}

function printer(passed){
  return frame(box(33,59,115,54,8,moss)+path('m33 68 17-23h79l19 23Z',deep)+
    box(45,52,90,7,3,ink)+
    path('M57 56 54 16l7 5 6-5 7 5 7-5 7 5 6-5 6 5 6-5 6 5 7-5 6 40Z',cream)+
    path('M65 30h45m-44 8h38m-37 7h20','none',ink,2)+
    box(45,73,89,30,4,ink)+
    path('M52 83h10m-10 7h26m-26 5h19','none',moss,2.5)+
    dot(114,89,7,gold)+dot(124,64,3,cream)+
    dot(139,43,21,passed?moss:coral)+
    path(passed?'m129 43 7 7 13-15':'M139 32v12m0 8v1','none',ink,4)+
    path('M18 51h10m-7-12 11 4m-4-16 9 8','none',gold,2))
}

export function shield(){
  return frame(path('M87 13 34 34v33q0 29 53 52 53-23 53-52V34Z',deep)+
    path('M87 12 39 31v33q0 29 48 49 48-20 48-49V31Z',cream)+
    path('M87 23 50 39v23q0 24 37 40 37-16 37-40V39Z',moss)+
    path('M87 23v79q37-16 37-40V39Z','#56b3a0')+
    path('M74 59V49a13 13 0 0 1 26 0v10','none',ink,7)+box(66,54,42,30,6,gold)+dot(87,65,4,ink)+path('M87 65v10','none',ink,4)+
    gear(137,90,19,coral)+path('M26 73v14m-6-7h12m103-65 8-8m-1 16 12-5','none',gold,2))
}
export const picture=(key,passed)=>({bot:robot,cabinet,box:parcel,printer,shield}[key])(passed)
