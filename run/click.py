import ctypes as C,sys,time
X=C.CDLL('libX11.so.6');T=C.CDLL('libXtst.so.6')
X.XOpenDisplay.restype=C.c_void_p
d=C.c_void_p(X.XOpenDisplay(None)); assert d.value
T.XTestFakeMotionEvent(d,-1,int(sys.argv[1]),int(sys.argv[2]),0);X.XSync(d,0);time.sleep(.3)
for p in(1,0): T.XTestFakeButtonEvent(d,1,p,0);X.XSync(d,0);time.sleep(.1)
