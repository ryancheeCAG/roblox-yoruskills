"""Generate Unreal Custom expressions. Only numeric literals enter the shader."""
def num(x):return '%.9f'%float(x)
def vec(v):return 'float3('+','.join(map(num,v))+')'

def common(data,role):
    r=data['recipe']
    kind=('lightning','fire','water','ice','petals','wind','poison','magic').index(r['shape'])
    lines=['const int role=%d; const int kind=%d;'%(role,kind),
        'const float3 soot='+vec(r['body'])+',lip='+vec(r['lip'])+',vein='+vec(r['vein'])+';',
        'const float gain='+num(r['intensity'])+',rate='+num(r['flash'])+',ground='+num(r['floor'])+';',
        'const float span='+num(r['history'])+',fog='+num(r['mist'])+',lenScale='+num(max(.22,min(4.,data['span_cm']/72.)))+';',
        'const bool soft='+('true;' if r['style']=='realistic' else 'false;'),
        'float t=T*'+num(data['life'])+';',
        'float a=1000.,b=1001.,endTime=1002.,peak=1000.,hit=0.;']
    for j,s in enumerate(data['strikes']):
        lines.append('if(t>='+num(s['start'])+'){a='+num(s['start'])+';b='+num(s['stop'])+';peak='+num(s['peak'])+';endTime=b+'+num(s['tail'])+';hit='+num(j)+';}')
    lines.append("""
float tFall=saturate((t-b)/max(.001,endTime-b));
float flash=exp(-pow(abs((t-peak)*91.),2.));
float draw=t<b?fmod(floor((t-a)*max(133.,16./(b-a))),16.):min(63.,16.+floor(48.*tFall));
float strobe=frac(sin((draw+hit*61.)*73.39)*1765.63);
float h=frac(Rnd*153.48+hit*.141+role*.178);
float j=frac(Rnd*376.71+hit*.952+role*.411);
float k=frac(Rnd*742.11+hit*.335+role*.847);
float born=lerp(a,b,.025+.94*h);
float dt=t-born;
float life=min(endTime-born,(role==5?.132:role==6?.263:role==7?.324:role==8?.299:.091)*(.69+.62*j));
float age=saturate(dt/max(.001,life));
""")
    return '\n'.join(lines)

def vertex(data,role):
    p=data['path']
    depth=data['recipe']['depth'][role] if role<4 else 0.
    return common(data,role)+"""
struct Stroke {
 float3 at(Texture2D m,SamplerState sm,float sec,float v) {
   float2 tc=(float2(saturate(v)*24.,clamp(480.*sec,0.,ROWS-1.))+.5)/float2(64.,ROWS);
   float3 hi=Texture2DSampleLevel(m,sm,tc,0.).rgb;
   float3 lo=Texture2DSampleLevel(m,sm,tc+float2(.5,0.),0.).rgb;
   return ORIGIN+(256.*hi+lo)*(EXTENT/257.);
 }
} edge;
if(t<a || t>=endTime) return -Pos-Rel;
float u=UV.x,v=UV.y;
float3 dst=0.;
if(role<5){
  float last=min(t,b);
  float sec=lerp(max(a,last-span),last,u);
  float3 heel=edge.at(Path,PathSampler,sec,0.);
  float3 tip=edge.at(Path,PathSampler,sec,1.);
  float3 axis=normalize(tip-heel+.000001);
  float3 velocity=edge.at(Path,PathSampler,sec+.0021,.79)-edge.at(Path,PathSampler,sec-.0021,.79);
  float3 normal=normalize(cross(axis,velocity)+.000001);
  float3 old=edge.at(Path,PathSampler,sec,v);
  float3 live=edge.at(Path,PathSampler,t,v);
  float freedom=1.-smoothstep(.66,1.,u);
  float bow=sin(3.14159*v)*sin(2.81*u+.22)*freedom;
  float loft=(kind==1?45.:kind==2?-36.:kind==4?11.:kind==6?26.:4.);
  float drift=max(0.,t-b)*freedom;
  float3 advect=normalize(velocity+.000001)*(15.+28.*v)+normal*sin(31.*v+u*17.)*23.+float3(0.,0.,loft);
  dst=old+normal*bow*DEPTH*LayerDepth*lenScale+advect*drift*lenScale;
  float bridge=smoothstep(.69,1.,u)*smoothstep(0.,.014,t-b);
  dst+=bridge*(live-edge.at(Path,PathSampler,b,v));
  if(u>.9999)dst=live;
  if(role==4){
    float3 ax=normalize(edge.at(Path,PathSampler,t,1.)-edge.at(Path,PathSampler,t,0.)+.000001);
    float3 d=normalize(cross(ax,abs(ax.z)<.9?float3(0.,0.,1.):float3(0.,1.,0.)));
    dst=live+(.45+.35*flash)*lenScale*(cos(6.283185*u)*d+sin(6.283185*u)*cross(ax,d));
  }
}else{
  if(dt<=0. || age>=1.)return -Pos-Rel;
  float station=role==8?1.:.17+.83*j;
  float3 src=edge.at(Path,PathSampler,born,station);
  float3 prev=edge.at(Path,PathSampler,born-.0021,station);
  float3 along=normalize(src-prev+.000001);
  float3 axis=normalize(edge.at(Path,PathSampler,born,1.)-edge.at(Path,PathSampler,born,0.)+.000001);
  float3 side=normalize(cross(axis,along)+.000001);
  float3 vel=along*(155.+k*450.)+axis*(j-.32)*255.+side*(h-.5)*480.;
  float drag=kind==4?4.3:kind==5?1.6:6.;
  float acc=kind==1?285.:kind==2?-741.:kind==3?-838.:kind==4?-126.:kind==6?180.:-237.;
  float2 size=float2(12.+j*22.,.55+1.83*k);
  if(role==6){vel*=.55;size=float2(6.+9.*k,1.8+4.1*j);}
  if(role==7){vel*=.24;acc*=.44;vel.z+=kind==2?12.:68.;size=(.65+.62*h)*float2(29.+age*29.,23.+age*32.);}
  if(role==8){
    if(src.z>ground+18.*lenScale)return -Pos-Rel;
    src.z=ground+3.; vel.z=37.+k*94.;vel.xy*=.38;acc=-408.;
    size=float2(21.+age*20.,12.+age*17.);
  }
  if(role==9){size=float2(14.,14.)*(.6+1.23*h);vel*=.29;}
  float3 center=src+lenScale*(vel*(1.-exp(-drag*dt))/drag+float3(0.,0.,acc*dt*dt*.5));
  if(kind==4)center+=side*12.*sin(age*5.+k*11.)*age;
  center.z=max(center.z,ground+.44);
  float3 eye=normalize(Cam-center);
  float3 ref=role<7?vel+float3(0.,0.,dt*acc):cross(eye,float3(0.,0.,1.));
  float3 right=normalize(ref-eye*dot(eye,ref)+.00001);
  float3 up=normalize(cross(right,eye)+.00001);
  dst=center+lenScale*(right*size.x*(u-.5)+up*size.y*(.5-v));
  if(role==8)dst.z=max(ground+.3,dst.z);
}
return dst-Pos-Rel;
""".replace('ROWS',num(p['samples'])).replace('ORIGIN',vec(p['origin'])).replace('EXTENT',vec(p['extent'])).replace('DEPTH',num(depth))

# Optional content from the user's project. Keys are fixed shader identifiers.
DETAILS={
    'StrokeMask':(0,1,2,3,5,6),
    'Cutout':(0,1,2,3,5,6),
    'Turbulence':(0,1,2,3,5,6,7,8),
    'VaporDetail':(7,8),
    'GlintMask':(4,9),
    'FlashMask':(5,9),
    'CurrentSheet':(0,1,3),
    'ForkSheet':(1,2,3),
    'ArcSheet':(5,6)
}
def pixel(data,role,inputs=()):
    shader=common(data,role)+"""
if(t<a || t>=endTime)return 0.;
float energy=gain*EmissionGain;
float3 col=soot;
float alpha=1.;
float impulse=.84+.23*strobe+rate*.31*flash;
if(role<4){
  float2 tile=float2(fmod(draw,8.),floor(draw/8.));
  float2 tc=(tile+(.5+saturate(UV)*255.)/256.)/8.;
  float4 mask=Texture2DSampleLevel(Ink,InkSampler,tc,0.);
  alpha=role==0?mask.r:role==1?mask.g:role==2?mask.b:mask.a;
  if(role==0){
     col=soot;alpha*=kind==2?.67:kind==5?.59:.999;
  }else if(role==1)col=lip*impulse;
  else if(role==2)col=vein*(.57+.53*impulse);
  else col=lerp(vein,lip,.24+.33*strobe)*impulse;
  if(soft && role>0)alpha*=.79;
}else if(role==4){
  col=lerp(vein,lip,.36+.25*flash);
  alpha=(1.-smoothstep(.08,.53,tFall))*.95;
}else{
  if(age>=1. || dt<=0.)return 0.;
  float2 q=UV*2.-1.;
  float slice=floor(age*48.);
  float phase=frac(sin(slice*12.84+h*52.)*1267.64);
  float pulse=smoothstep(.025,.13,age)*(1.-smoothstep(.53,1.,age));
  float x=q.x, y=q.y;
  col=lerp(vein,lip,.18+.67*phase);
  if(role==5){
     float bite=abs(y+.19*sin(7.*x+h*6.))+.86*abs(x);
     alpha=(1.-smoothstep(.46,.89,bite))*step(.12,phase)*pulse;
     col*=1.46;
  }else if(role==6){
     float bend=kind==0?abs(y+.36*abs(frac(1.75*x+phase)*2.-1.)-.18):abs(y+.26*sin(x*3.+h));
     float shape=kind==3?abs(x*.87)+bend:kind==4?x*x+1.5*bend*bend:abs(x*.73)+bend;
     alpha=(1.-smoothstep(.69,.925,shape))*pulse*(.4+.6*phase);
  }else if(role==7 || role==8){
     float seed=6.28318*h+slice*.086;
     float puff=length(q)+.102*sin(seed+q.x*11.)*cos(q.y*7.-seed)+.10*cos(8.*q.y+q.x*5.+seed);
     float holes=smoothstep(.07,.29,abs(sin(7.*x+seed)*sin(8.*y-seed))+.68-age);
     alpha=(1.-smoothstep(.21,.92,puff))*(.31+.69*holes)*pulse*(soft?.29:.36)*fog;
     col=role==8?float3(.37,.29,.20):float3(.043,.044,.072)+vein*(.018+.12*(1.-age));
     if(kind==2||kind==3)col+=float3(.17,.33,.46);
     if(kind==1)col+=float3(.7,.15,.018)*(1.-age);
  }else{
     float2 d=abs(q);
     float star=min(23.*d.x+d.y,18.*d.y+d.x);
     alpha=(1.-smoothstep(.13,1.,star))*pulse*step(.34,phase);
     col=lip*(1.32+phase);
  }
}
"""
    # Red-channel maps in UV space. Never let a map break the joint at U=1.
    if 'StrokeMask' in inputs:
        shader+="""
float strokeSource=Texture2DSampleLevel(StrokeMask,StrokeMaskSampler,1.-UV,.35).r;
col*=.78+.61*strokeSource;
if(role==6)alpha*=.58+.63*smoothstep(.04,.7,strokeSource);
"""
    if 'Cutout' in inputs:
        shader+="""
float cutSource=Texture2DSampleLevel(Cutout,CutoutSampler,1.-UV,.5).r;
float chipCover=smoothstep(.02,.43,cutSource+.33-.46*tFall);
alpha*=lerp(.36+.64*chipCover,1.,smoothstep(.88,.995,UV.x));
"""
    if 'Turbulence' in inputs:
        shader+="""
float2 grainUV=frac(UV*float2(1.38,1.83)+float2(.018,-.011)*draw+hit*.31);
float detailSource=Texture2DSampleLevel(Turbulence,TurbulenceSampler,grainUV,.6).r;
if(role==0)col+=vein*.041*smoothstep(.68,.76,detailSource);
else col*=.65+.83*detailSource;
"""
    if 'VaporDetail' in inputs:
        shader+="""
float cloudSource=Texture2DSampleLevel(VaporDetail,VaporDetailSampler,frac(UV*.83+float2(h,k)+age*float2(.07,.11)),.52).r;
alpha*=smoothstep(.02,.69,cloudSource+.21*detailSource-.33*age);
""".replace('.21*detailSource','.21*detailSource' if 'Turbulence' in inputs else '.1')
    if 'GlintMask' in inputs:
        shader+="""
float glintSource=Texture2DSampleLevel(GlintMask,GlintMaskSampler,UV,.2).r;
if(role==4)col*=1.+glintSource*.49;
else alpha=max(alpha,glintSource*(1.-age)*(.41+.59*strobe)*smoothstep(.01,.08,age));
"""
    if 'FlashMask' in inputs:
        shader+="""
float flashSource=Texture2DSampleLevel(FlashMask,FlashMaskSampler,UV,.3).r;
alpha=max(alpha,.67*flashSource*(1.-age)*smoothstep(.01,.09,age)*(.4+.6*strobe));
"""
    if 'CurrentSheet' in inputs:
        shader+="""
float pulsePage=t<b?fmod(draw+2.*hit,6.):min(5.,floor(tFall*6.));
float2 pulseUV=(float2(fmod(pulsePage,2.),floor(pulsePage*.5))+.016+.968*UV)/float2(2.,3.);
float3 field=Texture2DSampleLevel(CurrentSheet,CurrentSheetSampler,pulseUV,.12).rgb;
float strokeShape=smoothstep(.08,.67,field.g)*(1.-smoothstep(.06,.8,tFall));
if(role==0){
  alpha=max(alpha,strokeShape);
  col=lerp(col,soot,.88*strokeShape);
}else if(role==1){
  float fringe=max(0.,field.b-field.g*.85);
  alpha=max(alpha,fringe*.69*(1.-smoothstep(.12,.81,tFall)));
  col=lerp(col,vein,.56*smoothstep(.1,.65,fringe));
}else alpha*=.21+1.33*field.b;
"""
    if 'ForkSheet' in inputs:
        shader+="""
float branchPage=fmod(draw+3.*hit+(role==3?4.:0.),8.);
float2 bendUV=float2(UV.x,UV.y+.09*(2.*UV.x-1.)*sin(hit+2.1*role));
float2 forkUV=(float2(fmod(branchPage,2.),floor(branchPage*.5))+.018+.964*saturate(bendUV))/float2(2.,4.);
float2 bolt=Texture2DSampleLevel(ForkSheet,ForkSheetSampler,forkUV,.1).gb;
float forkTime=1.-smoothstep(.21,.84,tFall);
if(role==2){alpha=max(alpha*.68,bolt.x*forkTime);col=lerp(col,lip,bolt.x*.79);}
if(role==1)alpha*=.63+.37*bolt.y;
if(role==3)alpha=max(alpha,bolt.y*.71*forkTime);
"""
    if 'ArcSheet' in inputs:
        shader+="""
float flyPage=min(23.,floor(age*24.));
float2 arcUV=(float2(fmod(flyPage,4.),floor(flyPage/4.))+.015+.97*UV)/float2(4.,6.);
float2 arcShape=Texture2DSampleLevel(ArcSheet,ArcSheetSampler,arcUV,.3).gb;
float crackle=(1.-smoothstep(.46,1.,age))*smoothstep(.01,.13,age);
alpha=role==6?max(arcShape.x,arcShape.y*.46)*crackle:max(alpha*.57,arcShape.x*crackle);
col=lerp(vein,lip,arcShape.x);
"""
    return shader+'\nreturn float4(col*energy,saturate(alpha*LayerOpacity));\n'
