"""Render the GridBand evidence pitch as animated, data-driven graphics."""
import csv, json, subprocess as sp, tempfile, math
from datetime import datetime, timedelta, timezone
from pathlib import Path
from statistics import mean
from PIL import Image, ImageDraw, ImageFont

ROOT=Path(__file__).resolve().parent.parent
OUT=ROOT/'pitch'; W,H,FPS=1280,720,24
INK='#102b26'; PAPER='#f5f3e8'; MUTED='#a4b8ad'; LIME='#c9f27b'; GREEN='#55bd8a'; ORANGE='#ff855d'; GRID='#31534a'
font='/System/Library/Fonts/Supplemental/Arial.ttf'
def ft(n,bold=False):
    p='/System/Library/Fonts/Supplemental/Arial Bold.ttf' if bold else font
    return ImageFont.truetype(p,n)
def run(*args): sp.run(args,check=True)
def base(tag, title, kicker='GRIDBAND  /  HISTORICAL REPLAY'):
    im=Image.new('RGB',(W,H),INK); d=ImageDraw.Draw(im)
    d.text((72,45),kicker,font=ft(17,True),fill=LIME); d.text((72,92),title,font=ft(48,True),fill=PAPER)
    d.line((72,160,1208,160),fill=GRID,width=2); d.text((72,670),tag,font=ft(14,True),fill=MUTED)
    return im,d
def label(d,pos,text,size=20,color=PAPER,bold=False): d.text(pos,text,font=ft(size,bold),fill=color)
def stamp(sec):
    ms=round(sec*1000);return f'{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02}.{ms%1000:03}'

# Reproduce the demo's exact lead-wise weekly residual method from bundled hourly data.
with (ROOT/'data/hourly.csv').open() as f:
    rows=list(csv.DictReader(f))
load={datetime.fromisoformat(r['hour_utc']):float(r['grid_import_kwh']) for r in rows}
START=datetime(2017,1,1,tzinfo=timezone.utc); SPLIT=datetime(2017,3,1,tzinfo=timezone.utc)
D=timedelta(days=1); HOUR=timedelta(hours=1)
offsets=[]
for lead in range(24):
    residual=[]; origin=START+7*D
    while origin<SPLIT:
        t=origin+lead*HOUR; residual.append(load[t]-load[t-7*D]); origin+=D
    residual.sort()
    offsets.append([residual[math.ceil(q*len(residual))-1] for q in (.1,.5,.9)])
actual=[]; forecast=[]
for lead in range(24):
    t=SPLIT+lead*HOUR; actual.append(load[t])
    baseval=load[t-7*D]; forecast.append([max(0,baseval+x) for x in offsets[lead]])
covered=sum(lo<=a<=hi for a,(lo,_,hi) in zip(actual,forecast))
assert covered==13, f'March 1 coverage recomputation was {covered}/24'

def chart(im,d,n):
    # Forecast band + median are always visible; measured hourly values reveal sequentially.
    x0,x1,y0,y1=110,1170,230,570; ymax=45
    X=lambda i:x0+i*(x1-x0)/23
    Y=lambda v:y1-v/ymax*(y1-y0)
    for j in range(5):
        v=j*10; yy=Y(v);d.line((x0,yy,x1,yy),fill=GRID,width=1);label(d,(53,yy-10),str(v),14,MUTED)
    for i in range(0,24,3):label(d,(X(i)-18,590),f'{i:02}:00',13,MUTED)
    upper=[(X(i),Y(v[2])) for i,v in enumerate(forecast)]
    lower=[(X(i),Y(v[0])) for i,v in reversed(list(enumerate(forecast)))]
    d.polygon(upper+lower,fill='#28523f')
    d.line([(X(i),Y(v[1])) for i,v in enumerate(forecast)],fill=GREEN,width=4)
    for i in range(n):
        a=actual[i]; lo,_,hi=forecast[i]; col=ORANGE if a<lo or a>hi else LIME
        d.line((X(i),Y(a),X(i),Y(0)),fill=col,width=2)
        d.ellipse((X(i)-5,Y(a)-5,X(i)+5,Y(a)+5),fill=col)
        if col==ORANGE:
            d.ellipse((X(i)-10,Y(a)-10,X(i)+10,Y(a)+10),outline=ORANGE,width=2)
    label(d,(72,183),'MARCH 01, 2017  ·  UTC',16,LIME,True)
    label(d,(725,183),'80% NOMINAL INTERVAL  /  q10–q90',16,MUTED,True)
    seen_covered=sum(forecast[i][0]<=actual[i]<=forecast[i][2] for i in range(n))
    seen_outside=n-seen_covered
    label(d,(72,624),f'{n:02d} / 24 HOURS REVEALED',18,PAPER,True)
    suffix=f' · {covered}/24 inside · 54.17% day coverage' if n==24 else ''
    label(d,(590,624),f'{seen_outside} outside  ·  {seen_covered} inside{suffix}',17,ORANGE if n>=24 else MUTED,True)
    label(d,(72,646),'GRID IMPORT · kWh PER HOUR',13,MUTED,True)

def card(title, eyebrow, entries, footer):
    im,d=base(footer,title,eyebrow)
    for i,(k,v) in enumerate(entries):
        y=205+i*82;d.rounded_rectangle((72,y,1208,y+64),radius=10,fill='#183a32')
        label(d,(96,y+19),k,17,MUTED,True);label(d,(500,y+14),v,22,PAPER,True)
    return im

clips=[]; cues=[]; offset=0
def save_scene(name,duration,caption,narration,draw):
    global offset
    with tempfile.TemporaryDirectory() as td:
        td=Path(td); raw=td/'frames.mp4'; audio=td/'voice.aiff'; clip=td/'scene.mp4'
        run('say','-v','Samantha','-r','170','-o',str(audio),narration)
        voice_length=float(sp.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',str(audio)]))
        frames=math.ceil(max(duration,voice_length+0.35)*FPS)
        # Render images with a frame-specific state; moving reveal cursor keeps the chart alive.
        for frame in range(frames):
            im=draw(frame,frames)
            im.save(td/f'{frame:05}.png')
        run('ffmpeg','-y','-loglevel','error','-framerate',str(FPS),'-i',str(td/'%05d.png'),'-i',str(audio),
            '-c:v','libx264','-preset','veryfast','-pix_fmt','yuv420p','-c:a','aac','-shortest','-movflags','+faststart',str(clip))
        length=float(sp.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',str(clip)]))
        target=OUT/f'{name}.mp4';run('cp',str(clip),str(target));clips.append(target)
    if name == 'scene-02':
        caption = 'Measured load appears one hour at a time. Orange rings mark hours outside the forecast range.'
    cues.append(f'{stamp(offset)} --> {stamp(offset+length)}\n{caption}\n');offset+=length

def static_scene(image):
    def draw(_f,_n): return image
    return draw

intro,di=base('DAY-AHEAD FORECAST  /  HISTORICAL, NOT LIVE','Forecast the shape. Then meet the truth.')
label(di,(72,250),'One warehouse. Twenty-four hourly predictions.',28,PAPER)
label(di,(72,310),'Reconstructed from data available before each target day.',22,MUTED)
label(di,(72,455),'A nominal 80% band is a target—not a guarantee.',25,LIME,True)
save_scene('scene-01',5,'One site. One day. Forecast first; reveal measured demand hour by hour.','An energy buyer must set reserves before tomorrow’s demand is known. This historical replay reconstructs forecasts using data available before each target day. It is not a record of forecasts issued live at the time. First, the forecast. Then, the measured outcomes.',static_scene(intro))
def reveal(frame,total):
    n=min(24,1+int(frame*24/total))
    im,d=base('MEASURED SERIES  /  EXPLANATORY GRAPHIC','March 1 · 24 hourly outcomes')
    chart(im,d,n)
    label(d,(72,205),'Forecast interval + median',14,GREEN,True)
    return im
save_scene('scene-02',10,'Hour by hour: measured load appears; orange rings mark misses. March 1: 13/24 inside (54.17%).','The green line is the forecast median; the shaded band is its nominal eighty percent range. Measured load appears one hour at a time, with running counts of misses and hits. Orange rings mark misses. This is a historical reconstruction, not a contemporaneous live forecast. On March first, thirteen of twenty-four hours landed inside: fifty-four point seventeen percent.',reveal)
monthly,d=base('FULL HOLDOUT MONTH  /  31 DAYS','A day is not the month.')
label(d,(72,220),'MARCH 01',16,LIME,True);label(d,(72,260),'13 / 24',64,PAPER,True);label(d,(72,345),'54.17% inside',23,ORANGE,True)
d.line((620,210,620,535),fill=GRID,width=2)
label(d,(690,220),'MARCH 2017',16,LIME,True);label(d,(690,260),'471 / 744',64,PAPER,True);label(d,(690,345),'63.31% inside',23,LIME,True)
label(d,(72,470),'Nominal target: 80% coverage',22,MUTED)
label(d,(72,515),'The full-month result uses all 744 hourly measurements.',19,PAPER)
save_scene('scene-03',6,'March 1: 13/24 (54.17%). Full March: 471/744 (63.31%). Nominal target: 80%.','Keep the denominators distinct. March first: thirteen of twenty-four, or fifty-four point seventeen percent. Across all thirty-one days: four hundred seventy-one of seven hundred forty-four, or sixty-three point thirty-one percent. Both are below the eighty percent nominal target.',static_scene(monthly))

# Signed local fixture, read from actual recorded transcript.
events=[json.loads(x) for x in (ROOT/'network/local-round.jsonl').read_text().splitlines()]
receipt=json.loads(events[2]['receipt']); settled=events[-1]
fixture=card('A verifiable round, not a token transfer','SIGNED LOCAL FIXTURE',[
 ('Round',str(receipt.get('round'))),('Reveal request SHA-256',receipt.get('request_sha256','')[:46]+'…'),
 ('Realized fixture load',str(settled['actual_fixture_kw'])+' kW'),
 ('Persistence → miner loss',f"{settled['baseline']} → {next(iter(settled['losses'].values()))}"),
 ('Offline reward',str(next(iter(settled['rewards'].values()))))
], 'COMMIT  →  REVEAL  →  VALIDATE  →  SETTLE')
save_scene('scene-04',7,'A local signed receipt binds the request and round; settlement is reproducible offline.','Could a miner wait and copy the answer? In this local round, it commits a digest before revealing its forecast. A signed validator receipt binds the request hash and round. The verifier reproduces score and reward. This is local settlement, not a token transfer.',static_scene(fixture))

buyer,d=base('PROPOSED PILOT  /  NOT A DEPLOYED PRODUCT','Sell a forecast. Prove it helps.')
for i,(k,v) in enumerate([('BUYER','Energy aggregators comparing forecast vendors'),('DECISION','Size reserve under asymmetric shortfall costs'),('PILOT GATE','Beat the buyer’s own baseline on forward-issued forecasts'),('NEXT','Open score history → gated day-ahead feed')]):
    y=205+i*86;d.rounded_rectangle((72,y,1208,y+66),radius=9,fill='#183a32');label(d,(96,y+20),k,15,LIME,True);label(d,(330,y+17),v,20,PAPER)
save_scene('scene-05',6,'Proposed pilot: start with open scores; sell only if forecasts beat the buyer baseline.','The proposed first buyer is an energy aggregator comparing forecast vendors. Start with an open score history. Pilot a paid day-ahead feed only if forward-issued forecasts improve decisions against the customer’s own baseline. Inspect the replay and signed fixture before trusting the claim.',static_scene(buyer))

# Concatenate with re-encode for robust portable playback.
with tempfile.TemporaryDirectory() as td:
    listing=Path(td)/'list.txt'; listing.write_text(''.join(f"file '{p}'\n" for p in clips))
    run('ffmpeg','-y','-loglevel','error','-f','concat','-safe','0','-i',str(listing),'-c:v','libx264','-preset','medium','-pix_fmt','yuv420p','-c:a','aac','-ar','48000','-movflags','+faststart',str(OUT/'gridband.mp4'))
for p in clips:
    p.unlink()
(OUT/'captions.vtt').write_text('WEBVTT\n\n'+'\n'.join(cues))
print(f'Recomputed March 1 weekly-baseline coverage: {covered}/24; full-month: 471/744. Wrote {OUT}/gridband.mp4 and captions.vtt')
