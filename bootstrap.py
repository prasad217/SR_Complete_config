#!/usr/bin/env python3
"""Run with Python 3.10+. Install only missing dependencies in a local venv."""
import importlib.util,os,subprocess,sys,venv
from pathlib import Path
root=Path(__file__).resolve().parent
if sys.version_info<(3,10):raise SystemExit('Python 3.10 or newer is required.')
if all(importlib.util.find_spec(x) is not None for x in ['jsonschema','certifi']):os.execv(sys.executable,[sys.executable,str(root/'server.py'),'--open',*sys.argv[1:]])
environment=root/'.venv'
if not environment.exists():venv.EnvBuilder(with_pip=True).create(environment)
python=environment/('Scripts/python.exe' if os.name=='nt' else 'bin/python')
subprocess.run([str(python),'-m','pip','install','-r',str(root/'requirements.txt')],check=True)
os.execv(str(python),[str(python),str(root/'server.py'),'--open',*sys.argv[1:]])
