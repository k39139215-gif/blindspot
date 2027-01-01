"""Run Playwright's installed serializer inside the owned local fixture page.

Nothing launches, connects to, or drives a browser. The in-app browser hosts the
component page. No user-provided markup or external document is accepted here.
"""
from __future__ import annotations

import json
from pathlib import Path

from .integrations import PW, PW_BUNDLE, _playwright_pin, _save, _sha, _targets


PAGE = '''<!doctype html><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; frame-src 'self' about:; script-src 'self'; style-src 'unsafe-inline'; base-uri 'none'">
<title>Blindspot · Playwright ARIA component</title>
<h1>ARIA snapshots of owned fixtures</h1>
<button id="start">Capture 124 documents twice</button>
<a id="save" hidden download="blindspot-aria-recording.json">Save recording</a>
<pre id="progress">Ready</pre>
<iframe title="Development fixture" width="800" height="400"></iframe>
<script src="cases.js"></script><script src="recorder.js"></script>'''

# Use the very same source literal exported by the installed core package.
# The staging loader removes itself before the unmodified document is read.
COMPONENT = '''document.currentScript.remove();
const module = {};
@@SOURCE@@
const api = new (module.exports.InjectedScript())(window, {
    isUnderTest:false, sdkLanguage:'python', frameSeq:1, testIdAttributeName:'data-testid',
    stableRafCount:1, browserName:'chromium', shouldPrependErrorPrefix:false,
    isUtilityWorld:false, customEngines:[]
});
window.fixtureSnapshot=()=>api.ariaSnapshot(document.documentElement,{mode:'default',boxes:false});
'''

RECORDER = r'''const frame=document.querySelector('iframe'), start=document.querySelector('#start');
const statusLine=document.querySelector('#progress'), save=document.querySelector('#save');
async function observe(html){
  const loaded=new Promise(resolve=>frame.onload=resolve);
  frame.srcdoc=html.replace('</body>','<script src="component.js"></script></body>');
  await loaded;
  const root=frame.contentDocument.documentElement;
  const expected=new DOMParser().parseFromString(html,'text/html').documentElement;
  if(!root.isEqualNode(expected))throw Error('Document changed before capture');
  const targets=Array.from(root.querySelectorAll('button,a,input'),e=>e.id);
  const yaml=frame.contentWindow.fixtureSnapshot();
  if(!root.isEqualNode(expected))throw Error('Document changed after capture');
  const bytes=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(html));
  const digest=Array.from(new Uint8Array(bytes),x=>x.toString(16).padStart(2,'0')).join('');
  return {targets,yaml,digest};
}
start.onclick=async()=>{
  start.disabled=true;save.hidden=true;const runs=[];
  try{
    for(let r=0;r<2;r++){
      const records=[];
      for(const html of documents){
        statusLine.textContent='Pass '+(r+1)+' · '+records.length+' of '+documents.length;
        records.push(await observe(html));
      }
      runs.push(records);
    }
    if(JSON.stringify(runs[0])!==JSON.stringify(runs[1]))throw Error('Repeated runs differ');
    const data={bundle:bundle,runs,environment:navigator.userAgent};
    save.href=URL.createObjectURL(new Blob([JSON.stringify(data)],{type:'application/json'}));save.hidden=false;
    statusLine.textContent='124/124 · both runs agree. First two snapshots:\n'+runs[0].slice(0,2).map(x=>x.yaml).join('\n\n');
  }catch(err){statusLine.textContent+=' · '+err.message}finally{start.disabled=false}
};'''


def stage(rows, out):
    _playwright_pin()
    import playwright
    root = Path(playwright.__file__).parent / 'driver/package'
    raw = (root / 'lib/coreBundle.js').read_bytes()
    if (_sha(raw) != PW_BUNDLE or json.loads((root / 'package.json').read_bytes())['version'] != PW):
        raise ValueError('installed Playwright core bundle does not match recording pin')
    line, = [s for s in raw.decode().splitlines() if s.startswith('    source4 = ')]
    literal = line.strip().removeprefix('source4 = ').removesuffix(';')
    # The bundle stores its module as one JS string. Resolve it at build time,
    # without evaluating any JS or invoking a driver.
    import ast
    source = ast.literal_eval(literal)
    if 'ariaSnapshot(node, options)' not in source or 'module.exports' not in source:
        raise ValueError('missing ARIA serializer')
    out.mkdir(parents=True, exist_ok=False)
    docs = [r['input']['observation'] for r in rows]
    files = {'index.html': PAGE, 'component.js': COMPONENT.replace('@@SOURCE@@', source),
             'cases.js': f'const bundle="{PW_BUNDLE}", documents={json.dumps(docs)};',
             'recorder.js': RECORDER}
    for name, text in files.items():
        (out / name).write_bytes(text.encode())
    return {'status': 'STAGED', 'rows': len(rows), 'serve_on_loopback': str(out), 'bundle': PW_BUNDLE}


def ingest(rows, recording, out):
    raw = recording.read_bytes()
    data = json.loads(raw)
    if not isinstance(data, dict) or data.get('bundle') != PW_BUNDLE or not isinstance(data.get('environment'), str):
        raise ValueError('unexpected component recording')
    runs = data.get('runs')
    if (not isinstance(runs, list) or len(runs) != 2 or not isinstance(runs[0], list)
            or len(runs[0]) != len(rows) or runs[0] != runs[1]):
        raise ValueError('expected two equal, complete snapshots per fixture')
    for result, row in zip(runs[0], rows):
        if (not isinstance(result, dict) or result.get('digest') != _sha(row['input']['observation'].encode())
                or result.get('targets') != [el.get('id') for el in _targets(row)]):
            raise ValueError('changed document identity or action order')
    return _save('playwright-component', rows, [r.get('yaml') for r in runs[0]], out,
                 {'recording_sha256': _sha(raw), 'environment': data['environment'], 'runs': 2,
                  'repeat_identical': True, 'boxes': False, 'mode': 'default', 'document_checks_per_row': 2,
                  'locator_api': False, 'viewport': [800, 400], 'recorder_sha256': _sha(RECORDER.encode())})

