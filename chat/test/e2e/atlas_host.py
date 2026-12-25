"""Exercise the pinned Loom page with real projections and an isolated transport."""
import json, subprocess, shutil
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

root = Path(__file__).resolve().parents[2]
url = (root/'src/throughway/atlas/index.html').as_uri()
snapshots = json.loads(subprocess.check_output(['node','-e',"""
const {project}=require('./src/main/throughway/project')
const make=run=>project({run,head:'1',status:'finished',issues:[],complete:true,coverage:'complete',
 events:[{run,workspace:'loom',seq:'1',epoch:'e',kind:'file.written',observed_at:1,monotonic_ns:'1',
 producer:'test',parents:[],event_id:'file',path:run+'.txt',digest:'abc',invocation:'i'}]})
console.log(JSON.stringify(['alpha','beta'].map(make)))
"""],cwd=root))
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=shutil.which('chromium') or shutil.which('msedge') or r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe')
    page=browser.new_page()
    page.set_default_timeout(6500)
    errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.on('console',lambda m:print(m.text[:120]) if m.type=='error' else None)
    page.add_init_script("""window.throughway={select:async data=>{window.selected=data;return {ok:true,data}}}""")
    page.goto(url)
    page.wait_for_function('()=>!!window.Throughway')
    board=page.frame_locator('iframe')
    for width in (1200,390):
        page.set_viewport_size(dict(width=width,height=820))
        for s in snapshots:
            ack=page.evaluate('s=>Throughway.importCheckpoint(s)',s)
            assert ack['run']==s['run'] and ack['artifact']==1 and ack['revision']!=ack['boardRevision']
            assert page.evaluate('()=>typeof Throughway.capture')=='function'
            page.locator('[data-tw=files] button').click()
            expect(page.locator('[data-tw=selection]')).to_contain_text(s['run']+'.txt')
            assert page.evaluate('()=>selected.run')==s['run']
            for selector in ('#huntLaunch','#nearestPermute','#reset','#captureCSV'):
                expect(board.locator(selector)).to_be_visible()
            assert page.locator('iframe').bounding_box()['height']<=page.locator('footer').bounding_box()['y']+.5
            page.evaluate('s=>Throughway.importCheckpoint(s)',s)
            expect(page.locator('[data-tw=selection]')).to_contain_text(s['run']+'.txt')
        for mutation in ['s.artifact.records=[{}]','s.artifact.sources[0].run="other"']:
            assert page.evaluate('s=>{'+mutation+';try{Throughway.importCheckpoint(s);return false}catch{return true}}',snapshots[0])
            expect(page.locator('[data-tw=run]')).to_have_text('beta')
        expect(page.locator('[data-tw=traffic]')).to_contain_text('Rates unknown')
        page.locator('[data-tw=construction]').click()
        expect(board.locator('body')).not_to_have_class('artifact')
        page.locator('[data-tw=artifact]').click()
    assert not errors,errors
    browser.close()
    print('PASS projected live pair, selection, same-counter replacement, malformed/foreign isolation and viewport')
