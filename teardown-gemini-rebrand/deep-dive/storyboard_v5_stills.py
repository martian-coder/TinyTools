import sys,glob;sys.argv=['x','/tmp/x.mp4','--scene','1'];sys.path.insert(0,'/home/user/TinyTools/teardown-gemini-rebrand/deep-dive')
import cv2,numpy as np,build_v5 as V
U='/root/.claude/uploads/3c22eb68-44ea-5ca6-86f4-bcbe2fe62fe0/';S='/tmp/claude-0/s/199483887476/scratchpad/sb/'
J={'pis':('7de78dac',[.6,1.6,3,4.6,6.5,8.5],(241,96,819,461)),
 'crk':('511b75a7',[12.6,14.5,17,20.5,22.5,23.6],(0,80,1137,640)),
 'dif':('511b75a7',[26.5,28,29.5],(0,0,1280,720)),
 'flu':('0beeade3',[1.0,2.6,3.6,4.8,5.6],(225,100,825,464)),
 'coo':('142d8910',[32.5,34.5,36,37.5,38.5,39.5],(0,0,1280,720)),
 'snd':('511b75a7',[32.5,33.5,35,36.5,38,39.5],(0,0,1280,720))}
star=np.zeros((720,1280),np.uint8);cv2.circle(star,(1160,600),34,255,-1)
def clean65(f,x,y,w,h):   # cursor, target ring and garbled engraving off the shaft
    z=f[y:y+h,x:x+w]; m=np.zeros(z.shape[:2],np.uint8); sx=w/930; P=lambda q:np.int32([[int(a*sx),int(b*sx)] for a,b in q])
    d=cv2.morphologyEx(cv2.cvtColor(z,cv2.COLOR_BGR2GRAY),cv2.MORPH_BLACKHAT,np.ones((11,11),np.uint8))
    for q in ([(535,190),(590,190),(590,262),(535,262)],[(245,292),(355,275),(365,310),(255,330)],[(258,340),(385,305),(392,345),(270,380)]): cv2.fillPoly(m,[P(q)],1)
    b=((d>9)&(m>0)).astype(np.uint8); b=cv2.dilate(b,np.ones((5,5),np.uint8)); z[:]=cv2.inpaint(z,b,4,cv2.INPAINT_TELEA); return f
def unstar(f):   # real floor from just beside the star, matched to the light around it
    x,y,r=1160,600,36; m=np.zeros((720,1280),np.uint8);cv2.circle(m,(x,y),r,255,-1); a=cv2.GaussianBlur(m.astype(np.float32)/255,(0,0),4)[...,None]
    F=f.astype(np.float32); don=np.roll(F,(0,84),(0,1)); k=1-cv2.dilate(m,np.ones((9,9)))/255.; bl=lambda z:cv2.GaussianBlur(z,(0,0),26); n=bl(k)+1e-3
    low=np.dstack([bl(F[...,c]*k)/n for c in range(3)]); dl=cv2.GaussianBlur(don,(0,0),26); return np.clip(F*(1-a)+(low+don-dl)*a,0,255).astype(np.uint8)
for k,(f,ts,(x,y,w,h)) in J.items():
    c=cv2.VideoCapture(glob.glob(U+f+'*')[0]);o=[]
    for t in ts:
        c.set(1,int(t*24));fr=c.read()[1]
        if x+w>1126 and k!='flu': fr=unstar(fr)
        if k=='pis' and t==6.5: fr=clean65(fr,x,y,w,h)
        g=V.grade(cv2.resize(fr[y:y+h,x:x+w],(1920,1080),interpolation=cv2.INTER_LANCZOS4),'');cv2.imwrite(f'{S}{k}_{t}.png',g)
        z=cv2.resize(g,(640,360),interpolation=cv2.INTER_AREA);cv2.putText(z,f'{k} {t}',(5,350),0,.7,(0,255,255),2);o.append(z)
    while len(o)%6:o.append(o[0]*0)
    J[k]=np.hstack(o)
cv2.imwrite(S+'foot.jpg',cv2.resize(np.vstack(list(J.values())),None,fx=.55,fy=.55,interpolation=cv2.INTER_AREA))
