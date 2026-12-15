from PIL import Image,ImageDraw
s=4
im=Image.new("RGBA",(256*s,)*2)
mask=Image.new("L",im.size)
ImageDraw.Draw(mask).rounded_rectangle((8*s,8*s,248*s,248*s),54*s,255)
grad=Image.linear_gradient("L").resize(im.size)
im.paste(Image.composite(Image.new("RGB",im.size,"#0955da"),Image.new("RGB",im.size,"#51c5ff"),grad),mask=mask)
d=ImageDraw.Draw(im)
def rect(x,y,w,h,r,c):
    d.rounded_rectangle((x*s,y*s,(x+w)*s,(y+h)*s),r*s,c)
rect(63,44,126,174,17,"#186dde")
rect(63,40,126,174,17,"white")
for y,w in [(72,79),(98,57),(124,37),(150,27)]:
    rect(85,y,w,10,5,"#5baafa")
d.line((174*s,174*s,207*s,207*s),"#103881",19*s)
rect(197,197,19,19,10,"#103881")
rect(108,108,84,84,42,"#103881")
rect(120,120,60,60,30,"#e1f6ff")
rect(133,145,34,10,5,"#228efa")
im=im.resize((256,256),Image.Resampling.LANCZOS)
im.save("icon.png")
im.save("icon.ico",sizes=[(n,n) for n in (16,20,24,32,40,48,64,128,256)])
