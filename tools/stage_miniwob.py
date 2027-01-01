"""Stage the upstream click-color task for a local outcome check. No browser launch."""
import argparse
import hashlib
from pathlib import Path
from urllib.request import urlopen

REV = '9817e4c9618092f2db8962e13690ed718d3f4db8'
FILES = {
    'LICENSE': 'fd6529fb8f648d4130fd969e3d7fc740c9992a0bd94a1998f52555a873311511',
    'miniwob/html/miniwob/click-color.html': '1a272583b674874291320183f9a62137d26caae489cfcb88edd9d7286ab0f066',
    'miniwob/html/core/core.css': '795f8e686125b71e89a21ffe9e03406c6498f1e135175ba63321f3051a720042',
    'miniwob/html/core/core.js': 'db8f489ab947a3194b99e718bce5e59ea9aaf0a3c35410d8c9c79e56e6123d14',
    'miniwob/html/core/d3.v3.min.js': '8ca4da6691fb142cd76283014e887e7c3e61e3b63eff9ebb08eeb5c51d56aafb',
    'miniwob/html/common/ui_utils.js': '65301ee11f483df7e9114f3fac2e2938e8b56933fecbed36bce310e2d8d90368',
}
PAGE = r'''<!doctype html><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; connect-src 'none'">
<title>MiniWoB++ · click-color · exhaustive branch check</title>
<button disabled>Run all 128 branches</button>
<pre>Loading the local task…</pre>
<iframe title="Original task" src="miniwob/html/miniwob/click-color.html" width="330" height="300"></iframe>
<script>
const frame=document.querySelector('iframe'), run=document.querySelector('button'), out=document.querySelector('pre');
frame.onload=()=>{run.disabled=false;out.textContent='Ready'};
run.onclick=async()=>{
  try {
    const w=frame.contentWindow, rows=[];
    for(let seed=0;seed<32;seed++) {
      let state=null, rewards=[];
      for(let i=0;i<4;i++) {
        w.Math.seedrandom(String(seed)); w.core.startEpisodeReal();
        const boxes=[...w.document.querySelectorAll('#area .color')];
        const colors=boxes.map(b=>b.getAttribute('data-color'));
        const utterance=w.core.getUtterance(), match=/^Click on the ([a-z]+) colored box\.$/.exec(utterance);
        if(!match || boxes.length!==4 || boxes.some((b,j)=>b.style.backgroundColor!==colors[j] || b.textContent!==''))
          throw Error('Unexpected action or query at '+seed);
        const snapshot=[seed,match[1],...colors].join(' ');
        if(i && state!==snapshot) throw Error('State drift at '+seed);
        state=snapshot; boxes[i].click();
        if(!w.WOB_DONE_GLOBAL || ![1,-1].includes(w.WOB_RAW_REWARD_GLOBAL)) throw Error('Missing terminal outcome');
        rewards.push(w.WOB_RAW_REWARD_GLOBAL);
      }
      rows.push(state+' '+rewards.join(' '));
    }
    const data=rows.join('\n')+'\n';
    const hash=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(data));
    out.textContent=data+'SHA-256 '+Array.from(new Uint8Array(hash),x=>x.toString(16).padStart(2,'0')).join('');
  }catch(e){out.textContent='Failed: '+e.message}
};
</script>'''


def stage(out, checkout=None):
    out.mkdir(exist_ok=False, parents=True)
    for name, expected in FILES.items():
        if checkout:
            data = (checkout / name).read_bytes()
        else:
            with urlopen(f'https://raw.githubusercontent.com/Farama-Foundation/miniwob-plusplus/{REV}/{name}',
                         timeout=30) as response:
                data = response.read()
        if hashlib.sha256(data).hexdigest() != expected:
            raise ValueError(f'Check pinned source bytes for {name}')
        path = out / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    (out / 'index.html').write_bytes(PAGE.encode())
    print(f'Verified {len(FILES)} source files at {REV}. Serve {out} on loopback.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    options = parser.add_mutually_exclusive_group(required=True)
    options.add_argument('--checkout', type=Path, help='read an existing pristine LF source tree')
    options.add_argument('--fetch', action='store_true', help='download only the six pinned public files')
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    stage(args.out, args.checkout)

