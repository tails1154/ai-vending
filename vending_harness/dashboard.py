from rich.console import Console, Group
from rich.live import Live
from rich.layout import Layout
from rich.panel import Panel
from rich.table import Table
from rich.text import Text
from .streaming import StreamController

class Dashboard:
    def __init__(self):
        self.console=Console(); self.live=None; self.business=None; self.last="starting"
        self.streams=StreamController(); self.failure_context=""; self.activity=[]

    def start(self,b):
        self.business=b; self.live=Live(self._layout(b),console=self.console,refresh_per_second=10,screen=False); self.live.start(refresh=True)
    def stop(self):
        self.finish_stream()
        if self.live: self.live.stop(); self.live=None
    def _bar(self,value,maximum,width=18,color="cyan"):
        try: ratio=max(0,min(1,float(value)/float(maximum))) if maximum else 0
        except (TypeError,ValueError): ratio=0
        filled=round(ratio*width); return f"[{color}]{'━'*filled}[/{color}][bright_black]{'─'*(width-filled)}[/bright_black]"
    def _tail(self,value,lines=8):
        """Keep the newest wrapped lines visible in fixed-height stream panels."""
        width=max(24,(self.console.size.width//2)-8)
        wrapped=Text(value or "").wrap(self.console,width=width)
        return Text("\n".join(line.plain for line in wrapped[-lines:]))
    def stream_text(self,text,kind="response"):
        self.streams.append(text,"reasoning" if kind=="reasoning" else "response")
        if self.business and self.live and self.streams.ready(): self.live.update(self._layout(self.business),refresh=True)
    def finish_stream(self):
        if self.business and self.live and self.streams.ready(force=True): self.live.update(self._layout(self.business),refresh=True)
    def show_failure(self,context):
        self.failure_context=context
        if self.business and self.live: self.live.update(self._layout(self.business),refresh=True)
    def stream_reflection(self,text,kind="response"):
        self.streams.append(text,"reflection")
        if self.business and self.live and self.streams.ready(): self.live.update(self._layout(self.business),refresh=True)
    def __call__(self,b,tool,result):
        self.business=b; self.last=f"{tool}: {'OK' if result.get('ok') else 'FAILED'}"; self.activity.append((b.day,self.last)); self.activity=self.activity[-8:]
        if self.live: self.live.update(self._layout(b),refresh=True)
    def _machine_panel(self,b):
        blocks=[]
        for mid,m in b.machines.items():
            status="[green]● ONLINE[/green]" if m["operational"] else "[red]● DOWN[/red]"; used=sum(m["inventory"].values()); inv="  ".join(f"{p[:4].upper()} {q:>2}" for p,q in m["inventory"].items())
            body=Group(Text.from_markup(status),Text.from_markup(f"health {self._bar(m['condition'],100,14,'green' if m['condition']>50 else 'yellow')} {m['condition']}%"),Text.from_markup(f"stock  {self._bar(used,m['capacity'],14,'blue')} {used}/{m['capacity']}"),Text(inv))
            blocks.append(Panel(body,title=f"{mid} • {m['location']}",border_style="green" if m['operational'] else "red"))
        return Group(*blocks)
    def _kpis(self,b):
        daily=max(1,b.day); profit=b.metrics.revenue-b.metrics.expenses; unread=sum(not x['read'] for x in b.inbox); deadlines=sum(x['status']=='open' for x in b.deadlines); problems=len([p for p in b.problems if not p['resolved']]); t=Table.grid(padding=(0,1)); t.add_column(); t.add_column(); t.add_column()
        t.add_row(Text.from_markup(f"[bold]CASH[/bold] ${b.cash:,.2f}\n{self._bar(max(0,b.cash),max(1200,b.cash),18,'green')}"),Text.from_markup(f"[bold]NET PROFIT[/bold] ${profit:,.2f}\n{self._bar(max(0,profit),max(1,b.metrics.revenue),18,'cyan')}"),Text.from_markup(f"[bold]CUSTOMERS[/bold] {b.metrics.units_sold}\n{self._bar(b.metrics.customer_days,daily,18,'magenta')}"))
        t.add_row(Text.from_markup(f"[bold]UNREAD[/bold] {unread}\n{self._bar(unread,10,18,'yellow')}"),Text.from_markup(f"[bold]DEADLINES[/bold] {deadlines}\n{self._bar(deadlines,8,18,'yellow')}"),Text.from_markup(f"[bold]PROBLEMS[/bold] {problems}\n{self._bar(problems,8,18,'red')}"))
        return Panel(t,title="BUSINESS TELEMETRY",border_style="cyan")
    def _problems(self,b):
        ps=[p for p in b.problems if not p['resolved']][-7:]; rows=[]
        for p in ps:
            color={"critical":"red","high":"orange1","medium":"yellow"}.get(p['severity'],'white'); rows.append(Text.from_markup(f"[{color}]● {p['severity'].upper():8}[/{color}] {p['id']}  {p['title']}"))
        if not rows: rows=[Text.from_markup("[green]✓ No active operational problems[/green]")]
        return Panel(Group(*rows),title="LIVE PROBLEMS",border_style="red" if ps else "green")
    def _layout(self,b):
        root=Layout(name="root"); root.split_column(Layout(name="header",size=3),Layout(name="body"),Layout(name="footer",size=7)); root["header"].update(Panel(Text.from_markup(f"[bold bright_cyan]VENDING COMMAND GRID[/bold bright_cyan]   WORKDAY {b.day} • {b.current_date}   [dim]last: {self.last}[/dim]"),border_style="bright_cyan"))
        body=Layout(); body.split_row(Layout(name="left",ratio=1),Layout(name="right",ratio=1)); left=Layout(); left.split_column(Layout(name="machines",ratio=3),Layout(name="problems",ratio=2)); right=Layout(); right.split_column(Layout(name="stream",ratio=3),Layout(name="kpis",ratio=2),Layout(name="reasoning",ratio=2)); body["left"].update(left); body["right"].update(right); root["body"].update(body)
        left["machines"].update(Panel(self._machine_panel(b),title="MACHINE FLEET • ASCII STATUS",border_style="blue")); left["problems"].update(self._problems(b)); right["stream"].update(Panel(self.streams.response.tail(self.console) if str(self.streams.response) else Text("Waiting for the operations manager..."),title="AGENT RESPONSE STREAM",border_style="cyan")); right["kpis"].update(self._kpis(b)); right["reasoning"].update(Panel(self.streams.reasoning.tail(self.console) if str(self.streams.reasoning) else Text("No model reasoning received yet."),title="MODEL REASONING STREAM",border_style="magenta"))
        acts="\n".join(f"D{d}: {a}" for d,a in self.activity[-5:]) or "No tool activity yet."; status=(self.failure_context or "No early termination. The business is operating.") + ("\n\nReflection:\n"+str(self.streams.reflection)[-900:] if str(self.streams.reflection) else ""); footer=Group(Panel(Text(status),title="STATUS / POST-MORTEM",border_style="red" if self.failure_context else "green"),Panel(Text(acts),title="TOOL ACTIVITY",border_style="blue")); root["footer"].update(footer); return root
