"""Aggregate actual measurements and draw reproducible vector charts (reportlab)."""
from pathlib import Path
import csv,json,statistics as st
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.graphics.shapes import Drawing,Line,Rect,String,Polygon
from reportlab.graphics import renderPDF
ROOT=Path(__file__).resolve().parent
FIG=ROOT/'figures';FIG.mkdir(exist_ok=True)
font=Path('C:/Windows/Fonts/arial.ttf')
if not font.exists(): font=Path('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf')
pdfmetrics.registerFont(TTFont('Plot',str(font)))
from reportlab.lib.colors import HexColor
COLORS=['#205d9e','#cf5d27','#389174','#7d568d']
def chart(name,x,series,ylabel,xlabel='Число потоков P'):
    W,H=700,395;L,R,B,T=85,20,65,100
    d=Drawing(W,H);pw=W-L-R;ph=H-B-T
    ymin=0;ymax=max(max(values) for label,values in series)*1.1
    if ymax==0:ymax=1
    xmin=min(x);xmax=max(x)
    def px(v):return L+(v-xmin)/(xmax-xmin)*pw
    def py(v):return B+v/ymax*ph
    for k in range(6):
        val=k*ymax/5;y=py(val)
        d.add(Line(L,y,W-R,y,strokeColor=HexColor('#dddddd'),strokeWidth=.5))
        d.add(String(L-9,y-4,f'{val:.3g}',fontName='Plot',fontSize=10,textAnchor='end'))
    for v in x:
        d.add(String(px(v),B-18,str(v),fontName='Plot',fontSize=10,textAnchor='middle'))
    d.add(Line(L,B,L,H-T,strokeWidth=.8));d.add(Line(L,B,W-R,B,strokeWidth=.8))
    d.add(String(L,H-T+18,ylabel,fontName='Plot',fontSize=12))
    d.add(String((L+W-R)/2,20,xlabel,fontName='Plot',fontSize=12,textAnchor='middle'))
    from reportlab.graphics.shapes import Circle
    for k,(label,values) in enumerate(series):
        col=HexColor(COLORS[k]);dash=None if k==0 else [6,4] if k==1 else [2,3]
        for i in range(1,len(x)):
            d.add(Line(px(x[i-1]),py(values[i-1]),px(x[i]),py(values[i]),strokeColor=col,strokeWidth=1.8,strokeDashArray=dash))
        if k==0:
            for xx,yy in zip(x,values):d.add(Circle(px(xx),py(yy),3,fillColor=col,strokeColor=col))
        yy=H-18-19*k
        d.add(Line(L,yy,L+25,yy,strokeColor=col,strokeWidth=2,strokeDashArray=dash))
        d.add(String(L+34,yy-4,label,fontName='Plot',fontSize=11))
    renderPDF.drawToFile(d,str(FIG/(name+'.pdf')))
    return d

def flow(parallel=False):
    d=Drawing(470,650)
    labels=['Начало','Генерация A, x_ref; b = A · x_ref',
        'Команда P потоков; k = 0' if parallel else 'k = 0',
        'k < N?',
        'omp for: распределить строки i > k' if parallel else 'Цикл по строкам i = k + 1, …, N − 1',
        'factor = A[i,k] / A[k,k]',
        'j = k, …, N − 1: A[i,j] −= factor · A[k,j]',
        'b[i] −= factor · b[k]',
        'Барьер omp for; k = k + 1' if parallel else 'k = k + 1',
        'Завершение команды потоков' if parallel else 'Прямой ход завершён',
        'Обратный ход: i = N − 1, …, 0; найти x[i]',
        'Проверка max |x − x_ref| < 1e-6', 'Конец']
    ys=[620,572,524,472,420,374,328,282,236,176,126,76,26]
    def arrow(x1,y1,x2,y2):
        d.add(Line(x1,y1,x2,y2,strokeWidth=.8))
        if y2<y1:d.add(Polygon([x2,y2,x2-3,y2+6,x2+3,y2+6],fillColor=HexColor('#000000')))
    for i,(label,y) in enumerate(zip(labels,ys)):
        if i==3:d.add(Polygon([235,y+22,315,y,235,y-22,155,y],fillColor=None,strokeWidth=.9))
        else:d.add(Rect(70,y-15,330,30,rx=12 if i in [0,12] else 0,fillColor=None,strokeWidth=.9))
        d.add(String(235,y-4,label,fontName='Plot',fontSize=10,textAnchor='middle'))
        if i and i!=9:arrow(235,ys[i-1]-(22 if i-1==3 else 15),235,y+(22 if i==3 else 15))
    d.add(String(241,440,'да',fontName='Plot',fontSize=9))
    d.add(Line(315,472,440,472));d.add(String(365,481,'нет',fontName='Plot',fontSize=9))
    d.add(Line(440,472,440,202));d.add(Line(440,202,235,202));arrow(235,202,235,191)
    d.add(Line(70,236,30,236));d.add(Line(30,236,30,500));d.add(Line(30,500,235,500));arrow(235,500,235,494)
    renderPDF.drawToFile(d,str(FIG/('flow_parallel.pdf' if parallel else 'flow_seq.pdf')))
    return d

def analyze():
    if not (ROOT/'data/COMPLETE').exists():raise RuntimeError('Real measurements are not complete')
    rows=list(csv.DictReader((ROOT/'data/raw.csv').open()))
    assert rows and all(r['status']=='OK' for r in rows)
    groups={}
    for r in rows:groups.setdefault((r['experiment'],r['mode'],int(r['N']),int(r['threads'])),[]).append(r)
    repeats=json.loads((ROOT/'data/environment.json').read_text())['repeats'];summary=[]
    for key,rs in sorted(groups.items()):
        assert len(rs)==repeats
        d=dict(zip(['experiment','mode','N','threads'],key));d['repeats']=len(rs)
        for col in ['forward_s','back_s','total_s']:
            vals=[float(r[col]) for r in rs];d[col]=st.mean(vals);d[col+'_sd']=st.stdev(vals)
        d['max_error']=max(float(r['max_error']) for r in rs);summary.append(d)
    seq=next(d for d in summary if d['experiment']=='scaling' and d['mode']=='seq')
    par=sorted([d for d in summary if d['experiment']=='scaling' and d['mode']=='par'],key=lambda d:d['threads'])
    sizes=sorted([d for d in summary if d['experiment']=='size'],key=lambda d:d['N'])
    assert [d['threads'] for d in par]==list(range(1,17))
    alpha=seq['back_s']/seq['total_s']
    for d in summary:
        p=d['threads'];d['speedup']=seq['total_s']/d['total_s'];d['efficiency_pct']=100*d['speedup']/p
        d['amdahl_speedup']=1/(alpha+(1-alpha)/p)
    with (ROOT/'data/summary.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(summary[0]));w.writeheader();w.writerows(summary)
    info={'seq':seq,'par':par,'sizes':sizes,'alpha':alpha,'observations':len(rows),'max_error':max(float(r['max_error']) for r in rows)}
    (ROOT/'data/analysis.json').write_text(json.dumps(info,ensure_ascii=False,indent=2))
    return info

def draw(info):
    seq,par,sizes=info['seq'],info['par'],info['sizes'];p=[d['threads'] for d in par]
    plots={}
    plots['time']=chart('time',p,[('Эксперимент: среднее время',[d['total_s'] for d in par]),('Модель Амдаля',[seq['back_s']+seq['forward_s']/v for v in p]),('Идеал: Tseq / P',[seq['total_s']/v for v in p])],'Время, с')
    plots['speedup']=chart('speedup',p,[('Эксперимент: Tseq / Tpar(P)',[d['speedup'] for d in par]),('Модель Амдаля',[d['amdahl_speedup'] for d in par]),('Идеал: S = P',p)],'Ускорение S(P)')
    plots['efficiency']=chart('efficiency',p,[('Эксперимент',[d['efficiency_pct'] for d in par]),('Модель Амдаля',[100*d['amdahl_speedup']/d['threads'] for d in par]),('Идеал: 100 %',[100]*len(p))],'Эффективность, %')
    for col,name,title in [('forward_s','forward','Прямой ход, с'),('back_s','back','Обратный ход, с')]:
        plots[name]=chart(name,p,[('Параллельная версия',[d[col] for d in par]),('Последовательная версия',[seq[col]]*len(p))],title)
    ns=[d['N'] for d in sizes];ts=[d['total_s'] for d in sizes]
    c=sum(n**3*t for n,t in zip(ns,ts))/sum(n**6 for n in ns)
    plots['size']=chart('size',ns,[('Эксперимент: среднее время',ts),('Аппроксимация c · N³',[c*n**3 for n in ns])],'Время, с','Размер системы N')
    plots['flow_seq']=flow(False);plots['flow_parallel']=flow(True)
    return plots

if __name__=='__main__':
    flow(False);flow(True)
    if (ROOT/'data/COMPLETE').exists():draw(analyze())

