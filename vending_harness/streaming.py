"""Buffered, rate-limited terminal streams."""
from collections import deque
from time import monotonic
from rich.console import Console
from rich.text import Text

class StreamBuffer:
    def __init__(self,max_chars=3200): self.max_chars=max_chars; self.chunks=deque(); self.length=0
    def append(self,text):
        if not text: return
        self.chunks.append(text); self.length+=len(text)
        while self.length>self.max_chars and self.chunks:
            old=self.chunks.popleft(); self.length-=len(old)
    def __str__(self): return "".join(self.chunks)
    def tail(self,console:Console,lines=8):
        value=str(self)
        if not value: return Text()
        width=max(24,(console.size.width//2)-8); wrapped=Text(value).wrap(console,width=width)
        return Text("\n".join(line.plain for line in wrapped[-lines:]))

class StreamController:
    def __init__(self,refresh_interval=.06):
        self.response=StreamBuffer(); self.reasoning=StreamBuffer(); self.reflection=StreamBuffer(); self.refresh_interval=refresh_interval; self.last_refresh=0.0; self.refreshes=0
    def append(self,text,kind): getattr(self,kind).append(text)
    def ready(self,force=False):
        now=monotonic()
        if force or now-self.last_refresh>=self.refresh_interval: self.last_refresh=now; self.refreshes+=1; return True
        return False
