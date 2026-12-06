"""Start one offline venue host. Plain HTTP is for a trusted, isolated LAN only."""
import argparse
import json
import os
import secrets
from pathlib import Path

import uvicorn

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument("--config",type=Path,default=Path("private/lan.json"))
parser.add_argument("--init",action="store_true")
parser.add_argument("--port",type=int,default=8000)
parser.add_argument("--host",default="127.0.0.1")
args=parser.parse_args()
allowed={"PKS_ADMIN_PIN","PKS_STAGE_CODE","PKS_TEAM_CODES","PKS_BACKUP_KEY","PKS_MODE","PKS_BANK_PATH","PKS_STATE_PATH","PKS_JUDGE_CODES","PKS_JUDGE_COUNT","PKS_OBSTACLE_PATH","PKS_TIE_PATH"}
if args.init:
    args.config.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    params={
        "PKS_ADMIN_PIN":secrets.token_urlsafe(14),"PKS_STAGE_CODE":secrets.token_urlsafe(12),
        "PKS_TEAM_CODES":",".join(secrets.token_urlsafe(9) for _ in range(6)),
        "PKS_JUDGE_CODES":",".join(secrets.token_urlsafe(9) for _ in range(3)),
        "PKS_BACKUP_KEY":secrets.token_urlsafe(40),"PKS_MODE":"rehearsal",
        "PKS_BANK_PATH":str(Path(__file__).resolve().with_name("questions.rehearsal.json")),
        "PKS_STATE_PATH":str(args.config.resolve().with_suffix(".state.json")),
    }
    fd=os.open(args.config,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
    with os.fdopen(fd,"w",encoding="utf-8") as file: json.dump(params,file,ensure_ascii=False,indent=2)
    print(f"Đã tạo {args.config}. Không gửi tệp này cho đội thi.")
else:
    params=json.loads(args.config.read_text(encoding="utf-8"))
    if set(params)-allowed or not all(isinstance(x,str) for x in params.values()):
        raise SystemExit("Cấu hình LAN không hợp lệ")
    for name,value in params.items(): os.environ[name]=value
    uvicorn.run("app:app",host=args.host,port=args.port,workers=1,ws_max_size=1_048_576)
