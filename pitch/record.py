"""Capture real demo states in Edge and render narrated evidence, on macOS."""
import html
import json
import subprocess as sp
import tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parent.parent
events = list(map(json.loads, (root/'network/local-round.jsonl').read_text().splitlines()))
receipt = json.loads(events[2]['receipt'])
settled = events[-1]
lines = [
    'An energy buyer must choose tomorrow’s reserve before seeing tomorrow’s demand. GridBand asks forecasters for a range, not just a number. Here is what the buyer would have seen at midnight.',
    'Now reveal the warehouse meter. On March first, the nominal eighty percent interval covered only fifty four percent of hours. A narrow forecast is not useful if real demand repeatedly falls outside it.',
    'Could a miner simply wait and copy the answer? In this recorded local round, the miner first committed a digest, then revealed its forecast. The validator signed a receipt binding the request hash and round.',
    'On the fixed test input, the miner beat persistence. The verifier reproduced the score and the reward. This is a signed local settlement, not a token transfer.',
    'Does rewarding past skill improve the feed? Across ten measurable sites, weighting beat an equal average at seven, tied at one, and lost at two. Only four site intervals excluded zero; one had suspiciously repeated readings.',
    'Our proposed first customer is an energy aggregator comparing forecast vendors. Start with an open score history. Pilot a paid day ahead feed only if it improves reserve decisions against the customer’s own baseline. Try the replay and inspect every receipt.'
]
def run(*args): sp.run(args, check=True)
def card(page, label, title, rows):
    page.set_content('<meta charset=utf-8><style>*{box-sizing:border-box}body{margin:0;background:#102e29;color:#f8f7ed;font:30px Arial;padding:60px 80px}small{color:#a2e4aa;letter-spacing:3px;font-size:20px}h1{font-size:56px;line-height:1.06;margin:45px 0}p{border-top:1px solid #51736b;padding:17px 0;margin:0;overflow-wrap:anywhere}b{color:#a2e4aa}</style><small>GRIDBAND　/　'+html.escape(label)+'</small><h1>'+html.escape(title)+'</h1>'+''.join('<p><b>'+html.escape(k)+'</b>　'+html.escape(str(v))+'</p>' for k,v in rows))
with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
    d=Path(tmp); b=pw.chromium.launch(executable_path='/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge')
    p=b.new_page(viewport={'width':1280,'height':720})
    p.goto((root/'demo/index.html').as_uri()); p.evaluate("document.body.style.zoom='0.74'")
    p.screenshot(path=str(d/'0.png')); p.locator('#reveal').click(); p.locator('#chart').scroll_into_view_if_needed()
    assert p.locator('#coverage').inner_text()=='54%'; p.screenshot(path=str(d/'1.png'))
    card(p,'SIGNED HTTP RECEIPT','A prediction with a verifiable history.',[('Round',receipt['round']),('Commit accepted at',json.loads(events[1]['receipt'])['received_at']),('Reveal accepted at',receipt['received_at']),('Reveal request SHA-256',receipt['request_sha256'])]);p.screenshot(path=str(d/'2.png'))
    card(p,'LOCAL FIXTURE','Settlement is reproducible.',[('Realized fixture load',str(settled['actual_fixture_kw'])+' kW'),('Persistence loss',settled['baseline']),('Miner loss',next(iter(settled['losses'].values()))),('Offline reward',next(iter(settled['rewards'].values())))]);p.screenshot(path=str(d/'3.png'))
    card(p,'HELD-OUT METER DATA','Does weighting beat an equal average?',[('10,439', 'paired hours · May–June 2016'),('7 better / 1 tied / 2 worse','site-level mean quantile loss'),('4 of 10','site-wise 95% intervals strictly below zero'),('Caveat','One of those four has repeated meter readings.')]);p.screenshot(path=str(d/'4.png'))
    card(p,'PROPOSED PILOT','Sell the forecast, publish the score.',[('Buyer','Energy aggregators comparing day-ahead feeds'),('Decision','Size reserve under asymmetric shortfall costs'),('Pilot gate','Beat the buyer’s baseline on forward-issued forecasts'),('Try it','changer-changer.github.io/gridband/demo/')]);p.screenshot(path=str(d/'5.png')); b.close()
    captions=[]; offset=0
    def stamp(t):
        ms=round(t*1000);return f'{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02}.{ms%1000:03}'
    for i,text in enumerate(lines):
        audio=d/f'{i}.aiff'; clip=d/f'{i}.mp4'
        run('say','-v','Samantha','-r','163','-o',str(audio),text)
        run('ffmpeg','-loglevel','error','-loop','1','-framerate','24','-i',str(d/f'{i}.png'),'-i',str(audio),'-c:v','libx264','-preset','veryfast','-tune','stillimage','-pix_fmt','yuv420p','-c:a','aac','-ar','48000','-shortest',str(clip))
        length=float(sp.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',str(clip)]))
        captions.append(f'{stamp(offset)} --> {stamp(offset+length)}\n{text}\n');offset+=length
    (root/'pitch/captions.vtt').write_text('WEBVTT\n\n'+'\n'.join(captions))
    (d/'list').write_text('\n'.join(f"file '{i}.mp4'" for i in range(len(lines))))
    run('ffmpeg','-y','-loglevel','error','-f','concat','-safe','0','-i',str(d/'list'),'-c','copy','-movflags','+faststart',str(root/'pitch/gridband.mp4'))
