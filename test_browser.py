"""Eight isolated Chromium sessions against a real local Uvicorn/WebSocket server."""
import asyncio
import os
import shutil
import socket
import subprocess
import sys
import tempfile
from pathlib import Path

import httpx
from playwright.async_api import async_playwright, expect
from test_app import CONFIG


async def main():
    with socket.socket() as bound:
        bound.bind(("127.0.0.1",0))
        port=bound.getsockname()[1]
    base=f"http://127.0.0.1:{port}"
    with tempfile.TemporaryDirectory() as td:
        env={**os.environ,**CONFIG,"PKS_STATE_PATH":str(Path(td)/"state.json"),"PKS_BANK_PATH":os.getenv("PKS_TEST_BANK_PATH","")}
        with subprocess.Popen([sys.executable,"-m","uvicorn","app:app","--host","127.0.0.1","--port",str(port),"--log-level","warning","--timeout-graceful-shutdown","3"],env=env) as proc:
            try:
                async with httpx.AsyncClient(trust_env=False) as http:
                    for i in range(100):
                        try:
                            if (await http.get(base+"/health",timeout=.5)).status_code==200: break
                        except httpx.HTTPError: pass
                        if proc.poll() is not None: raise RuntimeError("Uvicorn stopped")
                        await asyncio.sleep(.1)
                    else: raise RuntimeError("HTTP probe timed out")
                async with async_playwright() as p:
                    binary=os.getenv("PKS_CHROMIUM") or (None if Path(p.chromium.executable_path).exists() else shutil.which("chromium"))
                    b=await p.chromium.launch(executable_path=binary,headless=True)
                    console_errors=[]
                    async def join(role, n=-1):
                        ctx=await b.new_context(accept_downloads=True)
                        if role=="screen":
                            await ctx.add_init_script("""
                            window.pksToneCount=0;
                            const makeTone=AudioContext.prototype.createOscillator;
                            AudioContext.prototype.createOscillator=function(){window.pksToneCount++;return makeTone.call(this);};
                            """)
                        page=await ctx.new_page()
                        page.set_default_timeout(5000)
                        page.on("pageerror",lambda error:console_errors.append(str(error)))
                        await page.goto(base)
                        await page.locator("#role").select_option(role)
                        if role=="team": await page.locator("#team").select_option(str(n))
                        code=CONFIG["PKS_ADMIN_PIN"] if role=="admin" else CONFIG["PKS_STAGE_CODE"] if role=="screen" else f"qa_team_{n}_7"
                        await page.locator("#code").fill(code)
                        await page.locator("#join").click()
                        await expect(page.locator("#status")).to_contain_text("Đã kết nối")
                        return page
                    admin,stage,*teams=await asyncio.gather(join("admin"),join("screen"),*(join("team",n) for n in range(6)))
                    print("PASS 8/8: điều hành, sân khấu, 6 đội đồng thời",flush=True)
                    await stage.locator("#enableAudio").click()
                    await expect(admin.locator("#stageReady")).to_contain_text("đã kích hoạt")
                    old=await stage.evaluate("pksToneCount")
                    await admin.locator('[data-cue="intro"]').click()
                    await stage.wait_for_function("before=>window.pksToneCount>before",arg=old)
                    print("PASS quản trị phát nhạc từ xa; Web Audio chạy ở sân khấu (không xác minh loa vật lý)",flush=True)

                    await admin.locator("#duration").fill("6")
                    await admin.locator("#open").click()
                    await expect(stage.locator("#timer")).to_contain_text("00:")
                    correct=(await admin.locator("#info").inner_text()).split("Đáp án / hướng dẫn: ")[1].strip()[0]
                    assert await stage.get_by_text("Đáp án / hướng dẫn:",exact=False).count()==0
                    async def answer(t):
                        await expect(t.locator("#options button").first).to_be_enabled()
                        await t.keyboard.press(correct)
                        await t.get_by_role("button",name="Gửi đáp án").click()
                        await expect(t.locator("#info")).to_contain_text("Đã nộp "+correct)
                    await asyncio.gather(*(answer(t) for t in teams))
                    await expect(stage.locator("#info")).to_contain_text("Đã nộp: Đội ")
                    await expect(stage.locator("#info")).to_contain_text("Đã khóa")
                    assert await stage.get_by_text("Đáp án / hướng dẫn:",exact=False).count()==0
                    await admin.locator('[data-action="reveal"]').click()
                    await expect(stage.locator("#info")).to_contain_text("Đáp án / hướng dẫn: "+correct)
                    await expect(stage.locator("#scores .score")).to_have_count(6)
                    points = [int(row.split(" • ")[1].split()[0]) for row in await stage.locator("#scores .score").all_text_contents()]
                    assert sorted(points) == list(range(5,11))
                    print("PASS 6 đáp án, khóa khi đủ sáu lượt, giấu đáp án trước công bố và điểm đồng bộ",flush=True)

                    await admin.locator('[data-round="2"]').click()
                    for team in teams:
                        await team.get_by_role("button",name="Bốc thăm hình").click()
                    for image in range(6):
                        await expect(stage.locator("#info")).to_contain_text(f"Hình {image+1} · Đội chủ")
                        label=await stage.locator("#info").inner_text()
                        owner=int(label.split("Đội chủ ")[1][0])-1
                        await teams[owner].get_by_role("button",name="Gợi ý 1",exact=True).click()
                        await admin.get_by_role("button",name="Phát hiệu lệnh",exact=True).click()
                        await admin.get_by_role("button",name="Đúng",exact=True).click()
                        await admin.get_by_role("button",name="Công bố gợi ý",exact=True).click()
                        await admin.get_by_role("button",name="Mở quyền đoán từ khóa",exact=True).click()
                        await teams[owner].get_by_role("button",name="GIÀNH QUYỀN",exact=True).click()
                        await expect(stage.locator("#buzz")).to_contain_text(f"Giành quyền: Đội {owner+1}")
                        await admin.get_by_role("button",name="Đúng",exact=True).click()
                        await admin.get_by_role("button",name="Kết thúc hình này",exact=True).click()
                    await expect(stage.locator("#info")).to_contain_text("Đã hoàn thành sáu hình")
                    print("PASS sáu đội bốc thăm, giải từ khóa theo lượt và hoàn thành vòng 2",flush=True)

                    await admin.locator('[data-round="3"]').click()
                    await teams[0].get_by_role("button",name="Bốc thăm tình huống").click()
                    await expect(teams[0].locator("#info")).to_contain_text("Hội ý")
                    await expect(teams[0].locator("#question")).not_to_contain_text("Chờ")
                    await expect(teams[1].locator("#question")).to_contain_text("Chờ")
                    await expect(stage.locator("#question")).to_contain_text("Chờ")
                    await expect(admin.locator("#present")).to_be_disabled()
                    await admin.locator('[data-action="pause"]').click()
                    await expect(teams[0].locator("#info")).to_contain_text("Đang tạm dừng")
                    async with admin.expect_download() as dl:
                        await admin.locator('[data-action="export"]').click()
                    f=await dl.value
                    assert f.suggested_filename.startswith("pks-backup-")
                    print("PASS bốc thăm kín → hội ý → tạm dừng → tải bản sao",flush=True)
                    assert not console_errors,console_errors
                    await b.close()
            finally:
                proc.terminate()
                try: proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=5)


if __name__=="__main__": asyncio.run(asyncio.wait_for(main(),timeout=75))
