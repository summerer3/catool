from pathlib import Path
import math
from PIL import Image, ImageDraw, ImageFont
import imageio_ffmpeg

root = Path(__file__).parent
hero = Image.open(root/'Milo.png').convert('RGB').resize((540,420))
font = {i: ImageFont.truetype('/System/Library/Fonts/Hiragino Sans GB.ttc',i) for i in (23,28,36,50)}
ink='#13304b'
blue='#94bdfa'
orange='#ffae57'
mint='#7bdaca'
paper='#f5f8fc'
lessons=[
    ('先做一套试装','A 主机  × 1    /    B 辅机  × 3','先只印两个轮子，试轴与轴承。','尺寸合适后，再印壳体和底板。'),
    ('装辅机轮','侧剖示意  /  从两面压入','中间放 4 mm 隔套，再装上轴承。','只压外圈；上下各垫 1 mm。'),
    ('装主机轮','先断电  /  轴朝上','电机从壳内推到顶，固定机身。','对齐 D 形平面，轮底留 1 mm。'),
    ('接电源与控制线','断电焊接  /  按板上丝印','驱动板需自带唤醒上拉。','按键接 GP16 和 GND，不接 5V。'),
    ('装底座','四台相同  /  示意未画电路','吸盘螺柱穿过底板，内侧锁紧。','电线避开螺柱，拧入四角自攻钉。'),
    ('沿外侧绕一圈','先用无挂件的光滑闭环','先吸住三台，最后移动第四台。','仅消除松垂；不可交叉或拉满。'),
    ('单键试车','先空载，再装绳  /  不带猫','长按 1.2 秒后松开，低档起动。','短按换档，长按停；两分钟自停。'),
    ('收纳前先断电','拉插头，不拉线','等轮停稳，先松开一台再取绳。','卷绳入盒，检查磨损，远离宠物。')]
writer=imageio_ffmpeg.write_frames(str(root/'操作演示.mp4'),(1280,720),fps=12,codec='libx264',quality=8)
writer.send(None)
for k,(title,sub,line1,line2) in enumerate(lessons):
    for frame in range(96):
        t=frame/96
        p=min(1,t*1.6)
        im=Image.new('RGB',(1280,720),paper)
        d=ImageDraw.Draw(im)
        def text(x,y,msg,n=28,c=ink):
            d.text((x,y),msg,font=font[n],fill=c,anchor='lm')
        def rect(x,y,w,h,c,r=10):
            d.rounded_rectangle((x,y,x+w,y+h),radius=r,fill=c)
        def dot(x,y,r,c):
            d.ellipse((x-r,y-r,x+r,y+r),fill=c)
        text(60,58,'MILO    /    0%d   —   08      结构动画 · 非实拍'%(k+1),23)
        text(60,205,title,50)
        text(60,290,sub,28)
        text(60,400,line1)
        text(60,455,line2)
        rect(60,618,1160,5,'#deebf6')
        rect(60,618,1160*(k+t)/8,5,ink)
        text(60,663,'台架原型   /   无防缠绕检测   /   卡住立即拔电',23)
        if k==0:
            im.paste(hero,(660,130))
        elif k==1:
            rect(735,442,400,32,blue)
            for x in [755,997]:
                rect(x,260,118,170,ink)
            rect(921,320,28,50,mint,2)
            for y in [260-110*(1-p),370+5*(1-p)]:
                rect(875,y,120,60,orange,3)
                rect(927,y,16,60,paper,0)
            for y in [248,430]:
                rect(905,y,60,12,mint,2)
            text(735,525,'橙：624ZZ     绿：内圈垫套',23)
        elif k==2:
            rect(730,320,420,35,blue)
            rect(902,270,76,50,paper,0)
            y=355+86*(1-p)
            rect(880,y,120,120,ink)
            rect(925,y-90,30,90,orange,1)
            y=193-90*(1-max(0,2*p-1))
            rect(790,y,300,117,mint)
            rect(925,y+67,30,50,orange,1)
            text(760,590,'轴伸 10 mm   /   有效插入约 5 mm',23)
        elif k==3:
            for i,(a,b) in enumerate([('VBUS','VM'),('GND','GND'),('GP14','AIN1'),('GP15','AIN2'),('AOUT1 / 2','电机两线'),('GP16','按键 → GND')]):
                y=135+i*75
                text(664,y,a)
                text(1010,y,b)
                d.line((835,y,835+145*max(0,min(1,t*8-i)),y),fill=[orange,ink,blue,blue,mint,mint][i],width=8)
        elif k==4:
            rect(740,165,400,220,blue)
            rect(782,210,316,180,paper)
            y=385+(1-p)*100
            rect(740,y,400,25,ink)
            rect(929,y-36,22,86,orange)
            rect(910,y-25,60,25,ink)
            d.polygon([(920,y+38),(960,y+38),(1070,y+92),(810,y+92)],fill=mint)
            for x in (760,1120):
                rect(x-6,y-45+(1-p)*100,12,70,orange)
        elif k==5:
            for x in (730,1120):
                for y in (190,470):
                    rect(x-64,y-64,128,128,blue if x==730 and y==470 else mint)
                    dot(x,y,45,ink)
            pts=[(730,515)]
            for j,(x,y) in enumerate([(1120,470),(1120,190),(730,190),(730,470)]):
                for step in range(13):
                    angle=math.pi/2*(1-j-step/12)
                    pts.append((x+45*math.cos(angle),y+45*math.sin(angle)))
            for i,(a,b) in enumerate(zip(pts,pts[1:])):
                q=min(1,max(0,(len(pts)-1)*p-i))
                d.line((a,(a[0]+q*(b[0]-a[0]),a[1]+q*(b[1]-a[1]))),fill=orange,width=9)
        elif k==6:
            stage=min(4,int(t*5))
            dot(921,304,153,blue)
            dot(921,304,126,ink)
            text(822,305,['长按启动','一档 45%','二档 65%','三档 85%','长按停止'][stage],36,'white')
            dot(921+142*math.cos(t*26),304+142*math.sin(t*26),9,orange)
            text(780,540,'百分比为 PWM 占空比',23)
        else:
            rect(690,260,165,114,blue)
            x=855+140*p
            rect(x,296,70,42,ink)
            rect(x+65,280,110,74,orange)
            text(745,440,'拔电 → 松绳 → 收纳',36)
        writer.send(im.tobytes())
writer.close()
