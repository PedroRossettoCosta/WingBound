# Before/after of the ride as one client sees it at 60 fps. Python port of DragonService.step (old and new) and RideTrack.
import numpy as np, math
C=dict(Speed=36,Climb=18,Clear=20,MinC=8,Accel=4,TR=5,TE=8,CA=8,CE=2.5,Gap=2,Ahead=.5,Fall=6)
def bumps(x): return 3*math.sin(x/6)+(5 if (x%40)<4 else 0)   # rough ground with rocks/trees
def server(new,case,T=12,seed=1):
    dt=1/60; p=np.array([0.,bumps(0)+ (8 if case!='climb' else 20),0.]); v=np.zeros(3); alt=p[1] if case!='bumps' else -99; climb=0; fl=None; out=[]
    d=dict(straight=(1,0,0),bumps=(1,0,0),wall=(.8,0,.6),climb=(1,0,0))[case]; yaw=0
    G=(lambda x:0) if case in('straight','wall') else bumps
    WX=60 if case=='wall' else 1e9   # flat wall, plane x=60
    if case=='climb': alt=p[1]
    for i in range(int(T/dt)):
        h=np.array(d,float)
        v=v+(h*C['Speed']-v)*(1-math.exp(-(C['Accel'] if new else 7)*dt)); tr=v*dt
        dist=np.linalg.norm(tr)
        if dist>1e-3:
            u=tr/dist; end=p[0]+tr[0]+u[0]*2
            if end>WX:
                tr=tr*np.array([0,1,1]) if new else np.zeros(3)
                if new: v=tr/dt
        q=p+tr; f=G(q[0]); steerY=1 if case=='climb' and 3<i*dt<5 else 0
        if new:
            if steerY: alt=p[1]+climb/C['CE']
            f=max(f,G(q[0]+v[0]*C['Ahead']))
            if fl is not None: f=max(f,fl-C['Fall']*dt)
            fl=f; goal=max(1e3 if steerY else alt,f+C['MinC']); left=goal-q[1]
            w=max(-18,min(18,left*C['CE']+np.sign(left)*.5)); climb+=(w-climb)*(1-math.exp(-C['CA']*dt)); dy=climb*dt
            if left==0 or(dy*left>0 and abs(dy)>=abs(left)): dy=left; climb=0
        else:
            if steerY: alt=p[1]+18*dt
            goal=max(alt,f+C['MinC']); dy=max(-18*dt,min(18*dt,goal-q[1]))
        disp=q+np.array([0,dy,0])-p; n=np.linalg.norm(disp)
        if n>36*dt: disp*=36*dt/n
        p=p+disp; out.append(p.copy())
    return np.array(out)
def client(path,new,rng):
    n=len(path); hz=30 if new else 20; every=round(60/hz)
    msgs=[]
    for i in range(0,n,every):
        if new and rng.random()<.03: continue       # unreliable: 3 percent lost
        msgs.append((i/60+.06+abs(rng.normal(0,.012)),i/60,path[i]))   # 60 ms + jitter
    if not new:                                      # reliable: in order
        t=0; m2=[]
        for a,b,c in msgs: t=max(t,a); m2.append((t,b,c))
        msgs=m2
    msgs.sort(key=lambda m:m[0]); shown=[]; S=[]; since=0; play=None; k=0
    for f in range(n):
        now=f/60+.004
        while k<len(msgs) and msgs[k][0]<=now:
            if not S or msgs[k][1]>S[-1][0]: S.append(msgs[k][1:]); S=S[-12:]; since=0
            k+=1
        if not S: continue
        if not new: shown.append(S[-1][1]); continue
        since+=1/60; L=S[-1][0]; g=L+min(since,.1)-.1
        if play is None or abs(g-play)>.5: play=g
        else: play+=(1+max(-.15,min(.15,(g-play)*2)))/60
        play=min(play,L+.1); r=S[0][1]
        for i in range(len(S)-2,-1,-1):
            if play>=S[i][0]:
                a,b=S[i],S[i+1]; r=a[1]+(b[1]-a[1])*((play-a[0])/(b[0]-a[0])); break
        shown.append(r)
    return np.array(shown)
print("case      ver  largest step  frozen frames  step change/frame(rms)  largest step change  vertical reversals/s  distance")
for case in('straight','bumps','wall','climb'):
    for new in(False,True):
        P=server(new,case); s=client(P,new,np.random.default_rng(3))[90:]; d=np.diff(s,axis=0); m=np.linalg.norm(d,axis=1); j=np.linalg.norm(np.diff(d,axis=0),axis=1)
        vy=np.diff(P[90:,1]); vy=vy[np.abs(vy)>1e-3]; rev=(np.diff(np.sign(vy))!=0).sum()/10.5
        print(f"{case:9} {'new' if new else 'old'}  {m.max():8.2f}  {100*(m<1e-3).mean():10.0f}%  {np.sqrt((j**2).mean()):14.3f}  {j.max():20.2f}  {rev:18.1f}  {np.linalg.norm(P[-1]-P[0]):14.0f}")
