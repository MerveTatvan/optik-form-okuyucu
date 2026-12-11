import cv2, numpy as np, sys, itertools
inp, outp = sys.argv[1], sys.argv[2]
FORM = sys.argv[3] if len(sys.argv)>3 else "20"
W,H,m = (1240,1754,45) if FORM=="20" else (1500,1600,50)
EXP = (H-2*m)/(W-2*m)
img = cv2.imread(inp); imgW = img.shape[1]
gray = cv2.GaussianBlur(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY),(5,5),0)
th = cv2.adaptiveThreshold(gray,255,cv2.ADAPTIVE_THRESH_MEAN_C,cv2.THRESH_BINARY_INV,41,25)
cnts,_ = cv2.findContours(th,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)

def candidates(loose):
    asp = (0.5,2.0) if loose else (0.75,1.33)
    maxs = 36 if loose else 32
    bigfill = 0.65 if loose else 0.8
    c=[]
    for k in cnts:
        x,y,bw,bh=cv2.boundingRect(k)
        if not (9<=bw<=maxs and 9<=bh<=maxs and asp[0]<bw/bh<asp[1]): continue
        fill=cv2.contourArea(k)/(bw*bh)
        if bw>18 or bh>18:
            ap=cv2.approxPolyDP(k,0.05*cv2.arcLength(k,True),True)
            ok = len(ap)==4 and fill>=bigfill
        else:
            ok = fill>=0.6
        if not ok: continue
        roi=gray[y:y+bh,x:x+bw].mean()
        ring=gray[max(0,y-12):y+bh+12,max(0,x-12):x+bw+12].mean()
        if roi<170 and ring>roi+50: c.append((x+bw/2,y+bh/2))
    return c

def order(p):
    p=np.array(p,np.float32); s=p.sum(1); d=p[:,0]-p[:,1]
    return np.array([p[np.argmin(s)],p[np.argmax(d)],p[np.argmax(s)],p[np.argmin(d)]],np.float32)

def search(c, rtol, stol):
    best=None
    for comb in itertools.combinations(c,4):
        q=order(comb)
        if len({tuple(p) for p in q})<4: continue
        top,bot=np.linalg.norm(q[1]-q[0]),np.linalg.norm(q[2]-q[3])
        lef,rig=np.linalg.norm(q[3]-q[0]),np.linalg.norm(q[2]-q[1])
        if min(top,bot)<0.25*imgW or min(lef,rig)<0.25*imgW: continue
        ratio=(lef+rig)/(top+bot)
        sym=abs(top-bot)/max(top,bot)+abs(lef-rig)/max(lef,rig)
        if abs(ratio-EXP)>rtol or sym>stol: continue
        area=cv2.contourArea(q.reshape(-1,1,2))
        if best is None or area>best[0]: best=(area,q,ratio)
    return best

best=None; mode=None
for name,loose,rtol,stol in [("normal",False,0.15,0.3),("egik",True,0.4,0.4)]:
    c=candidates(loose)
    if len(c)>=4:
        b=search(c,rtol,stol)
        if b and (best is None or b[0]>1.3*best[0]): best=b; mode=name
if best is None: sys.exit('HATA: 4 kose karesi bulunamadi (kose duzeni uymuyor)')
area,src,ratio=best
print('mod',mode,'oran',round(ratio,3)); print(src)
pad=260 if FORM=="20" else 480
dst=np.array([(m+pad,m+pad),(W-m+pad,m+pad),(W-m+pad,H-m+pad),(m+pad,H-m+pad)],np.float32)
M=cv2.getPerspectiveTransform(src,dst)
cv2.imwrite(outp, cv2.warpPerspective(img,M,(W+2*pad,H+2*pad),borderMode=cv2.BORDER_REPLICATE))
