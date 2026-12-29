"""Original procedural slash artwork. MIT license, see the skill's LICENSE.

render(recipe, output_dir) writes one linear RGBA data texture. Do not
premultiply or treat A as opacity. To sample the texel centers of cell i:
    ((i % 8, i // 8) + (0.5 + uv * 255) / 256) / 8
u = 1 is the moving edge, u = 0 is history. v = 0 is the guard, v = 1 is
the point. Use cells 0..15 while cutting and 16..63 once on release.
"""
import hashlib
import math
from pathlib import Path

import cv2 as cv
import numpy as np
from PIL import Image

SHAPES = ('lightning', 'fire', 'water', 'ice', 'petals', 'wind', 'magic', 'poison')
N, SS = 256, 2
S = N * SS
TAU = 2 * math.pi
sin, cos = math.sin, math.cos
X, Y = np.meshgrid(*([np.linspace(0, 1, N, dtype=np.float32)] * 2))


def smooth(x):
    t = np.clip(x, 0., 1.)
    return t*t*(3.-2.*t)


def cubic(a, b, c, d, n=28):
    t = np.linspace(0., 1., n)[:, None]
    s = 1.-t
    return s**3*a + 3.*s*s*t*b + 3.*s*t*t*c + t**3*d


class Brush:
    """Four separate stencils. All strokes are tapered polygons."""
    def __init__(self, shape, frame, seed, breadth, natural):
        self.planes = np.zeros((4, S, S), dtype=np.uint8)
        self.name, self.breadth, self.natural = shape, breadth, natural
        self.phase = (seed * .61803398875 % 1.) * TAU
        self.r = max(0., (frame-15.)/48.)
        # Preserve the loop at 15 -> 0. After release, advect the cuts and
        # slow the boiling instead of starting the active art over again.
        self.t = self.phase + TAU/16 * (frame if frame < 16 else 15+18*(1-math.exp(-2.5*self.r)))
        self.seed = seed

    def fill(self, k, points, tone=1.):
        xy = np.rint(np.asarray(points)*(S-1)).astype(np.int32)
        cv.fillPoly(self.planes[k], [xy], int(255*tone))

    def stroke(self, k, points, width, tone=1., peak=.56):
        p = np.asarray(points, dtype=float)
        d = np.gradient(p, axis=0)
        n = np.column_stack((-d[:, 1], d[:, 0]))
        n /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1.e-6)
        u = np.linspace(0., 1., len(p))
        w = ((u/peak)**peak*((1-u)/(1-peak))**(1-peak))**1.52
        v = n*(width*w)[:, None]
        self.fill(k, np.vstack((p+v, (p-v)[::-1])), tone)

    def glint(self, k, x, y, size, slope=.58, tone=1.):
        w = size*.24
        self.fill(k, [(x-size, y-slope*size), (x+.02*size, y-w),
                      (x+.49*size, y+.49*slope*size), (x-.12*size, y+w)], tone)

    def pressure(self, depth, curl):
        x = np.linspace(.012, 1., 181)
        t = self.t
        top = (.938 - self.breadth*depth*x**.81
               + curl*x**.48*(np.sin(14*x+t)+.55*np.sin(31*x-t*2))
               - .14*x**7 - .77*x**45)
        low = .946+.042*x+.021*np.sin(x*13-t)*x**.46*(1.-x**8)
        self.fill(0, np.column_stack((np.r_[x,x[::-1]], np.r_[top,low[::-1]])))

    def spine(self, depth, width):
        t = self.t
        line = cubic((.013,.939), (.34,.94+.044*cos(t)), (.73,.91+.07*sin(t)), (1.08,.88-depth))
        self.stroke(0, line, width*2.1)
        self.stroke(2, line, width)
        self.stroke(1, line, width*.37, peak=.66)


def lightning(b):
    """Forked ink with a dark interior, pale knife edge, and restriking leaders."""
    t = b.t
    b.pressure(.48, .041)
    def bolt(a, z, n, rough, phase):
        j = np.arange(n)
        steps=.28+(1.+np.cos(2.394*j+phase*.83))**1.4
        u=np.cumsum(steps)
        u=(u-u[0])/(u[-1]-u[0])
        p = (1.-u[:,None])*a + u[:,None]*z
        amp = rough*np.sin(np.pi*u)**.57
        p[:, 0] += amp*(.52*np.sin(phase+3.71*j)+.28*np.cos(phase*3-1.78*j))
        p[:, 1] += amp*(np.cos(phase-2.51*j)+.45*np.sin(2*phase+.84*j)+.23*np.cos(5*phase+5.8*j))
        return p

    # Unequal teeth grown out of the back. Follow each with a negative
    # notch through the ink and a fork that jumps the air gap.
    for j in range(7):
        ph = t+2.39*j
        x = (.191,.34,.431,.538,.721,.794,.949)[j]+.036*sin(ph)
        y = .918-.44*x*b.breadth+.027*sin(ph*2)
        reach = ((.131,.236,.103,.39,.065,.19,.36)[j]+.062*cos(ph))*min(1.,x*1.65)
        p = (max(.014, x-.12-.145*(.5+.5*cos(ph))),max(.023,y-reach))
        b.fill(0,[p,(x-.05,y+.044),(x-.08,y+.02),(x+.07,y+.162),
                  (x+.21,y+.043),(x+.045,y-.014),(x+.096,y-.033)])
        b.fill(0,[(p[0]-.046,p[1]+.054),(x-.034,y+.064),(x-.07,y+.05),
                  (x+.032,y+.136),(x-.04,y+.117),(x-.04,y+.144)],0.)
        fork=bolt((x+.06,y+.082),p,7+2*(j%3),.036,ph+1.9)
        b.stroke(2,fork,.009+.012*(j%3==0),peak=.36)
        b.stroke(1,fork,.003+.004*(j%2),peak=.32)
        if j%3!=1:
            twig=bolt(fork[4],(p[0]-.091,p[1]+.086*cos(ph)-.049),6,.019,ph)
            b.stroke(2,twig,.007,peak=.34)
            b.stroke(3,twig,.003,peak=.54)

    # Two return paths. Wide protected black shoulders keep the highlights
    # from filling the interior of the sweep.
    for i in range(2):
        spine = bolt((1.013,0.),(.023+.21*i,0.),34-10*i,.026+.023*i,t+4.62*i)
        x = np.clip(spine[:,0],0.,1.)
        y = .936-(.159+.215*i)*x**1.53+.019*np.sin(10*x+t*(1+i))
        spine[:,1] += y
        w = .028-.014*i
        b.stroke(0,spine,w*1.73,peak=.32)
        b.stroke(2,spine,w,peak=.36)
        b.stroke(1,spine,w*.37,peak=.45)
        for j in (5,13,20):
            h = 1 if (j+i)%3==0 else -1
            p=spine[j]
            path=bolt(p,(p[0]-.146,p[1]+h*(.072+.06*cos(t+j))),10,.034,t*2.0+j)
            b.stroke(2,path,.012,peak=.29)
            b.stroke(1,path,.004,peak=.42)
    for j in range(3):
        u=.11+.31*j+.063*cos(t*2+j)
        b.fill(0,[(u,.995),(u+.157,.906+.02*cos(t+j)),(u+.093,.958),
                  (u+.292,.907),(u+.2,1.01)],0.)
    for j in range(28):
        ph=j*2.38+t
        x=.086+.84*((j*.343-t/TAU)%1.)
        y=.858-.49*x+.2*cos(ph)
        w=.009+.042*sin(2*ph)**4
        b.glint(3,x,y,w,.74+.56*cos(ph))
        if j%6==0:b.glint(1,x,y,.016,-1.6)


def fire(b):
    t=b.t
    b.pressure(.414,.034)
    b.spine(.298,.067)
    for j in range(10):
        f=t+j*2.41
        x=.117+.092*j+.04*sin(f)
        y=.934-.386*x+.027*cos(f)
        h=(.116+.08*cos(f)+.127*(j%3==0))*(.61+.55*x)
        w=.161+.089*sin(f)+.07*(j%2)
        tail=(x-w,y-h)
        p=cubic(tail,(x+.03,y-h*.52),(x-w*.82,y+.044),(x+.207,y+.098))
        b.stroke(0,p,h*.26+.042,peak=.71)
        b.stroke(0,cubic((x-w,y-h*.56),(x-.041,y-.012),(x-w*.56,y+.094),(x+.071,y+.079)),.028,0.)
        b.stroke(2,p,h*.125+.012,peak=.63)
        b.stroke(1,p[6:],h*.07+.006,peak=.51)
        if j%2:b.stroke(3,cubic((x-w-.1,y-h-.103),(x-w+.025,y-h-.052),(x-w-.045,y-h-.03),tail),.016)
        for i in range(3):
            b.glint(3,x-.08*i,y-h-.039-.109*i+.036*sin(i+2*f),.011+.032*cos(f+i)**2,1.68)


def water(b):
    t=b.t
    b.pressure(.41,.025)
    b.spine(.304,.043)
    for j in range(4):
        ph=t+j*2.36
        x=.172+.214*j+.042*cos(ph)
        y=.924-.4*x+.059*sin(ph)
        h=.121+.061*sin(ph*2)+.059*(j==2)
        w=.15+.06*cos(ph)
        curl=cubic((x-.68*w,y-.38*h),(x-.97*w,y-1.88*h),(x+.08*w,y-1.31*h),(x+.21,y+.07))
        b.stroke(0,curl,.074,peak=.63)
        b.stroke(0,cubic((x-1.11*w,y-.36*h),(x-.39*w,y-h),(x-.33*w,y+.024),(x+.15,y+.125)),.039,0.)
        b.stroke(2,curl,.038,peak=.64)
        b.stroke(1,curl,.012,peak=.42)
        b.stroke(1,cubic((x-.42*w,y-.38*h),(x-.25*w,y-.74*h),(x+.16*w,y+.14*h),(x+.54*w,y+.11*h)),.01)
        for k in range(6):
            u=x-w*(.96-.27*k)
            v=y-h*(.87+.49*cos(ph+1.4*k))
            b.stroke(3,cubic((u-.023,v-.072),(u-.063,v-.11),(u-.027,v-.014),(u+.03,v+.011)),
                     .008+.01*cos(k+ph)**2,peak=.37)



def ice(b):
    t=b.t
    b.pressure(.375,.014)
    b.spine(.26,.056)
    for j in range(12):
        ph=2*t+j*2.37
        x=.117+.077*j+.024*cos(ph)
        y=.927-.33*x+.026*sin(ph)
        u=x-.12-.045*cos(ph)-.09*(j%4==2)
        v=y-.11-.084*sin(ph)-.157*(j%3==1)
        a=(u,v)
        m=(.72*x+.28*u,.31*y+.69*v)
        n=(.54*x+.46*u,.82*y+.18*v)
        b.fill(0,[a,m,(x+.14,y+.031),(x+.078,y+.145),n])
        b.fill(2,[a,m,(x+.04,y+.021),(.39*x+.61*u,.53*y+.47*v)])
        b.fill(1,[a,(x-.021,y-.073),(x+.106,y+.074)])
        b.fill(0,[(u-.012,v+.021),(x-.04,y+.002),(x+.081,y+.13),(x-.04,y+.033)],0.)
        for k in range(2):
            q=u+.11*k-.021*cos(ph)
            z=v-.069+.054*sin(2*ph+k)
            h=.022+.045*cos(ph+k)**2
            b.fill(3,[(q-h,z-h*.7),(q+.031,z),(q+.062,z+h),(q,z+.014)])


def petals(b):
    b.pressure(.176,.031)
    t=b.t
    # Uneven streams with alternating folds, carried independently.
    for j in range(3):
        f=t+2.53*j
        y=.937-j*.107+.046*cos(f)
        p=cubic((.061+.04*j,y+.02),(.46,y+.137*cos(f)),(.659,y-.248+.16*sin(f)),(1.09,y-.12))
        b.stroke(0,p,.081-.014*j)
        b.stroke(2,p,.032-.007*j)
        b.stroke(1,p,.011)
    for j in range(29):
        f=t+2.38*j
        x=.983-.864*((j*.381+t/TAU)%1.)
        y=.858-.389*x+.228*sin(f)+.039*sin(2*t+j)
        if not .1<y<.925:continue
        l=.027+.024*sin(.86*j)**2+.026*(j%5==0)
        n=j*1.86+.57*sin(f)
        u=l*np.array([cos(n),sin(n)])
        v=l*(.31+.18*cos(f))*np.array([-sin(n),cos(n)])
        c=np.array([x,y])
        p=[c-u,c-u*.54-v*.81,c+u*.36-v,c+u*.92-v*.51,c+u*.62,c+u+v*.46,c+u*.42+v,
           c-u*.31+v*.92]
        b.fill(3,p)
        if j%3:
            b.fill(2,[c-u*.89,c-u*.42+v*.59,c+u*.71+v*.51,c+u*.21])
            b.fill(1,[c-u*.8,c-u*.31-v*.105,c+u*.62])


def wind(b):
    b.pressure(.133,.013)
    t=b.t
    for j in range(6):
        ph=t+2.461*j
        x=.091+.11*j+.048*sin(ph)
        y=.921-.286*x+.059*cos(ph)
        rise=.289+.1*sin(ph)+.065*(j%2)
        q=cubic((x+.09,y-.13),(x-.218,y-rise),(x+.16,y-1.32*rise),(x+.34,y+.154))
        b.stroke(0,q,.053+.029*cos(2*ph),.73)
        b.stroke(2,q,.023,.83)
        if j%2:b.stroke(1,q,.008,.94,peak=.76)
        b.stroke(3,cubic((x-.171,y-.158),(x-.141,y-rise-.069),(x+.041,y-rise-.06),(x+.115,y-.128)),.013,.91)
    b.stroke(0,cubic((.024,.938),(.31,.99),(.54,.71),(1.09,.411)),.1,.77)
    b.stroke(0,cubic((.039,.954),(.26,.968),(.62,.79),(1.12,.397)),.035,0.)
    b.spine(.157,.021)
    for j in range(21):
        x=.89-.79*((j*.36+t/TAU)%1.)
        y=.792-.357*x+.22*sin(2.26*j+t)
        b.glint(3,x,y,.052+.027*sin(j+t),.28+.62*cos(j+2*t))


def magic(b):
    b.pressure(.31,.022)
    b.spine(.275,.036)
    for j in range(4):
        ph=b.t+j*2.66
        x=.145+j*.219+.032*cos(ph)
        y=.895-.384*x+.026*sin(ph)
        r=.113+.06*sin(ph*2)+.075*(j==2)
        p=cubic((x-.05,y-1.83*r),(x-.32,y+.164),(x+.102,y-.152),(x+.27,y+.003))
        b.stroke(0,p,.076)
        b.stroke(0,cubic((x-.082,y-1.76*r),(x-.221,y+.028),(x+.082,y-.15),(x+.191,y+.088)),.029,0.)
        b.stroke(2,p,.024)
        b.stroke(1,p,.009,peak=.31)
        b.stroke(2,cubic((x-.013,y+1.01*r),(x+.013,y+.029),(x+.094,y+.11),(x+.26,y-.198)),.019)
    for j in range(23):
        x=.09+.87*((j*.618-b.t/TAU)%1.)
        y=.818-.456*x+.182*sin(j*2.32+b.t)
        r=.012+.036*sin(j+2*b.t)**6
        k=r*.38
        b.fill(3,[(x-.014,y-r),(x+k*.16,y-k*.24),(x+k,y),(x+k*.12,y+k*.26),
                  (x+.014,y+r),(x-k*.16,y+k*.26),(x-k,y),(x-k*.11,y-k*.32)])


def poison(b):
    t=b.t
    b.pressure(.406,.034)
    b.spine(.226,.041)
    # Suspended, torn vapor sacs are hollow on one side. A harder sliver
    # curls over the full cheek and breaks into smaller acidic stipples.
    for j in range(8):
        ph=2.31*j+t
        x=.126+.113*j+.043*cos(ph)
        y=.934-.394*x+.051*sin(ph)
        a=.066+.057*cos(2*ph)**2+.046*(j%3==1)
        path=cubic((x-.059,y-.048),(x-.221,y-.056),(x-.109,y-1.58*a),(x+.156,y+.071))
        b.stroke(0,path,.068,peak=.74)
        b.stroke(2,path,.024,peak=.53)
        b.stroke(1,path,.008,peak=.64)
        for k in range(3):
            h=ph+2.16*k
            u=x+.084*cos(h)
            v=y-.157*k+.031*sin(h)
            s=(.047+.023*cos(h*2))*(1.-k*.19)
            angle=np.linspace(0.,TAU,20)
            rim=s*(1.+.175*np.sin(angle*3+h)+.101*np.cos(angle*5-h))
            ring=np.column_stack((u+rim*np.cos(angle),v+rim*np.sin(angle)))
            b.fill(3 if k else 2,ring)
            b.fill(3 if k else 0,(ring-(u,v))*.76+(u+.17*s,v+.11*s),0.)
            b.fill(3 if k else 2,(ring-(u,v))*.76+(u+.17*s,v+.11*s),0.)
            if k!=2:b.stroke(1,ring[9:15],.0045)


PAINTERS = dict(zip(SHAPES, (lightning, fire, water, ice, petals, wind, magic, poison)))
WARP = dict(zip(SHAPES, (.31,1.,.61,.12,.32,.91,.48,.94)))


def release(b, art):
    """Separate eroding fronts for mass, rim, interior and loose debris."""
    r, q = b.r, b.phase
    u = X+.113*r
    v = Y+.109*r*(1. if b.name not in ('ice','water') else -1.)
    x = 16*u+1.24*np.sin(9*v+4*r+q)+q
    y = 18*v-6*u+1.51*np.sin(11*u+6*r+q)
    if b.name in ('ice','lightning'):
        # Triangular wavefronts carve long, broken splinters.
        y += np.abs(np.mod(23*u+11*v+.75*r, 2.)-1.)*1.94
    f = (.205*np.sin(x+y)+.115*np.cos(x-1.74*y)+.081*np.sin(x*2.22+y*3.41)
         +.058*np.sin(x*3.2-y*4.36)+.044*np.cos(73*u+128*v+np.sin(17*v)*5+9*r))
    for k in range(4):
        # Different rupture times leave bright shards on open air. The old
        # end opens first. The leading edge eventually disintegrates too.
        bias = (-.042,.009,-.017,.057)[k]
        split = f+.107*np.sin((2.2+k*.313)*x+2.53*y+2.2*k+q+r*7)
        keep = smooth((.39+bias+.267*X+.054*Y+split-1.2*r)/(.082 if b.natural else .055))
        art[:,:,k]=np.rint(art[:,:,k]*keep)
    if r>.32:
        # Last detached hooks survive in all four masks. They have separate
        # travel arcs, sharpen and split, then clear on the last cel.
        for k in range(4):
            plane=np.ascontiguousarray(art[:,:,k])
            for j in range(10):
                ph=j*2.382+k*1.981+q
                age=(r-.32)/.68
                if age>.62+.4*cos(ph*2)**2 and j>1:continue
                a=.82+.134*cos(ph)-age*(.18+.126*(j%4))
                z=.649+.198*sin(ph)+(.19 if b.name in ('water','ice') else -.29)*age**1.45
                z+=.033*sin(ph+age*11)
                w=.007+.016*(1.-age)+.012*cos(ph+r*9)**4
                h=w*(.22+.42*cos(ph)**2)
                tilt=w*(.29+.79*sin(ph+3*r))
                pts=[(a-w,z-tilt),(a-.27*w,z-h),(a+.63*w,z+.63*tilt),(a,z+.7*h)]
                cv.fillPoly(plane,[np.rint(np.array(pts)*(N-1)).astype(np.int32)],int(175+70*cos(ph+9*r)))
            art[:,:,k]=plane
    return art


def cell(shape, index, seed, breadth, natural):
    if index==63:return np.zeros((N,N,4),np.uint8)
    b=Brush(shape,index,seed,breadth,natural)
    PAINTERS[shape](b)
    t=b.t
    # Small local serrations die out at the steel. The drawing itself
    # changes independently through its moving spines, forks and gaps.
    protect=smooth(11*(1-X))*smooth(11*(1-Y))*smooth(X*12.)
    a=9.4*X+t+2.4*np.sin(7*Y+t)
    z=14.7*Y-3*X-t+1.2*np.sin(9*X+t)
    amount=WARP[shape]*protect
    dx=amount*(.019*np.sin(a+z)+.016*np.cos(2*a-z)+.007*np.sin(4*a+z))
    dy=amount*(.014*np.cos(z+np.sin(a))+.017*np.sin(2*a-.3*z)+.004*np.sin(6*a+z))
    ink=cv.remap(np.moveaxis(b.planes,0,2),np.float32((X+dx)*(S-1)),
                 np.float32((Y+dy)*(S-1)),cv.INTER_LINEAR)
    if natural:
        # Lower-density feathering and small pockets, not a blur on the rim.
        grain=(.89+.075*np.sin(5*a+3*z)+.08*np.cos(7*z-2*a)+.053*np.sin(13*a-z))
        for k,radius in enumerate((1.57,.41,.89,.59)):
            mist=cv.GaussianBlur(ink[:,:,k],(0,0),radius)
            ink[:,:,k]=np.clip(mist*grain,0,255)
    old=.009+.28*abs(Y-.941)+.008*np.sin(47*Y+t)
    ink[X<old]=0
    # Keep stray particles and licks from hitting a rectangular tile edge.
    ink[((Y<.012)|(Y>.973+.013*np.sin(28*X+2*t)+.013*X))&(X<.95),:]=0
    ink[:,-2:,0]=255
    return release(b,ink) if b.r else ink


def render(recipe, output_dir):
    """Return plain metadata. Optional controls seed, style, and breadth."""
    shape=str(recipe['shape']).strip().lower()
    if shape not in PAINTERS:raise ValueError('shape must be one of '+', '.join(SHAPES))
    style=str(recipe.get('style','stylized')).strip().lower()
    if style not in ('stylized','realistic'):raise ValueError('style must be stylized or realistic')
    breadth=float(recipe.get('breadth',1.))
    if not .7<=breadth<=1.3:raise ValueError('breadth must be between 0.7 and 1.3')
    seed=int(recipe.get('seed',17))
    atlas=np.empty((N*8,N*8,4),np.uint8)
    counts=[]
    hashes=[set() for _ in range(4)]
    for i in range(64):
        tile=cell(shape,i,seed,breadth,style=='realistic')
        if i<16 and not np.all(tile[:,-1,0]==255):
            raise ValueError('missing blade contact')
        counts.append(np.count_nonzero(tile,axis=(0,1)).tolist())
        if i<63 and min(counts[-1])==0:raise ValueError('early empty channel on cel '+str(i))
        for k in range(4):hashes[k].add(hashlib.sha256(tile[:,:,k].tobytes()).digest())
        x,y=i%8*N,i//8*N
        atlas[y:y+N,x:x+N,:]=tile
    unique=[len(s) for s in hashes]
    if min(unique)!=64 or max(counts[-1])!=0:raise ValueError('check breakup or repeated drawing')
    target=Path(output_dir)/'T_Ink.png'
    target.parent.mkdir(exist_ok=True,parents=True)
    Image.fromarray(atlas).save(target,compress_level=5)
    return dict(file=target.name,width=N*8,height=N*8,cell_size=N,frames=64,active_frames=16,
                breakup_frames=48,channels=['body','lip','highlights','loose'],shape=shape,
                style=style,breadth=breadth,seed=seed,unique_frames_per_channel=unique,
                occupied_pixels=counts,sha256=hashlib.sha256(target.read_bytes()).hexdigest())

