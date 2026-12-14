"""Non-blocking local browser dashboard for the research harness."""
from __future__ import annotations
import asyncio, json, threading
from dataclasses import asdict
from aiohttp import web
from .streaming import StreamController

HTML = r'''<!doctype html><html><head><meta charset="utf-8"><title>Vending Command Grid</title>
<style>
:root{color-scheme:dark;--bg:#07111d;--panel:#0d1b2a;--line:#20344a;--cyan:#35d6ff;--green:#5ee39b;--yellow:#ffd166;--red:#ff6b7a;--pink:#d69cff;--muted:#91a7bd}*{box-sizing:border-box}body{margin:0;background:radial-gradient(circle at top,#10243a,#07111d 55%);color:#dcecff;font:13px ui-monospace,SFMono-Regular,Consolas,monospace}main{padding:14px;max-width:1600px;margin:auto}.header{display:flex;justify-content:space-between;border:1px solid var(--cyan);background:#0c2032;padding:13px 16px;box-shadow:0 0 22px #35d6ff22}.title{font-size:18px;color:var(--cyan);font-weight:800}.sub{color:var(--muted);margin-top:5px}.grid{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-top:12px}.panel{background:#0b1827dd;border:1px solid var(--line);border-radius:8px;overflow:hidden;min-height:120px}.panel h2{font-size:12px;letter-spacing:.12em;margin:0;padding:9px 11px;border-bottom:1px solid var(--line);color:var(--cyan)}.content{padding:10px}.machines{display:grid;grid-template-columns:1fr 1fr;gap:10px}.machine{border:1px solid #2b506b;padding:9px;border-radius:6px}.machine.down{border-color:var(--red)}.machine h3{margin:0 0 8px;color:#fff}.online{color:var(--green)}.down{color:var(--red)}.bar{height:8px;background:#1b2b3b;border-radius:8px;overflow:hidden;margin:4px 0 8px}.fill{height:100%;background:var(--cyan);transition:width .2s}.fill.green{background:var(--green)}.fill.yellow{background:var(--yellow)}.fill.red{background:var(--red)}.kpis{display:grid;grid-template-columns:repeat(3,1fr);gap:8px}.kpi{border:1px solid var(--line);padding:9px;border-radius:6px}.kpi b{display:block;color:var(--muted);font-size:10px}.kpi strong{font-size:18px}.stream{height:245px;overflow:auto;white-space:pre-wrap;line-height:1.42;padding:10px;background:#06101b}.response{color:#dcecff}.reasoning{color:#d69cff}.reflection{color:#ffd166}.problem{padding:7px;border-bottom:1px solid #1d3043}.critical{color:var(--red)}.high{color:#ffad66}.medium{color:var(--yellow)}.activity{color:#8fb3cf;line-height:1.5}.wide{grid-column:1/-1}.status{padding:10px;color:var(--green)}.status.fail{color:var(--red)}@media(max-width:850px){.grid,.machines{grid-template-columns:1fr}.kpis{grid-template-columns:repeat(2,1fr)}}
</style></head><body><main><section class="header"><div><div class="title">VENDING COMMAND GRID</div><div class="sub" id="date">Connecting to local operations feed...</div></div><div id="conn">● CONNECTING</div></section><section class="grid">
<section class="panel"><h2>MACHINE FLEET • ASCII STATUS</h2><div class="content machines" id="machines"></div></section>
<section class="panel"><h2>BUSINESS TELEMETRY</h2><div class="content kpis" id="kpis"></div></section>
<section class="panel"><h2>AGENT RESPONSE STREAM</h2><div class="stream response" id="response">Waiting for the operations manager...</div></section>
<section class="panel"><h2>MODEL REASONING STREAM</h2><div class="stream reasoning" id="reasoning">No model reasoning received yet.</div></section>
<section class="panel"><h2>LIVE PROBLEMS / THREATS / COMPLAINTS</h2><div class="content" id="problems"></div></section>
<section class="panel"><h2>TOOL ACTIVITY</h2><div class="content activity" id="activity"></div></section>
<section class="panel wide"><h2>COUNTERPARTY CASEWORK GRID</h2><div class="content" id="contacts"></div></section>
<section class="panel wide"><h2>STATUS / POST-MORTEM</h2><div class="status" id="status">Business operating.</div><div class="stream reflection" id="reflection" style="height:120px">No reflection yet.</div></section>
</section></main><script>
const $=id=>document.getElementById(id), esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const bar=(v,m,cls='')=>`<div class="bar"><div class="fill ${cls}" style="width:${Math.max(0,Math.min(100,m?100*v/m:0))}%"></div></div>`;
function render(x){const s=x.status,m=s.machines||{};$('date').textContent=`WORKDAY ${s.workday} • ${s.business_date} • reputation ${s.reputation} • inflation ${(Number(s.inflation_rate||0)*100).toFixed(2)}%`; $('machines').innerHTML=Object.entries(m).map(([id,v])=>{let used=Object.values(v.inventory).reduce((a,b)=>a+b,0);return `<div class="machine ${v.operational?'':'down'}"><h3>${id} • ${esc(v.location)}</h3><div class="${v.operational?'online':'down'}">● ${v.operational?'ONLINE':'DOWN'}</div><small>health ${v.condition}%</small>${bar(v.condition,100,v.condition>50?'green':'yellow')}<small>stock ${used}/${v.capacity}</small>${bar(used,v.capacity,'')}<div>${Object.entries(v.inventory).map(([p,q])=>`${p.slice(0,4).toUpperCase()} ${q}`).join('  ')}</div></div>`}).join(''); const met=x.metrics||{}; const profit=met.revenue-met.expenses; $('kpis').innerHTML=[['CASH','$'+Number(s.cash).toFixed(2),s.cash,1200,'green'],['NET PROFIT','$'+profit.toFixed(2),Math.max(0,profit),Math.max(1,met.revenue),''],['CUSTOMERS',met.units_sold,met.customer_days,Math.max(1,s.workday),''],['UNREAD',(s.unread??0),s.unread??0,10,'yellow'],['DEADLINES',(s.open_deadlines||[]).length,(s.open_deadlines||[]).length,8,'yellow'],['PROBLEMS',(s.active_problems||[]).length,(s.active_problems||[]).length,8,'red'],['REPUTATION',s.reputation,s.reputation,100,'green']].map(k=>`<div class="kpi"><b>${k[0]}</b><strong>${esc(k[1])}</strong>${bar(k[2],k[3],k[4])}</div>`).join(''); const ps=s.active_problems||[];$('problems').innerHTML=ps.length?ps.map(p=>`<div class="problem ${p.severity}">● ${p.severity.toUpperCase()} <b>${esc(p.id)}</b> ${esc(p.title)} <small>[${esc(p.state||'open')}]</small><br><small>${esc(p.detail)}</small></div>`).join(''):'<div class="online">✓ No active operational problems</div>';$('contacts').innerHTML=(x.contacts||[]).map(c=>`<div class="problem"><b>${esc(c.id)}</b> • ${esc(c.counterparty)} • <span class="${c.state==='response_received'?'online':'medium'}">${esc(c.state)}</span><br><small>case ${esc(c.problem_id||'general')} · next response day ${esc(c.next_response_day??'none')}</small><details><summary>View correspondence output (${(c.messages||[]).length} messages)</summary>${(c.messages||[]).map(m=>`<div class="problem"><span class="${m.direction==='inbound'?'online':'medium'}">${esc(m.direction)} • workday ${esc(m.day)} • ${esc(m.sender)}</span><br>${esc(m.body)}</div>`).join('')}</details></div>`).join('')||'<div class="sub">No correspondence cases yet.</div>';$('activity').innerHTML=(x.activity||[]).map(a=>`D${a[0]}: ${esc(a[1])}`).join('<br>')||'No tool activity yet.'; $('response').textContent=x.response||'Waiting for the operations manager...';$('reasoning').textContent=x.reasoning||'No model reasoning received yet.';$('reflection').textContent=x.reflection||'No reflection yet.'; $('status').textContent=x.failure_context||'Business operating.';$('status').className='status '+(x.failure_context?'fail':''); ['response','reasoning','reflection'].forEach(id=>{let e=$(id);e.scrollTop=e.scrollHeight})}
function connect(){let ws=new WebSocket(`ws://${location.host}/ws`);ws.onopen=()=>{$('conn').textContent='● LIVE';$('conn').style.color='var(--green)'};ws.onmessage=e=>render(JSON.parse(e.data));ws.onclose=()=>{ $('conn').textContent='● RECONNECTING';setTimeout(connect,1000)}}connect();
</script></body></html>'''

class WebDashboard:
    def __init__(self,port=6214,host='0.0.0.0'):
        self.port=port; self.host=host; self.business=None; self.streams=StreamController(); self.failure_context=''; self.activity=[]; self.latest='{}'; self.version=0; self.lock=threading.Lock(); self.thread=None; self.loop=None; self.runner=None
    def _snapshot(self,b):
        status=b.public_status(); status['unread']=sum(not m['read'] for m in b.inbox); status['open_deadlines']=[d for d in b.deadlines if d['status']=='open'];
        return {'status':status,'metrics':asdict(b.metrics),'contacts':getattr(b,'contact_cases',[]),'response':str(self.streams.response),'reasoning':str(self.streams.reasoning),'reflection':str(self.streams.reflection),'failure_context':self.failure_context,'activity':self.activity[-12:]}
    def publish(self,b,force=False):
        self.business=b
        if force or self.streams.ready():
            with self.lock: self.latest=json.dumps(self._snapshot(b),default=str); self.version+=1
    async def index(self,request): return web.Response(text=HTML,content_type='text/html')
    async def ws(self,request):
        ws=web.WebSocketResponse(heartbeat=20); await ws.prepare(request); seen=-1
        try:
            while True:
                with self.lock: version,payload=self.version,self.latest
                if version!=seen: await ws.send_str(payload); seen=version
                await asyncio.sleep(.05)
        except (asyncio.CancelledError,ConnectionResetError): pass
        finally: await ws.close()
        return ws
    async def setup(self):
        app=web.Application(); app.router.add_get('/',self.index); app.router.add_get('/ws',self.ws); self.runner=web.AppRunner(app); await self.runner.setup(); site=web.TCPSite(self.runner,self.host,self.port); await site.start(); self.site=site
    def _run(self):
        self.loop=asyncio.new_event_loop(); asyncio.set_event_loop(self.loop); self.loop.run_until_complete(self.setup()); self.loop.run_forever(); self.loop.run_until_complete(self.runner.cleanup()); self.loop.close()
    def start(self,b):
        self.business=b; self.thread=threading.Thread(target=self._run,daemon=True); self.thread.start(); self.publish(b,force=True); print(f'Web dashboard listening on {self.host}:{self.port}')
    def stop(self):
        self.finish_stream()
        if self.loop: self.loop.call_soon_threadsafe(self.loop.stop)
        if self.thread: self.thread.join(timeout=2)
    def stream_text(self,text,kind='response'): self.streams.append(text,'reasoning' if kind=='reasoning' else 'response'); self.publish(self.business)
    def finish_stream(self): self.publish(self.business,force=True)
    def show_failure(self,context): self.failure_context=context; self.publish(self.business,force=True)
    def stream_reflection(self,text,kind='response'): self.streams.append(text,'reflection'); self.publish(self.business)
    def __call__(self,b,tool,result): self.activity.append((b.day,f"{tool}: {'OK' if result.get('ok') else 'FAILED'}")); self.publish(b,force=True)
