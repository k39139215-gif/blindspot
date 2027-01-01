"""Stage two pinned MiniWoB++ tasks for an in-app browser. No browser launch."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from urllib.request import urlopen

from stage_miniwob import FILES, REV

PROTOCOL_PATH = Path(__file__).resolve().parents[1] / 'evidence/v2/extension/protocol.json'
PIN = 'c55d8c537a9999ed8bd0f85c4a123e09353cd33156d8fd917bf5da410de792ca'
PAGE = r'''<!doctype html><html lang="en"><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; connect-src 'none'">
<title>MiniWoB++ · two-task replay</title>
<style>body{font:16px system-ui;margin:32px}button,a{padding:10px}pre{white-space:pre-wrap}iframe{border:1px solid #aaa}</style>
<h1>MiniWoB++ · two-task replay</h1>
<p>128 seeds per task. Each choice runs in its own reset. Both passes must agree.</p>
<button disabled>Run both passes</button><a hidden download="miniwob-extension.json" id="download">Save raw outcomes</a>
<pre role="status">Loading local frames…</pre>
<iframe title="click-button" src="miniwob/html/miniwob/click-button.html" width="340" height="305"></iframe>
<iframe title="click-test-2" src="miniwob/html/miniwob/click-test-2.html" width="340" height="305"></iframe>
<script>
const frames=[...document.querySelectorAll('iframe')], start=document.querySelector('button');
const statusLine=document.querySelector('pre'), save=document.querySelector('#download');
window.onload=()=>{start.disabled=false; statusLine.textContent='Ready'};
function episode(frame,seed){
  const task=frame.title,w=frame.contentWindow;
  const row={task,seed,query:null,buttons:[],rewards:[],error:null};
  function reset(){
    w.Math.seedrandom(String(seed));w.core.startEpisodeReal();
    const nodes=[...w.document.querySelectorAll('#area button')];
    const buttons=nodes.map((el,i)=>{
      const match=w.document.querySelectorAll('#area button:nth-of-type('+(i+1)+')');
      if(match.length!==1||match[0]!==el||el.disabled)throw Error('Action mapping failed');
      const b={label:el.textContent};
      if(task==='click-test-2'){
        for(const key of ['left','top']){
          if(!/^\d+px$/.test(el.style[key])) throw Error('Invalid position');
          b[key]=parseInt(el.style[key],10);
        }
      }
      return b;
    });
    const query=w.core.getUtterance();
    if(!row.buttons.length){row.buttons=buttons;row.query=query}
    else if(JSON.stringify(row.buttons)!==JSON.stringify(buttons)||row.query!==query)throw Error('State drift');
    return nodes;
  }
  try{
    let nodes=reset();
    if(!nodes.length) throw Error('No candidate');
    for(let j=0;j<row.buttons.length;j++){
      if(j)nodes=reset();
      if(w.WOB_DONE_GLOBAL||w.WOB_RAW_REWARD_GLOBAL!==0)throw Error('Missing reset');
      nodes[j].click();
      if(!w.WOB_DONE_GLOBAL||![1,-1].includes(w.WOB_RAW_REWARD_GLOBAL))throw Error('Missing terminal result');
      row.rewards.push(w.WOB_RAW_REWARD_GLOBAL);
    }
  }catch(e){row.error=String(e.message)}
  return row;
}
async function hash(text){
  const digest=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(text));
  return Array.from(new Uint8Array(digest),x=>x.toString(16).padStart(2,'0')).join('');
}
start.onclick=async()=>{
  start.disabled=true;save.hidden=true;
  try{
    const runs=[],hashes=[];
    for(let i=0;i<2;i++){
      const rows=[];
      for(const frame of frames){
        statusLine.textContent='Pass '+(i+1)+' · '+frame.title;
        await new Promise(resolve=>setTimeout(resolve,1));
        for(let seed=0;seed<128;seed++)rows.push(episode(frame,seed));
      }
      runs.push(rows);hashes.push(await hash(JSON.stringify(rows)));
    }
    const record={protocol:'@@PIN@@',environment:navigator.userAgent,hashes,runs};
    const data=JSON.stringify(record)+'\n';
    if(save.href)URL.revokeObjectURL(save.href);
    save.href=URL.createObjectURL(new Blob([data],{type:'application/json'}));save.hidden=false;
    statusLine.textContent=(hashes[0]===hashes[1]?'Passes agree':'PASS MISMATCH')+'\n'+
      hashes.join('\n')+'\nFile SHA-256 '+await hash(data)+'\n'+runs.map((rows,i)=>'Pass '+(i+1)+': '+rows.length+
      ' episodes, '+rows.reduce((s,r)=>s+r.rewards.length,0)+' branches, '+rows.filter(r=>r.error).length+' errors').join('\n');
  }catch(e){statusLine.textContent='Failed · '+e.message}finally{start.disabled=false}
};
</script></html>'''


def stage(out, checkout):
    raw = PROTOCOL_PATH.read_bytes()
    if sha256(raw).hexdigest() != PIN or json.loads(raw)['revision'] != REV:
        raise ValueError('protocol pin mismatch')
    files = {name: value for name, value in FILES.items() if not name.endswith('click-color.html')}
    files.update({'miniwob/html/miniwob/' + k: v for k, v in json.loads(raw)['sha256'].items()})
    out.mkdir(parents=True, exist_ok=False)
    for name, pin in files.items():
        if checkout:
            data = (checkout / name).read_bytes()
        else:
            url = f'https://raw.githubusercontent.com/Farama-Foundation/miniwob-plusplus/{REV}/{name}'
            with urlopen(url, timeout=30) as response:
                data = response.read()
        if sha256(data).hexdigest() != pin:
            raise ValueError(f'upstream byte mismatch for {name}')
        dest = out / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        print(name, pin)
    (out / 'index.html').write_bytes(PAGE.replace('@@PIN@@', PIN).encode())
    print('Verified', len(files), 'files at', REV, 'protocol', PIN)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument('--checkout', type=Path, help='pinned upstream local checkout')
    source.add_argument('--fetch', action='store_true', help='download seven pinned public files')
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    stage(args.out, args.checkout)
