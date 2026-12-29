"""Windows receiver. Intentionally not a login item or a system service."""
import os
import sys
sys.dont_write_bytecode=True
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import beagleagent

if __name__=="__main__":
    try:
        beagleagent.serve(8794,os.environ.get("BEAGLE_ACCESS_KEY",""))
    except OSError as error:
        if getattr(error,"winerror",None)!=10048:
            raise
