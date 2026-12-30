import struct,zlib,sys
d=open('@HOME@/run/fb/Xvfb_screen0','rb').read()
h=struct.unpack('>25I',d[:100]); hs,w,ht,bpl,nc=h[0],h[4],h[5],h[12],h[19]
o=hs+nc*12; rows=bytearray()
for y in range(ht):
    r=d[o+y*bpl:o+y*bpl+w*4]; b=bytearray(w*3); b[0::3]=r[2::4]; b[1::3]=r[1::4]; b[2::3]=r[0::4]; rows+=b'\0'+b
c=lambda t,x: struct.pack('>I',len(x))+t+x+struct.pack('>I',zlib.crc32(t+x))
sys.stdout.buffer.write(b'\x89PNG\r\n\x1a\n'+c(b'IHDR',struct.pack('>IIBBBBB',w,ht,8,2,0,0,0))+c(b'IDAT',zlib.compress(bytes(rows)))+c(b'IEND',b''))
