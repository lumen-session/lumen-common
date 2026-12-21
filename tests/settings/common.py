"""Loads the .py.in modules of src/ as they are; what another repository owns
comes from where it is installed (LUMEN_PREFIX)."""
import importlib, importlib.machinery, importlib.util, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.append(os.path.join(os.environ.get("LUMEN_PREFIX", "/usr/local"), "share/lumen-wm"))

def load(name):
    if name not in sys.modules:
        path = ROOT + "/src/%s.py.in" % name
        if not os.path.exists(path):
            return importlib.import_module(name)
        loader = importlib.machinery.SourceFileLoader(name, path)
        mod = importlib.util.module_from_spec(importlib.util.spec_from_loader(name, loader))
        sys.modules[name] = mod
        loader.exec_module(mod)
    return sys.modules[name]
