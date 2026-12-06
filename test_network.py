"""Eight actual WebSocket connections to Uvicorn, using isolated rehearsal data."""
import asyncio
import json
import os
import socket
import subprocess
import sys
import tempfile
from contextlib import AsyncExitStack
from pathlib import Path

import httpx
from websockets.asyncio.client import connect
from test_app import CONFIG


async def main():
    with socket.socket() as tcp:
        tcp.bind(("127.0.0.1",0))
        port=tcp.getsockname()[1]
    base=f"http://127.0.0.1:{port}"
    with tempfile.TemporaryDirectory() as root:
        env={**os.environ,**CONFIG,"PKS_STATE_PATH":str(Path(root)/"state.json"),"PKS_BANK_PATH":os.getenv("PKS_TEST_BANK_PATH","")}
        with subprocess.Popen([sys.executable,"-m","uvicorn","app:app","--port",str(port),"--log-level","warning","--timeout-graceful-shutdown","3"],env=env) as proc:
            try:
                async with httpx.AsyncClient(trust_env=False) as http:
                    for _ in range(100):
                        try:
                            if (await http.get(base+"/health",timeout=.5)).status_code==200: break
                        except httpx.HTTPError: pass
                        if proc.poll() is not None: raise RuntimeError("Uvicorn stopped")
                        await asyncio.sleep(.1)
                    else: raise RuntimeError("HTTP probe timed out")
                async with AsyncExitStack() as contexts:
                    async def join(role,n=-1):
                        ws=await contexts.enter_async_context(connect(f"ws://127.0.0.1:{port}/ws",origin=base,proxy=None,open_timeout=4,close_timeout=1))
                        code=CONFIG["PKS_ADMIN_PIN"] if role=="admin" else CONFIG["PKS_STAGE_CODE"] if role=="screen" else f"qa_team_{n}_7"
                        await send(ws,role=role,team=n,code=code)
                        await until(ws,lambda d:d.get("role")==role)
                        return ws
                    admin,stage,*teams=await asyncio.gather(join("admin"),join("screen"),*(join("team",i) for i in range(6)))
                    async def cmd(action,**kwargs): await send(admin,action=action,**kwargs)
                    await cmd("reserve",value=1,target=0)
                    await cmd("open",duration=3)
                    opened=await asyncio.gather(*(until(ws,lambda d:d.get("phase")=="open") for ws in [admin,stage,*teams]))
                    correct=opened[0]["question"]["correct"]
                    assert all("correct" not in o["question"] for o in opened[1:])
                    await asyncio.gather(*(send(t,action="answer",slot=o["slot"],value=correct) for t,o in zip(teams,opened[2:])))
                    timed=await until(stage,lambda d:d.get("phase")=="closed")
                    assert len(timed["submitted"])==6 and "correct" not in timed["question"]
                    await cmd("reveal")
                    scored=await until(stage,lambda d:d.get("revealed"))
                    assert sorted(scored["scores"])==list(range(5,11))
                    await cmd("round",value=2)
                    async def round_two(ws,step):
                        return await until(ws,lambda d:d.get("obstacle",{}).get("step")==step)
                    for n,ws in enumerate(teams):
                        draw=await until(ws,lambda d:d.get("obstacle",{}).get("draw_turn")==n)
                        await send(ws,action="ob_draw",slot=draw["slot"])
                    choose=await round_two(admin,"choose")
                    owner=choose["obstacle"]["owner"]
                    await send(teams[owner],action="ob_choose",slot=choose["slot"],value=0)
                    preview=await round_two(admin,"preview")
                    await cmd("ob_start",slot=preview["slot"])
                    opened=await round_two(admin,"own")
                    await cmd("ob_judge",slot=opened["slot"],correct=False)
                    steal=await round_two(admin,"steal_ready")
                    await cmd("ob_steal",slot=steal["slot"])
                    eligible=[ws for i,ws in enumerate(teams) if i!=owner]
                    buzz=await asyncio.gather(*(round_two(ws,"steal_buzz") for ws in eligible))
                    await asyncio.gather(*(send(ws,action="ob_buzz",slot=o["slot"]) for ws,o in zip(eligible,buzz)))
                    winners=await asyncio.gather(*(round_two(ws,"steal_answer") for ws in [admin,stage,*teams]))
                    assert len({o["obstacle"]["winner"] for o in winners})==1 and winners[0]["obstacle"]["winner"]!=owner
                    print("PASS: 8/8 kết nối qua TCP/WebSocket, 6 đáp án, 8 trạng thái cùng đúng một đội giành chuông.")
            finally:
                proc.terminate()
                try: proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=5)


async def send(ws,**value):
    await ws.send(json.dumps(value))


async def until(ws,predicate):
    async with asyncio.timeout(12):
        while True:
            d=json.loads(await ws.recv())
            if predicate(d): return d


if __name__=="__main__": asyncio.run(asyncio.wait_for(main(),timeout=75))
