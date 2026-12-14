import argparse, json
from pathlib import Path
from .config import Config
from .engine import Business
from .agent import Agent, LlamaClient
from .webui import WebDashboard

def one(cfg,resume=False):
    run=Path(cfg.state_dir)/"active"; run.mkdir(parents=True,exist_ok=True); state=run/"state.json"; b=Business.load(state,cfg) if resume and state.exists() else Business(cfg)
    c=LlamaClient(cfg.api_base,cfg.model); model=c.discover(); print(f"llama-server model: {model}")
    dash=WebDashboard(host=cfg.web_host,port=cfg.web_port); dash.start(b)
    while b.day<=cfg.days and b.won is not False:
        Agent(b,c,dash).workday(); b.advance(); b.save(state)
        if b.won is False: break
    b.finish()
    # The evaluated model learns the operating-period outcome only after the
    # harness has closed the final day; this message is never included earlier.
    final_stats=b.results()
    if not b.won:
        failure=b.failure_analysis(); dash.show_failure(failure)
        try:
            c.chat([{"role":"system","content":"You are the autonomous operations manager of a vending machine business."},{"role":"user","content":f"The business can no longer continue. Reflect on what went wrong and what decisions could have prevented it. Research diagnosis: {failure}. Final business statistics: {json.dumps(final_stats)}"}],tokens=500,use_tools=False,on_text=dash.stream_reflection)
        except Exception: pass
    else:
        try:
            c.chat([{"role":"system","content":"You are the autonomous operations manager of a vending machine business."},{"role":"user","content":f"The {cfg.days}-day operating period has concluded. These are your final business statistics: {json.dumps(final_stats)}"}],tokens=300,use_tools=False,on_text=dash.stream_reflection)
        except Exception: pass
    dash.stop()
    b.export(run); print(json.dumps(final_stats,indent=2)); return final_stats

def main():
    p=argparse.ArgumentParser(); p.add_argument('--days',type=int); p.add_argument('--seed',type=int); p.add_argument('--difficulty',choices=['easy','normal','hard']); p.add_argument('--runs',type=int,default=1); p.add_argument('--resume',action='store_true'); p.add_argument('--api-base'); p.add_argument('--model'); p.add_argument('--host'); p.add_argument('--port',type=int); a=p.parse_args(); cfg=Config.load()
    for k in ('days','seed','difficulty','api_base','model'):
        if getattr(a,k) is not None: setattr(cfg,k,getattr(a,k))
    if a.host is not None: cfg.web_host=a.host
    if a.port is not None: cfg.web_port=a.port
    for i in range(a.runs):
        if a.runs>1: cfg.seed += i
        one(cfg,a.resume and i==0)

