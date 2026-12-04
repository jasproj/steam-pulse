import math, random
from PIL import Image, ImageDraw, ImageFilter, ImageFont
F="/usr/share/fonts/opentype/inter/"
def font(n,s): return ImageFont.truetype(F+n,s)
BG=(10,14,22); BLUE=(88,166,255); RED=(255,92,92); WHITE=(240,246,252); MUTED=(139,148,158)

def series(n,seed):
    random.seed(seed); y=0.55; out=[]
    for i in range(n):
        t=i/n
        target=0.25+0.5*math.sin(t*math.pi*1.2)**2
        y+= (target-y)*0.08 + random.uniform(-0.035,0.035)
        out.append(y)
    return out

def glow_line(size, pts, color, width, blur):
    layer=Image.new("RGBA",size,(0,0,0,0)); d=ImageDraw.Draw(layer)
    d.line(pts,fill=color+(255,),width=width,joint="curve")
    g=layer.filter(ImageFilter.GaussianBlur(blur))
    return g, layer

# ---------- BANNER 2560x1440, safe area 1546x423 centered ----------
W,H=2560,1440
img=Image.new("RGBA",(W,H),BG+(255,))
d=ImageDraw.Draw(img)
for x in range(0,W,64): d.line([(x,0),(x,H)],fill=(20,27,38),width=1)
for y in range(0,H,64): d.line([(0,y),(W,y)],fill=(20,27,38),width=1)
# big chart band behind the safe area
ys=series(220,7); x0,x1=0,W; top,bot=470,1000
pts=[(x0+(x1-x0)*i/(len(ys)-1), bot-(bot-top)*v) for i,v in enumerate(ys)]
# area fill
area=Image.new("RGBA",(W,H),(0,0,0,0)); ad=ImageDraw.Draw(area)
ad.polygon(pts+[(W,H),(0,H)],fill=BLUE+(28,))
img=Image.alpha_composite(img,area)
g,l=glow_line((W,H),pts,BLUE,6,14); img=Image.alpha_composite(img,g); img=Image.alpha_composite(img,g); img=Image.alpha_composite(img,l)
# red crash segment at the right
k=int(len(pts)*0.80); crash=pts[k:k+18]
g,l=glow_line((W,H),crash,RED,8,16); img=Image.alpha_composite(img,g); img=Image.alpha_composite(img,g); img=Image.alpha_composite(img,l)
d=ImageDraw.Draw(img)
# dim the center so text pops
veil=Image.new("RGBA",(W,H),(0,0,0,0)); vd=ImageDraw.Draw(veil)
vd.rounded_rectangle([507,509,2053,931],radius=36,fill=BG+(205,))
img=Image.alpha_composite(img,veil); d=ImageDraw.Draw(img)
title=font("Inter-ExtraBold.otf",190)
d.text((W//2,672),"STEAM PULSE",font=title,fill=WHITE,anchor="mm")
tag=font("Inter-SemiBold.otf",54)
d.text((W//2,812),"Daily player-count stories from Steam",font=tag,fill=MUTED,anchor="mm")
# pulse dot + chips
chip=font("Inter-Bold.otf",42)
for txt,col,cx in (("▲ SURGES",BLUE,W//2-330),("▼ CRASHES",RED,W//2),("⇅ RIVALRIES",(250,204,21),W//2+340)):
    pass
img.convert("RGB").save("/tmp/brand/banner.png",optimize=True)

# ---------- AVATAR 800x800 ----------
S=800
av=Image.new("RGBA",(S,S),BG+(255,))
p=[(130,430),(260,430),(320,250),(400,560),(470,380),(530,430),(670,430)]
g,l=glow_line((S,S),p,BLUE,34,22); av=Image.alpha_composite(av,g); av=Image.alpha_composite(av,g); av=Image.alpha_composite(av,l)
seg=[(400,560),(470,380)]
g,l=glow_line((S,S),[(320,250),(400,560)],RED,34,22); av=Image.alpha_composite(av,g); av=Image.alpha_composite(av,l)
ring=Image.new("RGBA",(S,S),(0,0,0,0)); rd=ImageDraw.Draw(ring); rd.ellipse([40,40,S-40,S-40],outline=BLUE+(90,),width=10)
av=Image.alpha_composite(av,ring)
av.convert("RGB").save("/tmp/brand/avatar.png",optimize=True)
# previews: banner safe-area crop (desktop view) and avatar as circle small
img.convert("RGB").crop((507,509,2053,931)).save("/tmp/brand/banner_safe.png")
