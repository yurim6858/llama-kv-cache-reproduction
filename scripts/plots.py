"""Generate the README figures from the published CSV files with Pillow."""
import csv
import os
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

root = Path(__file__).resolve().parents[1]
dest = root / 'docs/figures'
dest.mkdir(parents=True, exist_ok=True)
font_path = os.getenv('KV_FONT', '/System/Library/Fonts/AppleSDGothicNeo.ttc')
navy, blue, green, red = '#162F47', '#3459B4', '#007961', '#AF4728'
grey, grid = '#52677B', '#DCE5EC'

def data(file):
    with (root/'results'/file).open(encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))

def text(x, y, label, size=22, color=navy, anchor='lm', bold=False):
    index = 4 if bold and 'AppleSDGothicNeo' in font_path else 0
    font = ImageFont.truetype(font_path, size, index=index)
    draw.text((x,y), label, font=font, fill=color, anchor=anchor)

def chart(tag, title, sub):
    global img, draw
    img = Image.new('RGB', (1320,680), 'white')
    draw = ImageDraw.Draw(img)
    text(54,45,tag,21,green,bold=True)
    text(54,100,title,39,bold=True)
    text(54,154,sub,24,grey)

def axis(low, high, ticks):
    y = lambda n: 562-(n-low)*328/(high-low)
    for t in ticks:
        draw.line((127,y(t),1243,y(t)),grid,2)
        text(108,y(t),f'{t:,}',21,grey,'rm')
    return y

def line(points,color,dy):
    draw.line(points, color, 5)
    for x,y in points:
        draw.ellipse((x-9,y-9,x+9,y+9),color,'white',2)

def legend(x, label, color):
    draw.rectangle((x,193,x+14,207),color)
    text(x+24,200,label,22,color,bold=True)

def save(name, caption):
    text(54,648,caption,21,grey)
    img.save(dest/(name+'.png'))

med = {x['condition']: x for x in data('medians.csv')}
chart('02   /   CPU KV CACHE', '최대 길이만 늘려도 기존 방식의 초기 점유량은 커진다',
      '32토큰 생성 · KV 할당 시점의 RAM 추정치 (MiB) · 조건별 5회 중앙값')
legend(130,'기존 방식',blue)
legend(340,'요구 페이징',green)
y=axis(0,1100,range(0,1001,250))
for i,n in enumerate([2048,4096,8192,16384,32768]):
    x=240+220*i
    text(x,598,f'{n:,}',23,navy,'mm')
    for v,dx,col in [('baseline',-44,blue),('vattn',44,green)]:
        a=float(med[f'02-{v}-{n}']['kv_est_alloc'])
        draw.rectangle((x+dx-34,y(a),x+dx+34,y(0)),col)
        text(x+dx,y(a)-18,f'{a:,.1f}',21,col,'mm',True)
save('context','가로축은 설정한 최대 토큰 수다. 각 방식의 256토큰 기준 점유량을 차감했다.')

chart('S1   /   LONG INPUT', '같은 길이의 입력에서 약 205 MiB 차이가 났다',
      '요구 페이징 적용 · 최대 RssAnon (MiB) · 설정 길이 131,072 · 메모리 한도 1,538 MiB')
legend(130,'팀 보고서',blue)
legend(340,'재현 실험',green)
legend(550,'처리 도중 종료',red)
ref=data('s1-reference.csv')
mine={int(float(r['prompt_tokens'])):float(r['peak']) for r in data('measurements.csv')
      if r['test']=='S1' and r['variant']=='vattn' and r['status']=='OK'}
y=axis(950,1600,[1000,1100,1200,1300,1400,1500])
x=lambda n:205+(n-3690)*950/10810
for col,series in [(blue,{int(r['prompt_tokens']):float(r['peak_anon_mib']) for r in ref if r['status']=='OK'}),(green,mine)]:
    line([(x(n),y(a)) for n,a in sorted(series.items())],col,0)
    for n,a in series.items():
        text(x(n),y(a)+(-24 if col==blue else 24),f'{a:,.1f}',23,col,'mm',True)
for r in ref:
    n=int(r['prompt_tokens'])
    a=float(r['peak_anon_mib'])
    text(x(n),598,f'{n:,}',23,navy,'mm')
    if r['status']=='OK':
        text(x(n),y((a+mine[n])/2),f'{a-mine[n]:.1f} 차이',20,grey,'mm')
    else:
        for sign in [-1,1]:
            draw.line((x(n)-9,y(a)-9*sign,x(n)+9,y(a)+9*sign),red,5)
        text(x(n),y(a)-26,'1,534 · OOM',22,red,'mm',True)
save('s1','가로축은 입력 토큰 수다. 팀의 약 14,500토큰 지점은 중단 직전 관측값으로, 완료 시점의 값과 구분했다.')
