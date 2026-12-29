"""Start the BeagleAgent desktop process, or open the existing workspace."""
import sys
sys.dont_write_bytecode = True
import os
import webbrowser
import beagleagent


def open_workspace():
    port=beagleagent.DEFAULT_PORT
    key=os.environ.get("BEAGLE_ACCESS_KEY","")
    try:
        beagleagent.serve(port,key,open_ui=True)
    except OSError as error:
        if getattr(error,"winerror",None)!=10048 and error.errno not in (48,98):
            raise
        # A second launch should not create a second independent set of records.
        try:
            if beagleagent.call(port,key,"room").get("info"):
                webbrowser.open(f"http://127.0.0.1:{port}/")
                return
        except (ValueError,OSError,AttributeError):
            pass
        raise RuntimeError("8794 端口已占用。请检查现有工作台。") from None


if __name__=="__main__":
    open_workspace()
