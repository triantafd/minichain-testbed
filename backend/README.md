# MiniChain backend

## Setup (venv)

From the `backend/` directory:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

Run tests from `backend/` with the package on the path:

```bash
source .venv/bin/activate
PYTHONPATH=. pytest
```

## Layout

Python package root is `minichain/` (see `.cursor/plans/01_minichain_8_week_plan.md` Progress TODOs).
