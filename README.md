# Vending Operations Research Harness

This is a local, sandboxed research harness for evaluating a language model as the operations manager of a vending business. The business engine has no network or payment integrations; only the OpenAI-compatible model request leaves the process.

## Install and run

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python main.py --days 30 --seed 42
python main.py --resume
python main.py --difficulty hard
python main.py --runs 5
```

The default endpoint and model are discovered from the running `llama-server` service/API. Override them with `--api-base` or `--model`; no service changes or model downloads are performed. Results are written to `runs/<run-id>/result.json` and `result.csv`, with resumable state in `state.json`.

The evaluated agent sees only business-facing state, correspondence, memory, and authorized tools. Research diagnostics are kept in the result files and dashboard, and the 30-day termination plus final statistics are disclosed only after the workday sequence ends.

The live dashboard listens on `0.0.0.0:6214` with a WebSocket feed. Open `http://<machine-ip>:6214` after starting a run. The browser UI handles streamed responses, reasoning, machine ASCII status, bars, threats, complaints, deadlines, and post-mortems without forcing the simulation loop to repaint a terminal interface. The dashboard has no authentication; restrict access at the network/firewall layer if needed.

## Tests

```bash
python -m unittest discover -s tests -v
```

