// Generate an original jointed dummy once. Normal builds only read the PNG layers.
const fs = require('node:fs')
const path = require('node:path')
const {createCanvas, loadImage} = require('@napi-rs/canvas')
const [, , mode, src, dest] = process.argv
const layout = JSON.parse(fs.readFileSync(path.join(src, 'layout.json')))
const names = [...new Set(Object.values(layout).flatMap(t => Object.values(t).flat().map(v => v.sprite)))].sort()
const partFile = name => path.join(src,'art','parts',name+'.png')
const spec = name => name.startsWith('head_') || name.startsWith('hat_') ? 384 : 192

function dummy(name, w, h=w) {
  const canvas=createCanvas(w,h), c=canvas.getContext('2d')
  const ink='#202431', teal='#62c5bb', light='#def4de', orange='#f8b35e'
  c.scale(w/100,h/100)
  c.lineJoin='round'
  function box(x,y,width,height,r,col) {
    c.beginPath(); c.roundRect(x,y,width,height,r)
    c.fillStyle=col; c.fill(); c.lineWidth=3; c.strokeStyle=ink; c.stroke()
  }
  const back=name.endsWith('back'), side=name.endsWith('side')
  if (/^(head|hat)_/.test(name)) {
    box(3,4,94,92,26,teal)
    box(10,19,80,64,18,ink)
    if (back) {
      for(let y=32;y<=63;y+=14) box(28,y,44,6,3,teal)
    } else {
      for (const x of side?[71]:[32,68]) box(x-6,34,12,28,6,light)
      box(side?70:45,68,10,3,1,orange)
    }
    box(side?13:42,8,16,4,2,orange)
  } else if (name.startsWith('body_')) {
    box(3,3,94,94,13,teal); box(4,70,92,17,4,ink)
    box(28,17,44,39,5,back?ink:light); box(43,26,14,19,4,orange)
  } else if (name.startsWith('foot_')) {
    box(4,9,92,86,18,ink); box(7,51,86,36,10,orange)
  } else if (name==='hand' || name==='grip') {
    box(3,3,94,94,33,orange)
  } else {
    box(4,3,92,94,16,name==='arm_lower'?teal:ink)
    box(5,65,90,15,5,orange)
  }
  return canvas
}

async function main() {
  if (mode === 'init') {
    for (const name of names) fs.writeFileSync(partFile(name),dummy(name,spec(name)).toBuffer('image/png'),{flag:'wx'})
    for (const [name,[w,h]] of Object.entries(JSON.parse(fs.readFileSync(path.join(src,'ui.json'))))) {
      const out=createCanvas(w,h),ctx=out.getContext('2d')
      if(h>w) ctx.drawImage(dummy('body_front',256),w*.24,h*.48,w*.52,w*.64)
      ctx.drawImage(dummy('head_front',w),0,0)
      if(name==='silhouette') {
        ctx.globalCompositeOperation='source-in'; ctx.fillStyle='#202431';ctx.fillRect(0,0,w,h)
      }
      fs.writeFileSync(path.join(src,'art/ui',name+'.png'),out.toBuffer('image/png'),{flag:'wx'})
    }
    return
  }
  if(mode!=='build') throw Error('Expected init or build')
  const canvas=createCanvas(2048,2048),ctx=canvas.getContext('2d'),map={}
  const page=createCanvas(960,74+Math.ceil(names.length/4)*206)
  const sheet=page.getContext('2d')
  sheet.fillStyle='#172636';sheet.fillRect(0,0,page.width,page.height)
  sheet.fillStyle='#a5e2d3';sheet.font='bold 21px Arial'
  sheet.fillText(path.basename(src).toUpperCase()+'   /   SPRITE INDEX',24,43)
  sheet.textAlign='center'
  let x=12,y=12,row=0
  for(const [index,name] of names.entries()) {
    const tile=await loadImage(partFile(name)), w=spec(name)
    if(tile.width!==w || tile.height!==w) throw Error(name+' expected '+w+' square')
    const cx=120+index%4*240,cy=66+Math.floor(index/4)*206
    sheet.fillStyle='#2b4052';sheet.fillRect(cx-110,cy,220,190)
    sheet.drawImage(tile,cx-64,cy+7,128,128)
    sheet.fillStyle='#f3f7f8';sheet.font='bold 16px Arial';sheet.fillText(name+'.png',cx,cy+156)
    sheet.fillStyle='#a5e2d3';sheet.font='14px Arial';sheet.fillText(w+' × '+w,cx,cy+178)
    if(x+w>2036){x=12;y+=row+24;row=0}
    if(y+w>2036) throw Error('Atlas overflow at '+name)
    ctx.drawImage(tile,x,y)
    map[name]=[x,y,w,w,0,0,w,w]
    x+=w+24;row=Math.max(row,w)
  }
  fs.writeFileSync(path.join(dest,'atlas.png'),canvas.toBuffer('image/png'))
  fs.writeFileSync(path.join(dest,'parts.png'),page.toBuffer('image/png'))
  fs.writeFileSync(path.join(dest,'atlas.json'),JSON.stringify(map,null,2))
}
main().catch(e=>{console.error(e);process.exitCode=1})
