import time
end=time.monotonic()+15
x=1
while time.monotonic()<end: x=(x*1664525+1013904223)&0xffffffff
