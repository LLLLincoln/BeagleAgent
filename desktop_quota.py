"""Explicit opt-in to reuse only the local desktop's in-memory Codex allowance."""
import http.client
import json
import os
import time

import codex_link
import quota09


def share_codex():
    return os.environ.get("BEAGLE_SHARED_CODEX") == "1"


def public_meter(data):
    if not isinstance(data,dict):
        return {}
    stamp=data.get("checked")
    if type(stamp) is not int or not 0<=time.time()-stamp<=1800:
        return {}
    values=data.get("windows")
    if not isinstance(values,list):
        return {}
    windows=[quota09.row(w.get("minutes"),w.get("left"),w.get("reset"))
             for w in values[:2] if isinstance(w,dict)]
    return dict(checked=stamp,windows=[w for w in windows if w],source="shared")


def paired_meter():
    # No SSH, API requests, cookies, redirects or access to any chat.
    conn=http.client.HTTPConnection("127.0.0.1",8794,timeout=2)
    try:
        conn.request("GET","/codex-quota",headers={"Origin":"http://127.0.0.1:8794","X-Beagle":"workspace"})
        response=conn.getresponse()
        if response.status==200:
            report=public_meter(json.loads(response.read(2048)))
            if report:
                return report
    except (ValueError,OSError,OverflowError,RecursionError,http.client.HTTPException):
        pass
    finally:
        conn.close()
    return quota09.result(source="unavailable")
