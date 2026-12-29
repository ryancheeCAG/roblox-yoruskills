"""Compile a measured cutting edge and a short brief into an original slash."""
import argparse, hashlib, json, math, re
from pathlib import Path
import numpy as np
from PIL import Image
import ink

# Linear RGB radiance. Values above one are intentional.
STYLES={
'lightning':((.04,.08,.25),(1.3,5,11),(.11,.42,3.7),.057,.173,3.1),
'fire':((.82,.041,.002),(10,4.2,.4),(4,.5,.01),.092,.28,1.5),
'water':((.014,.24,.44),(1.15,4.,5.6),(.028,1.5,3.),.109,.295,1.2),
'petals':((.43,.032,.18),(5.2,2.3,3.3),(2.4,.23,.8),.114,.338,1.1),
'ice':((.068,.29,.71),(4.4,7.,9.),(.14,1.86,3.85),.078,.251,1.85),
'wind':((.13,.23,.29),(1.8,2.5,2.95),(.33,.77,.99),.117,.331,1.),
'magic':((.28,.016,.04),(8.,1.4,1.8),(3.4,.052,.23),.086,.28,1.55),
'poison':((.024,.091,.008),(2.2,4.2,.24),(.19,2.1,.023),.104,.336,1.28)}
WORDS={'lightning':'lightning storm spark electric thunder arc voltage','fire':'fire flame ember lava molten solar',
'water':'wave water spray rain sea ocean river foam','ice':'ice frost snow winter crystal glass',
'petals':'petal petals cherry blossom autumn leaves flower spring leaf','wind':'wind gust air gale feather mist',
'poison':'acid venom toxic poison miasma slime','magic':'magic rune spirit curse aura blood moon eclipse shadow'}
def parse(brief,style='stylized',controls=None):
    style=(controls or {}).get('style',style)
    if style not in ('stylized','realistic'):raise ValueError('Expected stylized or realistic')
    tokens=set(re.findall('[a-z]+',brief.lower()))
    shape=next((k for k,words in WORDS.items() if tokens.intersection(words.split())),'magic')
    shape=(controls or {}).get('shape',shape)
    body,lip,vein,history,release,flash=STYLES[shape]
    if 'black' in tokens or 'void' in tokens:
        body=(.0014,.00052,.0034);lip=(4.4,1.38,9.2);vein=(.89,.037,3.9)
    if 'blue' in tokens:lip=(1.05,4.,9.);vein=(.022,.24,3.8)
    if 'gold' in tokens:lip=(8.,6.5,2.);vein=(4.,1.75,.007)
    if 'green' in tokens:lip=(3.,6.,1.8);vein=(.275,1.8,.081)
    if 'red' in tokens:lip=(6.,1.,.57);vein=(3.3,.035,.015)
    if style=='realistic':release*=1.075;flash*=.85
    result=dict(brief=brief,style=style,shape=shape,body=body,lip=lip,vein=vein,
        history=history,release=release,flash=flash,seed=17,breadth=1.,intensity=1.,floor=0.,
        depth=[0.,1.86,-3.25,5.9],mist=.7 if shape=='lightning' else 1.)
    if controls:
        unknown=set(controls)-set(result)
        if unknown:raise ValueError('Unknown controls '+str(unknown))
        result.update(controls)
    for k in ('body','lip','vein','depth'):
        a=np.asarray(result[k],float)
        if not np.isfinite(a).all() or a.shape!=((4,) if k=='depth' else (3,)):raise ValueError(k)
        result[k]=a.tolist()
    for k in ('history','release','intensity','breadth','flash','floor','mist'):
        result[k]=float(result[k])
        if not math.isfinite(result[k]):raise ValueError(k)
    if min(result['history'],result['release'],result['intensity'])<=0:raise ValueError('Timing and intensity must be positive')
    return result

def encode(edge,out):
    lo=edge.min((0,1))-2.;hi=edge.max((0,1))+2.;span=hi-lo
    if float(span.max())>6000:raise ValueError('Use cm near the origin or split into shorter moves')
    v=np.rint((edge-lo)/span*65535).astype(np.uint16)
    tex=np.zeros((len(edge),64,3),np.uint8)
    tex[:,:25]=v>>8;tex[:,32:57]=v&255
    tex[:,25:32]=tex[:,24:25];tex[:,57:]=tex[:,56:57]
    Image.fromarray(tex).save(out/'T_Path.png')
    b=np.asarray(Image.open(out/'T_Path.png')).astype(float)
    restored=(b[:,:25]*256.+b[:,32:57])*span/65535.+lo
    return dict(origin=lo.tolist(),extent=span.tolist(),samples=len(edge),
                error_mm=round(float(np.linalg.norm(edge-restored,axis=2).max()*10),6))

def read_trace(file):
    raw=json.loads(file.read_text(encoding='utf-8-sig'))
    hz=raw['hz'];edge=np.array(raw['edge'],float)
    if hz!=480 or edge.ndim!=3 or edge.shape[1:]!=(25,3) or not 3<=len(edge)<=8192 or not np.isfinite(edge).all():
        raise ValueError('Need 3 to 8192 samples of 25 points each at 480 Hz')
    dist=np.linalg.norm(edge[:,0]-edge[:,-1],axis=1)
    if dist.min()<1. or dist.max()>2000:raise ValueError('Check blade length and cm scale')
    if np.ptp(dist)>max(.5,dist.mean()*.015):raise ValueError('Blade stretches. Check nonuniform scale or parent animation.')
    strikes=raw.get('strikes')
    if not strikes:raise ValueError('Review the motion and give strike windows (seconds), excluding wind-up.')
    speed=np.linalg.norm(np.gradient(edge[:,-1],axis=0),axis=1)*hz
    clips=[];previous=-1
    for pair in strikes:
        a,b=map(float,pair)
        if a<0 or not previous<a<b<=(len(edge)-1)/hz+1.e-6:raise ValueError('Strikes overlap or lie outside the motion')
        u=math.ceil(a*hz);v=math.floor(b*hz)+1
        if v-u<2:raise ValueError('Strike too short')
        peak=u+int(speed[u:v].argmax())
        if speed[peak]<1:raise ValueError('Stationary blade in strike')
        clips.append(dict(start=a,stop=b,peak=peak/hz,tip_cm_s=float(speed[peak])))
        previous=b
    return edge,clips

def compile_take(file,out,recipe):
    edge,clips=read_trace(file)
    out.mkdir(parents=True,exist_ok=True)
    if (out/'manifest.json').exists():raise FileExistsError('Choose an unused build folder.')
    path=encode(edge,out)
    art=ink.render(recipe,out)
    # The same full-resolution stations drive both render and inspection.
    for j,c in enumerate(clips):
        limit=clips[j+1]['start'] if j+1<len(clips) else (len(edge)-1)/480.
        c['tail']=min(recipe['release'],limit-c['stop']-.0021)
        if c['tail']<.01:raise ValueError('Need recovery poses before the next cut and after the last cut')
    result=dict(hz=480,stations=25,strikes=clips,path=path,recipe=recipe,art=art,
        source_sha256=hashlib.sha256(file.read_bytes()).hexdigest(),lead=.5,step=1./480,
        life=math.ceil(len(edge)/480)+1,span_cm=float(np.median(np.linalg.norm(edge[:,24]-edge[:,0],axis=1))))
    (out/'manifest.json').write_text(json.dumps(result,indent=2,allow_nan=False))
    print('Compiled',len(clips),'cut(s) with',path['error_mm'],'mm maximum storage error')
    return result
if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('trace',type=Path);cli.add_argument('out',type=Path)
    cli.add_argument('--brief',required=True);cli.add_argument('--style',choices=('stylized','realistic'),default='stylized')
    cli.add_argument('--recipe',type=Path,help='JSON control overrides')
    a=cli.parse_args()
    opts=json.loads(a.recipe.read_text(encoding='utf-8-sig')) if a.recipe else {}
    compile_take(a.trace,a.out,parse(a.brief,a.style,opts))
