"""Single supported operation for the isolated December ZeroMQ bench."""
from datetime import datetime, timezone
import socket
import sys
import time

from lib.xAppBase import xAppBase

if sys.argv[1:] not in (["cap"], ["restore"]):
    raise SystemExit("Use the D3 pilot wrapper")
value = {"cap": 20, "restore": 100}[sys.argv[1]]
for port in (4560, 8093):
    with socket.socket() as sock:
        sock.bind(("0.0.0.0", port))
app = xAppBase(config="", http_server_port=8093, rmr_port=4560)
try:
    app.e2sm_rc.set_ran_func_id(3)
    print(datetime.now(timezone.utc).isoformat(), "maximum_pct", value, flush=True)
    app.e2sm_rc.control_slice_level_prb_quota("gnbd_001_001_00019b_0", 0, 0, value, 0, ack_request=1)
    time.sleep(1)
finally:
    app.stop()
