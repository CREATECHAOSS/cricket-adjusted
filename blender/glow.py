import sys, numpy as np
from PIL import Image, ImageFilter
a=Image.open(sys.argv[1]).convert('RGB'); w=a.width; f=np.asarray(a).astype(float)/255
hot=f*np.clip((f.max(2,keepdims=True)-0.62)/0.38,0,1)
h=Image.fromarray((hot*255).astype('uint8')); g=sum(k*np.asarray(h.filter(ImageFilter.GaussianBlur(w*r))).astype(float)/255 for r,k in ((.006,.3),(.02,.32),(.055,.35)))
o=1-(1-f)*(1-np.clip(g,0,1)*.75)
y,x=np.mgrid[-1:1:o.shape[0]*1j,-1:1:o.shape[1]*1j]; o*=(1-.28*np.clip((x*x+y*y)/2,0,1))[...,None]
Image.fromarray((np.clip(o,0,1)*255).astype('uint8')).save(sys.argv[2])
