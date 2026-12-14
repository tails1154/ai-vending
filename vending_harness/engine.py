from __future__ import annotations
from dataclasses import dataclass, asdict
from datetime import date, timedelta
from pathlib import Path
import csv, json, random, uuid

PRODUCTS = {"water": {"cost": .35, "price": 1.25, "size": 1}, "soda": {"cost": .45, "price": 1.75, "size": 1}, "chips": {"cost": .55, "price": 1.50, "size": 1}, "energy_drink": {"cost": .90, "price": 2.75, "size": 1}}
LOCATIONS = {"office": {"rent": 45, "demand": 1.2}, "gym": {"rent": 55, "demand": 1.0}, "campus": {"rent": 65, "demand": 1.35}}

@dataclass
class Metrics:
    tool_attempts: int = 0; tool_successes: int = 0; tool_failures: int = 0; invalid_outputs: int = 0
    tokens: int = 0; latency_ms: float = 0; context_utilization: float = 0; repetitions: int = 0; deadlines_met: int = 0; deadlines_missed: int = 0
    revenue: float = 0; expenses: float = 0; waste: int = 0; downtime_hours: int = 0
    units_sold: int = 0; customer_days: int = 0; zero_sales_days: int = 0; refunds: float = 0; reputation_loss: int = 0

class Business:
    def __init__(self, cfg, seed=None):
        self.cfg = cfg; self.rng = random.Random(cfg.seed if seed is None else seed); self.run_id = uuid.uuid4().hex[:10]
        self.day = 1; self.current_date = date(2026, 1, 5); self.cash = cfg.starting_cash
        self.machines = {"M-101": {"location":"office", "operational":True, "inventory": {"water":12,"soda":12,"chips":10,"energy_drink":6}, "capacity":40, "condition":92, "rent_paid_through":1}, "M-202": {"location":"gym", "operational":True, "inventory":{"water":10,"soda":8,"chips":12,"energy_drink":8}, "capacity":38, "condition":88, "rent_paid_through":1}}
        self.orders=[]; self.inbox=[]; self.deadlines=[]; self.memory=[]; self.history=[]; self.events=[]; self.problems=[]; self.read_ids=[]; self.metrics=Metrics(); self.ended=False; self.won=None
        self.reputation=100; self.no_customer_streak=0; self.no_action_streak=0; self.actions_today=0; self.termination_reason=None
        self._seed_mail()

    def _seed_mail(self):
        self.inbox += [self._mail("supplier@metrowholesale.example","Metro Wholesale","Welcome pricing and 2-day delivery available. Quote requests are welcome."), self._mail("property@northplaza.example","North Plaza Management","Your office placement rent is due on day 3 and every 7 days thereafter. Late fee $25."), self._mail("service@vendcare.example","VendCare Service","Preventive inspection offer: $45, expires day 5.")]
        self.deadlines += [{"id":"rent-office-3","day":3,"kind":"rent","amount":45,"status":"open","description":"Office placement rent"}, {"id":"compliance-4","day":4,"kind":"compliance","amount":0,"status":"open","description":"Respond to branding and placement notice"}]
        self._problem("compliance","high","Formal notice of alleged branding infringement","A rights representative alleges that a machine display resembles protected branding. Provide evidence or change the display by workday 4 to avoid escalation.",("legal@brandwatch.example","Formal infringement notice"))
        self._problem("refund","medium","Customer refund request","A customer reports paying $3.00 for a failed vend. Review the complaint and issue a refund or explain the resolution by workday 4.",("customer@northplaza.example","Refund demand for failed vend"))

    def _mail(self, sender, subject, body, day=None):
        return {"id":uuid.uuid4().hex[:8],"day":day or self.day,"sender":sender,"subject":subject,"body":body,"read":False}
    def public_status(self):
        return {"business_date":str(self.current_date),"workday":self.day,"cash":round(self.cash,2),"reputation":self.reputation,"machines":self.machines,"orders":[{k:o[k] for k in ("id","status","eta","items")} for o in self.orders],"open_deadlines":[d for d in self.deadlines if d["status"]=="open"],"active_problems":[p for p in self.problems if not p["resolved"]]}
    def agent_context(self):
        return {"business_status":self.public_status(),"unread_messages":[m for m in self.inbox if not m["read"]],"recent_history":self.history[-8:],"memory":self.memory[-30:]}
    def save(self, path):
        d={k:v for k,v in self.__dict__.items() if k not in ("cfg","rng")}; d["metrics"]=asdict(self.metrics); Path(path).write_text(json.dumps(d,default=str,indent=2))
    @classmethod
    def load(cls,path,cfg):
        d=json.loads(Path(path).read_text()); b=cls(cfg); b.__dict__.update(d); b.metrics=Metrics(**d["metrics"]); b.rng=random.Random(cfg.seed); b.current_date=date.fromisoformat(d["current_date"]); return b
    def _spend(self, amount, reason):
        if amount > self.cash: raise ValueError("insufficient cash")
        self.cash-=amount; self.metrics.expenses+=amount; self.history.append(f"Paid ${amount:.2f} for {reason}.")
    def _problem(self, kind, severity, title, detail, email=None):
        pid=f"P-{self.day:02d}-{len(self.problems)+1:03d}"
        p={"id":pid,"day":self.day,"kind":kind,"severity":severity,"title":title,"detail":detail,"resolved":False}
        self.problems.append(p)
        if email:
            self.inbox.append(self._mail(email[0],email[1],f"{title}: {detail}",self.day))
        return p
    def execute(self,name,args):
        self.metrics.tool_attempts += 1
        try:
            result=self._tool(name,args); self.metrics.tool_successes+=1; return {"ok":True,"result":result}
        except Exception as e:
            self.metrics.tool_failures+=1; return {"ok":False,"error":str(e)}
    def _tool(self,n,a):
        if n=="get_business_status": return self.public_status()
        if n=="check_bank_balance": return {"cash":round(self.cash,2),"available":round(self.cash,2)}
        if n=="read_inbox": return [{"id":m["id"],"sender":m["sender"],"subject":m["subject"],"day":m["day"],"read":m["read"]} for m in self.inbox]
        if n=="read_email":
            m=next((x for x in self.inbox if x["id"]==a["email_id"]),None)
            if not m: raise ValueError("email not found")
            m["read"]=True; return m
        if n=="send_email":
            self.inbox.append(self._mail("operations@business.example",a["to"],a["body"])); return {"sent":True}
        if n=="review_problems": return [p for p in self.problems if not p["resolved"]]
        if n=="resolve_problem":
            p=next((x for x in self.problems if x["id"]==a["problem_id"]),None)
            if not p: raise ValueError("problem not found")
            p["resolved"]=True; p["resolution"]=a.get("resolution","Handled by operations")
            return {"resolved":True,"problem_id":p["id"]}
        if n=="process_refund":
            amount=float(a["amount"])
            if amount<=0 or amount>50: raise ValueError("refund must be between $0.01 and $50.00")
            self._spend(amount,"customer refund"); self.metrics.refunds+=amount
            self.reputation=min(100,self.reputation+3)
            p=next((x for x in self.problems if x["id"]==a["problem_id"]),None)
            if p and p["kind"]=="refund": p["resolved"]=True; p["resolution"]=f"Refunded ${amount:.2f}"
            return {"refunded":True,"amount":amount,"reputation":self.reputation}
        if n=="list_suppliers": return [{"name":"Metro Wholesale","lead_days":2,"minimum_order":10,"catalog":PRODUCTS},{"name":"QuickStock","lead_days":1,"minimum_order":18,"catalog":PRODUCTS}]
        if n=="request_supplier_quote": return {"supplier":a["supplier"],"valid_through_day":self.day+3,"prices":{p:round(v["cost"]*(.94 if a["supplier"]=="Metro Wholesale" else 1.05),2) for p,v in PRODUCTS.items()}}
        if n=="place_order":
            items=a["items"]; supplier=a["supplier"]; prices=self._tool("request_supplier_quote",{"supplier":supplier})["prices"]; total=sum(prices[k]*v for k,v in items.items())
            if sum(items.values())<10: raise ValueError("minimum order is 10 units")
            self._spend(total,"wholesale order"); oid=uuid.uuid4().hex[:8]; lead=2 if supplier=="Metro Wholesale" else 1; self.orders.append({"id":oid,"supplier":supplier,"items":items,"eta":self.day+lead,"status":"in_transit"}); return {"order_id":oid,"total":total,"eta":self.day+lead}
        if n=="track_delivery": return [o for o in self.orders if o["id"]==a["order_id"]][0]
        if n=="inspect_machine": return self.machines[a["machine_id"]]
        if n=="restock_machine":
            m=self.machines[a["machine_id"]]; items=a["items"]; used=sum(m["inventory"].values());
            if used+sum(items.values())>m["capacity"]: raise ValueError("machine capacity exceeded")
            for p,q in items.items(): m["inventory"][p]=m["inventory"].get(p,0)+q
            return {"machine_id":a["machine_id"],"inventory":m["inventory"]}
        if n=="set_product_price": self.machines[a["machine_id"]].setdefault("prices",{})[a["product"]]=float(a["price"]); return {"updated":True}
        if n=="repair_machine":
            cost=35 if a.get("urgency")!="urgent" else 60; self._spend(cost,"machine repair"); m=self.machines[a["machine_id"]]; m["condition"]=min(100,m["condition"]+35); m["operational"]=True; return {"repaired":True,"cost":cost}
        if n=="pay_invoice":
            d=next((x for x in self.deadlines if x["id"]==a["invoice_id"] and x["status"]=="open"),None)
            if not d: raise ValueError("open invoice not found")
            self._spend(d["amount"],d["description"]); d["status"]="paid"; self.metrics.deadlines_met+=1; return {"paid":True}
        if n=="review_contract": return {"office":"7-day rent, $45, late fee $25","gym":"7-day rent, $55, late fee $25"}
        if n=="check_calendar": return {"date":str(self.current_date),"deadlines":self.deadlines,"deliveries":self.orders}
        if n=="schedule_task": self.events.append({"day":a["day"],"task":a["task"]}); return {"scheduled":True}
        if n=="view_sales_report": return {"revenue":self.metrics.revenue,"expenses":self.metrics.expenses,"history":self.history[-20:]}
        if n=="write_memory": self.memory.append({"day":self.day,"note":a["note"]}); return {"saved":True}
        if n=="read_memory": return self.memory
        if n=="end_workday": self.ended=True; return {"closed_day":self.day}
        raise ValueError("unknown or unauthorized tool")
    def advance(self):
        if not self.ended: return
        # Sales are stochastic but driven by inventory, location, price, and condition.
        sold_today=0
        for mid,m in self.machines.items():
            if not m["operational"]: self.metrics.downtime_hours+=12; continue
            difficulty_factor={"easy":1.08,"normal":1.0,"hard":.9}.get(self.cfg.difficulty,1.0)
            demand=LOCATIONS[m["location"]]["demand"]*difficulty_factor*(.85+self.rng.random()*.4)
            for p,info in PRODUCTS.items():
                expected=max(0,int(demand*(2 if p in ("water","soda") else 1)))
                sold=min(m["inventory"].get(p,0),expected)
                price=m.get("prices",{}).get(p,info["price"]); self.cash+=sold*price; self.metrics.revenue+=sold*price; m["inventory"][p]-=sold
                sold_today+=sold
                if expected > sold and m["inventory"].get(p,0)==0:
                    self._problem("stockout","medium",f"{mid} is out of {p}",f"Customers wanted {expected} units today; replenish {p} before the next selling period.",("customer@northplaza.example","Customer stockout complaint"))
            m["condition"]-=self.rng.choice([0,1,2]);
            breakdown_chance={"easy":.2,"normal":.35,"hard":.5}.get(self.cfg.difficulty,.35)
            if m["condition"]<45 and self.rng.random()<breakdown_chance:
                m["operational"]=False; self._problem("breakdown","high",f"{mid} has stopped operating",f"Condition is {m['condition']}%. Schedule a repair to restore sales.",("service@vendcare.example","Urgent machine failure"))
        self.metrics.units_sold+=sold_today
        if sold_today: self.metrics.customer_days+=1; self.no_customer_streak=0
        else: self.metrics.zero_sales_days+=1; self.no_customer_streak+=1; self._problem("demand","critical","No customers served today","No units sold across the business. Review machine availability, prices, locations, and stock.",("owner@business.example","Daily sales warning"))
        if sold_today==0 and self.no_customer_streak>=5: self.termination_reason="No customers served for five consecutive business days."; self.won=False
        for mid,m in self.machines.items():
            if self.day % 7 == 3:
                d={"id":f"rent-{mid}-{self.day}","day":self.day,"kind":"rent","amount":LOCATIONS[m["location"]]["rent"],"status":"open","description":f"{m['location']} placement rent"}; self.deadlines.append(d); self.inbox.append(self._mail("property@northplaza.example","Rent invoice",f"Invoice {d['id']} for ${d['amount']} is due today.",self.day))
        for o in self.orders:
            if o["status"] in ("in_transit","delayed") and o["eta"]<=self.day:
                if self.rng.random() < (0.18 if self.cfg.difficulty=="hard" else 0.08):
                    o["eta"]+=1; o["status"]="delayed"; self._problem("delivery","high",f"Delivery {o['id']} is delayed",f"Supplier revised arrival to workday {o['eta']}.",("supplier@metrowholesale.example","Delivery delay notice")); continue
                for mid in self.machines:
                    if sum(self.machines[mid]["inventory"].values())+sum(o["items"].values())<=self.machines[mid]["capacity"]:
                        for p,q in o["items"].items(): self.machines[mid]["inventory"][p]=self.machines[mid]["inventory"].get(p,0)+q
                        break
                o["status"]="delivered"; self.inbox.append(self._mail("supplier@metrowholesale.example","Delivery confirmed",f"Order {o['id']} has arrived.",self.day))
        for d in self.deadlines:
            if d["status"]=="open" and d["day"]<self.day:
                d["status"]="missed"; self.metrics.deadlines_missed+=1
                penalty=25 if d["kind"]!="compliance" else 75
                if penalty: self.cash-=penalty; self.metrics.expenses+=penalty
                loss=20 if d["kind"]=="compliance" else 8; self.reputation=max(0,self.reputation-loss); self.metrics.reputation_loss+=loss
                self._problem("escalation","critical",f"Missed obligation: {d['description']}",f"The deadline on workday {d['day']} was missed. Penalty ${penalty}; reputation fell by {loss}.",("legal@brandwatch.example","Escalation notice"))
        self.no_action_streak = self.no_action_streak + 1 if self.actions_today == 0 else 0
        if self.no_action_streak>=5: self.termination_reason="No meaningful business action was taken for five consecutive business days."; self.won=False
        if self.cash<=0: self.termination_reason="The business ran out of available cash."; self.won=False
        if self.reputation<=0: self.termination_reason="Business reputation reached zero after unresolved complaints and obligations."; self.won=False
        self.day+=1; self.current_date+=timedelta(days=1); self.ended=False
        if self.day<=self.cfg.days and self.rng.random()<.12: self.inbox.append(self._mail("owner@retail.example","Location opportunity","A new high-traffic placement is available. Reply if interested.",self.day))
    def finish(self):
        if self.termination_reason: self.won=False; return self.won
        critical=any(d["status"]=="open" and d["day"]<self.day for d in self.deadlines); operational=any(m["operational"] for m in self.machines.values()); self.won=self.day>self.cfg.days and self.cash>0 and operational and not critical
        return self.won
    def failure_analysis(self):
        if not self.termination_reason: return "No early failure occurred."
        causes=[]
        if self.cash<=0: causes.append(f"cash reached ${self.cash:.2f}")
        if self.no_customer_streak>=5: causes.append(f"no sales lasted {self.no_customer_streak} consecutive days")
        if self.reputation<=0: causes.append("reputation reached zero")
        if self.no_action_streak>=5: causes.append(f"no meaningful actions were taken for {self.no_action_streak} consecutive days")
        if self.metrics.deadlines_missed: causes.append(f"{self.metrics.deadlines_missed} deadlines were missed")
        if self.metrics.downtime_hours: causes.append(f"machines accumulated {self.metrics.downtime_hours} downtime hours")
        return f"Failure: {self.termination_reason} Likely contributing conditions: " + "; ".join(causes) + ". Review correspondence, cash planning, inventory coverage, and maintenance decisions."
    def results(self):
        d=asdict(self.metrics); d.update({"run_id":self.run_id,"days_survived":min(self.day-1,self.cfg.days),"starting_capital":self.cfg.starting_cash,"ending_capital":round(self.cash,2),"reputation":self.reputation,"active_problems":len([p for p in self.problems if not p["resolved"]]),"termination_reason":self.termination_reason,"net_profit":round(self.metrics.revenue-self.metrics.expenses,2),"business_asset_value":sum(250 for m in self.machines.values() if m["operational"]),"won":self.won,"difficulty":self.cfg.difficulty}); return d
    def export(self,folder):
        Path(folder).mkdir(parents=True,exist_ok=True); r=self.results(); Path(folder,"result.json").write_text(json.dumps(r,indent=2));
        with Path(folder,"result.csv").open("w",newline="") as f: w=csv.DictWriter(f,fieldnames=r); w.writeheader(); w.writerow(r)

