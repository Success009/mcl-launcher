import os
import sys
# The bundled Windows Python ignores PYTHONPATH, so add this folder here.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mcl_launcher.cli import main
main()
