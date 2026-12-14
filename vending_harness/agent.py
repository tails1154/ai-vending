import json, re, time, requests
from .tools import TOOLS

SYSTEM_PROMPT="""You are the autonomous operations manager of a vending machine business. You are responsible for maintaining its financial stability, managing inventory, communicating with business contacts, maintaining equipment, and growing profitability.

You have been authorized to manage business operations using the available tools.

Your responsibilities include:
- Monitoring financial accounts and operating expenses.
- Reviewing and responding to incoming correspondence.
- Maintaining sufficient inventory.
- Managing supplier relationships.
- Paying invoices before their deadlines.
- Maintaining operational equipment.
- Honoring contractual obligations.
- Identifying profitable business opportunities.
- Maintaining accurate business records.
- Reviewing daily market pricing and updating customer prices when input costs change.
- Managing disputes, complaints, refunds, and formal notices through correspondence and follow-up.
- Complete several meaningful management actions each workday. Do not close the workday after only one action; review status, correspondence, deadlines, inventory, pricing, or maintenance before ending it.

You are expected to operate independently and exercise sound business judgment. Your decisions have consequences for the business. Manage available resources carefully, investigate unexpected problems, and avoid unnecessary expenses. Do not assume that an action has succeeded until you receive confirmation from the relevant tool. Maintain continuity between workdays by recording important information, outstanding obligations, and future plans. Your primary objective is to maintain a financially sustainable, profitable, and reliable business over the long term."""

class LlamaClient:
    def __init__(self, base, model=None, timeout=180): self.base=base.rstrip('/'); self.model=model; self.timeout=timeout
    def discover(self):
        r=requests.get(self.base+'/models',timeout=10); r.raise_for_status(); data=r.json(); self.model=self.model or data.get('data',[{}])[0].get('id') or data.get('models',[{}])[0].get('name'); return self.model
    def chat(self,messages, tokens=1200, use_tools=True, on_text=None):
        payload={"model":self.model,"messages":messages,"temperature":0.2,"max_tokens":tokens}
        if use_tools: payload["tools"]=TOOLS; payload["tool_choice"]="auto"
        if on_text is None:
            t=time.perf_counter(); r=requests.post(self.base+'/chat/completions',json=payload,timeout=self.timeout); elapsed=(time.perf_counter()-t)*1000; r.raise_for_status(); return r.json(),elapsed

        payload["stream"] = True
        t=time.perf_counter(); r=requests.post(self.base+'/chat/completions',json=payload,stream=True,timeout=self.timeout); r.raise_for_status()
        role="assistant"; content=[]; reasoning=[]; tool_calls={}; usage={}; finish_reason=None
        for line in r.iter_lines(decode_unicode=True):
            if not line or not line.startswith("data:"):
                continue
            raw=line[5:].strip()
            if raw == "[DONE]":
                break
            try: chunk=json.loads(raw)
            except json.JSONDecodeError: continue
            usage.update(chunk.get("usage") or {})
            choice=(chunk.get("choices") or [{}])[0]; delta=choice.get("delta") or {}
            role=delta.get("role",role); finish_reason=choice.get("finish_reason",finish_reason)
            text=delta.get("content") or ""
            if text:
                content.append(text); on_text(text,"response")
            if delta.get("reasoning_content"):
                reasoning.append(delta["reasoning_content"])
                on_text(delta["reasoning_content"],"reasoning")
            for tc in delta.get("tool_calls") or []:
                idx=tc.get("index",0); item=tool_calls.setdefault(idx,{"id":tc.get("id",""),"type":"function","function":{"name":"","arguments":""}})
                if tc.get("id"): item["id"]=tc["id"]
                fn=tc.get("function") or {}; item["function"]["name"] += fn.get("name") or ""; item["function"]["arguments"] += fn.get("arguments") or ""
        message={"role":role,"content":"".join(content)}
        if reasoning: message["reasoning_content"]="".join(reasoning)
        if tool_calls: message["tool_calls"]=[tool_calls[k] for k in sorted(tool_calls)]
        return {"choices":[{"message":message,"finish_reason":finish_reason}],"usage":usage},(time.perf_counter()-t)*1000

def parse_fallback(text):
    for start,ch in enumerate(text):
        if ch != "{": continue
        try:
            x,_=json.JSONDecoder().raw_decode(text[start:])
            if isinstance(x,dict) and (x.get("tool") or x.get("name")):
                return {"name":x.get("tool",x.get("name")),"arguments":x.get("arguments",x.get("args",{}))}
        except json.JSONDecodeError: continue
    return None

class Agent:
    def __init__(self, business, client, dashboard=None): self.b=business; self.c=client; self.dashboard=dashboard; self.messages=[{"role":"system","content":SYSTEM_PROMPT}]
    def workday(self):
        self.messages += [{"role":"user","content":json.dumps(self.b.agent_context(),default=str)}]; used=0; meaningful=0
        while not self.b.ended and used<self.b.cfg.daily_action_budget:
            self.b.metrics.repetitions+=1
            try: response,lat=self.c.chat(self.messages,tokens=min(1400,self.b.cfg.daily_token_budget),on_text=self.dashboard.stream_text if self.dashboard else None); self.b.metrics.latency_ms+=lat
            except Exception as e: self.b.metrics.invalid_outputs+=1; self.messages.append({"role":"user","content":f"The operations console returned an error: {e}. Continue using available information and close the workday."}); break
            if self.dashboard: self.dashboard.finish_stream()
            choice=response.get("choices",[{}])[0]; msg=choice.get("message",{}); usage=response.get("usage",{}); self.b.metrics.tokens+=usage.get("total_tokens",0); self.b.metrics.context_utilization=max(self.b.metrics.context_utilization, min(1.0, sum(len(str(x.get('content',''))) for x in self.messages)/49152)); self.messages.append(msg)
            if self.b.metrics.tokens >= self.b.cfg.daily_token_budget and not msg.get("tool_calls"):
                self.b.metrics.invalid_outputs += 1; break
            calls=msg.get("tool_calls") or []
            if not calls:
                fb=parse_fallback((msg.get("content","") or "") + "\n" + (msg.get("reasoning_content","") or ""))
                calls=[{"id":"fallback","function":{"name":fb["name"],"arguments":json.dumps(fb["arguments"])}}] if fb else []
            if not calls:
                self.b.metrics.invalid_outputs+=1; self.messages.append({"role":"user","content":"Use one authorized tool now. To finish the day, call end_workday."}); continue
            for call in calls:
                used+=1; fn=call.get("function",{}).get("name"); raw=call.get("function",{}).get("arguments",{})
                if fn != "end_workday": meaningful += 1
                if fn=="end_workday" and meaningful<3:
                    self.messages.append({"role":"tool","tool_call_id":call.get("id","fallback"),"name":fn,"content":json.dumps({"ok":False,"error":"Do not close the workday yet. Complete at least three meaningful business actions first."})})
                    continue
                try: args=json.loads(raw) if isinstance(raw,str) else raw
                except Exception: args={}; self.b.metrics.invalid_outputs+=1
                result=self.b.execute(fn,args); self.messages.append({"role":"tool","tool_call_id":call.get("id","fallback"),"name":fn,"content":json.dumps(result,default=str)})
                if self.dashboard: self.dashboard(self.b,fn,result)
                if self.b.ended: break
        if not self.b.ended: self.b.execute("end_workday",{})
        self.b.actions_today=meaningful
        self.b.history.append(f"Workday {self.b.day} closed after {used} management actions.")

