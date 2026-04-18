import importlib
import pkgutil
from pathlib import Path

# Auto-import every sibling module so @register_adapter populates the registry.
for _mod in pkgutil.iter_modules([str(Path(__file__).parent)]):
    importlib.import_module(f"{__name__}.{_mod.name}")
