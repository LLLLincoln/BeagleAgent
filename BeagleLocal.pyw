"""Start an independent, memory-only PC workspace, even on a paired machine."""
import os
import sys
import webbrowser
from pathlib import Path

sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
import beagleagent

if __name__=="__main__":
    key=os.environ.get("BEAGLE_ACCESS_KEY","")
    show="--no-open" not in sys.argv
    try:
        beagleagent.serve(8795,key,open_ui=show,standalone=True)
    except OSError as error:
        if getattr(error,"winerror",None)!=10048:
            raise
        if show and beagleagent.call(8795,key,"room").get("standalone"):
            webbrowser.open("http://127.0.0.1:8795/")
