"""Single-worker competition server; secrets and official questions stay server-side."""
import asyncio
import base64
import csv
import io
import copy
import hashlib
import hmac
import json
import os
import secrets
import time
from collections import deque
from contextlib import asynccontextmanager, suppress
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse
from openpyxl import Workbook

from bank_files import export_template, import_editable
from obstacle import apply_obstacle, expire_obstacle, initial_obstacle
from standings import next_tie, result_rows, score_groups, settle_tie

BASE = Path(__file__).resolve().parent
PUBLIC_BANKS = (BASE/"questions.json", BASE/"questions.rehearsal.json")
COUNTS = {"1": 10, "2": 6, "3": 6}
ROUNDS = (1, 2, 3)
TEAMS = list(range(6))
ROUND_ONE_SECONDS = 15
CUES = {"test", "intro", "win", "right", "wrong"}


def config_path(name):
    """Resolve relative deployment paths against the repository source."""
    value = os.getenv(name)
    return (BASE/Path(value)).resolve() if value else None


def read_bank(path):
    return validate_bank(json.loads(Path(path).read_text(encoding="utf-8")))


def validate_bank(q):
    for reserve, deck in enumerate((q, q["reserve"])):
        for rnd, n in COUNTS.items():
            allowed_counts = {n, 12} if reserve and rnd=="1" else {n}
            if not isinstance(deck[rnd], list) or len(deck[rnd]) not in allowed_counts:
                raise ValueError(f"Vòng {rnd} phải có {n} câu mỗi bộ")
            for item in deck[rnd]:
                if not isinstance(item["text"], str) or not item["text"].strip():
                    raise ValueError("Câu hỏi thiếu nội dung")
                if rnd == "1":
                    if len(item["options"]) != 4 or not all(isinstance(x, str) and x.strip() for x in item["options"]) or item["correct"] not in tuple("ABCD"):
                        raise ValueError("Trắc nghiệm phải có 4 lựa chọn và đáp án A–D")
                elif not isinstance(item.get("guide"), str) or not item["guide"].strip():
                    raise ValueError("Thiếu hướng dẫn chấm")
    keywords = {item.get("keyword") for d in (q, q["reserve"]) for item in d["2"]}
    if len(keywords) != 1 or not isinstance(next(iter(keywords)), str) or not next(iter(keywords)).strip():
        raise ValueError("Các câu vòng 2 phải có cùng từ khóa")
    if type(q["settings"]["correct_points"]) is not int or not 1 <= q["settings"]["correct_points"] <= 1000:
        raise ValueError("Điểm trắc nghiệm không hợp lệ")
    return q


def initial():
    return dict(round=1, index=0, phase="idle", deadline=0, scores=[0]*6, answers={}, buzz=[],
                turn=0, blocked=[], tiles=[], used=[], revealed=False, log=[], eligible=TEAMS[:],
                kind="question", duration=20, slot=secrets.token_hex(8), opened=False,
                expired=False, bank="main", swaps={}, consumed=[], practice={}, marked=[], journal=[],
                audio={"mute":False, "volume":35, "seq":0, "cue":None}, stage_ready=False,
                keyword_revealed=False, paused_remaining=None, paused_phase=None, round_one_result=[], finale_stage=None, judging={},
                finale_results={}, obstacle=None, final=None, round_scores=[[0]*6 for _ in ROUNDS], bank_override=None)


def rank_correct_answers(answers, correct):
    """Apply competition ranking to correct answers with equal server timestamps."""
    ordered = sorted((entry["received_ns"], int(team)) for team, entry in answers.items()
                     if entry["answer"] == correct)
    result = []
    previous = None
    for position, (received, team) in enumerate(ordered, start=1):
        if received != previous:
            rank = position
        result.append(dict(team=team, rank=rank, points=11-rank))
        previous = received
    return result


def number(value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ValueError("Giá trị không hợp lệ")
    return value


class Arena:
    def __init__(self):
        self.mode = os.getenv("PKS_MODE", "rehearsal")
        if self.mode not in {"rehearsal", "competition"}:
            raise RuntimeError("PKS_MODE phải là rehearsal hoặc competition")
        bank_path = config_path("PKS_BANK_PATH")
        if self.mode == "competition" and (not bank_path or Path(bank_path).resolve() in PUBLIC_BANKS):
            raise RuntimeError("Chế độ thi chính thức phải có ngân hàng riêng PKS_BANK_PATH")
        self.q = read_bank(bank_path or BASE/"questions.json")
        if self.mode=="competition":
            demos=[read_bank(p) for p in PUBLIC_BANKS]
            public={item["text"].strip().casefold() for demo in demos for deck in (demo,demo["reserve"]) for rnd in COUNTS for item in deck[rnd]}
            formal=[item["text"].strip().casefold() for deck in (self.q,self.q["reserve"]) for rnd in COUNTS for item in deck[rnd]]
            if public.intersection(formal) or len(set(formal))!=len(formal):
                raise RuntimeError("Câu chính thức/dự phòng phải khác nhau và không trùng các câu công khai")
        self.fingerprint = hashlib.sha256(json.dumps(self.q, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
        obstacle_path = config_path("PKS_OBSTACLE_PATH")
        self.obstacles = None
        if obstacle_path or self.mode=="rehearsal":
            public_pack = BASE/"obstacles.rehearsal.json"
            path = Path(obstacle_path) if obstacle_path else public_pack
            pack = json.loads(path.read_text(encoding="utf-8"))
            if self.mode=="competition" and pack==json.loads(public_pack.read_text(encoding="utf-8")):
                raise ValueError("Bộ hình tổng duyệt chỉ dùng ở chế độ tổng duyệt")
            if not isinstance(pack,list) or len(pack)<7 or any(
                not isinstance(card["keyword"],str) or not card["keyword"].strip()
                or not isinstance(card["clues"],list) or len(card["clues"])!=4
                or any(not isinstance(pair,list) or len(pair)!=2 or
                       any(not isinstance(value,str) or not value.strip() for value in pair)
                       for pair in card["clues"]) for card in pack
            ):
                raise ValueError("Cần sáu hình chính và ít nhất một hình dự phòng, mỗi hình có bốn gợi ý")
            if not obstacle_path:
                for index,card in enumerate(pack,start=1):
                    file = BASE/"rehearsal_tiles"/f"{index}.json"
                    card["tiles"] = json.loads(file.read_text(encoding="utf-8"))
            for card in pack:
                images = card.get("tiles",[])
                if not isinstance(images,list) or images and (len(images)!=4 or any(
                    not isinstance(tile,str) or len(tile)>130_000
                    or not tile.startswith("data:image/jpeg;base64,") for tile in images
                )):
                    raise ValueError("Mỗi hình cần bốn mảnh JPEG hợp lệ")
                if self.mode=="competition" and not images:
                    raise ValueError("Bộ hình chính thức cần đủ bốn mảnh ảnh JPEG cho mỗi hình")
            self.obstacles = pack
            bank_json = json.dumps(pack,ensure_ascii=False,sort_keys=True).encode()
            self.fingerprint = hashlib.sha256(self.fingerprint.encode()+b":"+bank_json).hexdigest()
        tie_path = config_path("PKS_TIE_PATH")
        self.ties = []
        if tie_path or self.mode=="rehearsal":
            public_ties = BASE/"tiebreak.rehearsal.json"
            self.ties = json.loads(Path(tie_path or public_ties).read_text(encoding="utf-8"))
            if self.mode=="competition" and self.ties==json.loads(public_ties.read_text(encoding="utf-8")):
                raise ValueError("Câu phụ tổng duyệt chỉ dùng cho tổng duyệt")
            if not isinstance(self.ties,list) or len(self.ties)<10 or any(
                not isinstance(item["text"],str) or not item["text"].strip()
                or not isinstance(item["options"],list) or len(item["options"])!=4
                or any(not isinstance(option,str) or not option.strip() for option in item["options"])
                or item["correct"] not in ("A","B","C","D") for item in self.ties
            ):
                raise ValueError("Cần ít nhất 10 câu phụ hợp lệ")
            self.fingerprint = hashlib.sha256(self.fingerprint.encode()+b":"+json.dumps(
                self.ties,ensure_ascii=False,sort_keys=True).encode()).hexdigest()
        self.pin = os.getenv("PKS_ADMIN_PIN", "")
        self.stage_code = os.getenv("PKS_STAGE_CODE", "")
        self.codes = [x.strip() for x in os.getenv("PKS_TEAM_CODES", "").split(",")]
        judges = os.getenv("PKS_JUDGE_CODES", "")
        self.judge_codes = [value.strip() for value in judges.split(",")] if judges else []
        self.judge_count = int(os.getenv("PKS_JUDGE_COUNT", str(len(self.judge_codes) or 3)))
        if not 1 <= self.judge_count <= 15 or self.judge_codes and len(self.judge_codes)!=self.judge_count:
            raise RuntimeError("Số giám khảo phải từ 1 đến 15 và khớp danh sách mã")
        credentials = [self.pin, self.stage_code, *self.codes, *self.judge_codes]
        if (len(self.codes) != 6 or len(set(credentials)) != len(credentials)
                or any(not 6 <= len(x) <= 128 for x in credentials)
                or {self.pin, *self.codes} & {"246810", "1011", "2022", "3033", "4044", "5055", "6066"}):
            raise RuntimeError("Cần mã truy cập riêng, mỗi mã từ 6 ký tự, không dùng mã mẫu cũ")
        self.secret = os.getenv("PKS_BACKUP_KEY", "").encode()
        if len(self.secret) < 32:
            raise RuntimeError("PKS_BACKUP_KEY phải có ít nhất 32 ký tự")
        self.path = config_path("PKS_STATE_PATH") or BASE/"state.json"
        self.lock = asyncio.Lock()
        self.clients = {}
        self.failures = {}
        self.admissions = deque()
        self.mono0, self.wall0 = time.monotonic(), time.time()
        self.mono_ns0, self.wall_ns0 = time.monotonic_ns(), time.time_ns()
        self.due = 0
        self.s = initial()
        if self.path.exists():
            old = json.loads(self.path.read_text(encoding="utf-8"))
            if "signature" in old:
                self.s = self.decode(old)
            elif self.mode == "rehearsal":
                self.s.update({k:old[k] for k in ("round","index","scores","turn","blocked","tiles","used","answers","buzz","revealed","log") if k in old})
                self.s["phase"]="closed" if old.get("phase") in ("open","closed","buzz") else "idle"
                self.s["opened"]=self.s["phase"]=="closed"
            else:
                raise RuntimeError("Dùng tệp trạng thái mới cho thi chính thức; giữ nguyên tệp bản cũ")
            self.pause()
        self.s["stage_ready"] = False

    def now(self):
        return self.wall0 + time.monotonic() - self.mono0

    def receipt_time(self):
        return self.wall_ns0 + time.monotonic_ns() - self.mono_ns0

    def deadline(self, duration):
        self.due = time.monotonic() + duration
        self.s.update(deadline=self.now()+duration, duration=duration, expired=False)

    def pause(self):
        if self.s["phase"] in ("open","buzz"):
            remaining = self.due-time.monotonic() if self.due else self.s["deadline"]-self.now()
            self.s.update(paused_remaining=max(0, min(self.s["duration"], remaining)),
                          paused_phase=self.s["phase"], phase="closed")
        self.s["deadline"] = 0
        self.due = 0
        self.s["slot"] = secrets.token_hex(8)

    def key(self):
        return f'{self.s["round"]}:{self.s["index"]}'

    @property
    def active_bank(self):
        return self.s["bank_override"] or self.q

    def set_editable_bank(self, message):
        state = self.s
        if state["round"]!=1 or state["index"]!=0 or state["opened"] or state["scores"]!=[0]*6 or state["swaps"]:
            raise ValueError("Chỉ nhập câu hỏi trước khi bắt đầu")
        editable = import_editable(message.get("filename"),message.get("content"))
        candidate = copy.deepcopy(self.q)
        for key in ("1","3"):
            candidate[key] = editable["main"][key]
            candidate["reserve"][key] = editable["reserve"][key]
        validate_bank(candidate)
        if len(candidate["reserve"]["1"])!=12:
            raise ValueError("Bộ V3 cần đúng 12 câu Khởi động dự phòng")
        keys = [item["text"].strip().casefold() for deck in (candidate,candidate["reserve"])
                for key in ("1","3") for item in deck[key]]
        if len(keys)!=len(set(keys)):
            raise ValueError("Có câu hỏi trùng trong bộ chính và dự phòng")
        if self.mode=="competition":
            public = {item["text"].strip().casefold() for path in PUBLIC_BANKS
                      for demo in (read_bank(path),) for deck in (demo,demo["reserve"])
                      for key in ("1","3") for item in deck[key]}
            if public.intersection(keys):
                raise ValueError("Không dùng câu tổng duyệt trong chế độ chính thức")
        state["bank_override"] = candidate
        state["log"].append("Đã kiểm tra và nhập ngân hàng Vòng 1, Vòng 3")
        self.new_slot()

    def question(self):
        s = self.s
        reserve = s["swaps"].get(self.key())
        if reserve is not None or s["bank"] == "reserve":
            return self.active_bank["reserve"][str(s["round"])][s["index"] if reserve is None else reserve]
        return self.active_bank[str(s["round"])][s["index"]]

    def payload(self, role, team):
        s = self.s
        private = {"answers","log","practice","journal","swaps","consumed","marked","judging","finale_results","obstacle","final","bank_override"}
        d = {k:v for k,v in s.items() if k not in private}
        d.update(type="state", now=self.now(), role=role, team=team, rehearsal=self.mode!="competition",
                 finale_points={t:entry["points"] for t,entry in s["finale_results"].items()},
                 submitted=list(s["answers"]), practice_submitted=list(s["practice"]),
                 mine=s["answers"].get(str(team)) if role=="team" else None)
        if d["mine"]:
            d["mine"] = {k:v for k,v in d["mine"].items() if k!="received_ns"}
        d["my_practice"] = s["practice"].get(str(team)) if role=="team" else None
        q = self.question()
        d["question"] = {k:q[k] for k in ("text","options") if k in q} if role=="admin" or s["opened"] else {}
        if s["round"]==3:
            can_view = role in ("admin","judge") or (role=="team" and team==s["turn"]) or (
                role=="screen" and s["finale_stage"] in ("present", "scoring", "published")
            )
            if not s["opened"] or not can_view:
                d["question"] = {}
            elif role=="judge":
                d["question"]["guide"] = q["guide"]
            if role=="judge":
                d["my_ballot"] = s["judging"].get(str(team))
        if role == "admin" or s["revealed"] and s["round"]!=3:
            for key in ("correct","guide"):
                if key in q:
                    d["question"][key] = q[key]
        if s["round"] == 2 and (role=="admin" or s["keyword_revealed"]):
            d["question"]["keyword"] = self.q["2"][0]["keyword"]
        if s["round"]==2 and s["obstacle"] is not None:
            obstacle = s["obstacle"]
            image = obstacle["image"]
            card = self.obstacles[obstacle["images"][image]]
            clue = obstacle["clue"]
            owner = obstacle["owners"][image] if len(obstacle["owners"])==6 else None
            d["obstacle"] = {key:obstacle[key] for key in ("step","image","clue","opened","winner")}
            d["obstacle"].update(owner=owner, draw_turn=next(iter(obstacle["draws"]),None))
            d["question"] = {}
            tiles = card.get("tiles",[])
            if role=="screen" and tiles and obstacle["step"] not in ("draw","complete"):
                allowed = range(4) if obstacle["solution"] else obstacle["opened"]
                d["obstacle"]["tiles"] = {i:tiles[i] for i in allowed}
            if clue is not None:
                text, answer = card["clues"][clue]
                d["question"]["text"] = text
                if role=="admin" or clue in obstacle["opened"]:
                    d["question"]["correct"] = answer
            if role=="admin" or obstacle["solution"]:
                d["question"]["keyword"] = card["keyword"]
        final = s["final"]
        if final:
            ties = final["eligible"]
            d["final"] = {key:final[key] for key in ("step","eligible","index","winner")}
            d["final"]["rows"] = self.results()
            d["question"] = {}
            d["submitted"] = list(final["answers"])
            d["mine"] = {"answer":final["answers"][str(team)]["answer"]} if role=="team" and str(team) in final["answers"] else None
            if final["step"] in ("preview","open","closed","result"):
                question = self.ties[final["index"]]
                d["question"] = {key:question[key] for key in ("text","options")}
                if role=="admin" or final["step"]=="result":
                    d["question"]["correct"] = question["correct"]
            d["eligible"] = ties
        if role == "admin":
            d.update(answers=s["answers"], practice=s["practice"], log=s["log"][-30:],
                     reserve_used=s["consumed"], reserve_index=s["swaps"].get(self.key()), can_undo=bool(s["journal"]) and s["journal"][-1][0].startswith(f'Điều chỉnh vòng {s["round"]} ·'))
            d["finale_results"] = s["finale_results"]
            d["judging"] = s["judging"]
            d["judge_count"] = self.judge_count
            d["main_count"] = COUNTS[str(s["round"])]
            d["reserve_titles"] = [x["text"] for x in self.active_bank["reserve"][str(s["round"])]]
        return d

    def signed(self):
        data = {"version":2,"bank_fingerprint":self.fingerprint,"mode":self.mode,"state":self.s}
        blob = json.dumps(data, sort_keys=True, separators=(",",":"), ensure_ascii=False).encode()
        return {**data,"signature":hmac.new(self.secret,blob,"sha256").hexdigest()}

    def decode(self, document):
        data = {k:document[k] for k in ("version","bank_fingerprint","mode","state")}
        blob = json.dumps(data, sort_keys=True, separators=(",",":"), ensure_ascii=False).encode()
        if not hmac.compare_digest(hmac.new(self.secret,blob,"sha256").hexdigest(),str(document["signature"])):
            raise ValueError("Bản sao không có chữ ký hợp lệ")
        if data["version"]!=2 or data["bank_fingerprint"]!=self.fingerprint or data["mode"]!=self.mode:
            raise ValueError("Bản sao không cùng ngân hàng hoặc chế độ")
        defaults = initial()
        state = data["state"]
        added = {"paused_remaining", "paused_phase", "round_one_result", "finale_stage", "judging", "finale_results", "obstacle", "final", "round_scores", "bank_override"}
        if not isinstance(state, dict) or set(defaults)-added-set(state) or set(state)-set(defaults):
            raise ValueError("Cấu trúc bản sao không đúng")
        return {**defaults, **state}

    def save(self):
        temporary = self.path.with_name(self.path.name+".tmp")
        blob = json.dumps(self.signed(),ensure_ascii=False)
        fd = os.open(temporary,os.O_WRONLY|os.O_CREAT|os.O_TRUNC,0o600)
        with os.fdopen(fd,"w",encoding="utf8") as f:
            f.write(blob)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temporary,self.path)

    def publish(self):
        for role,team,queue in self.clients.values():
            if queue.full():
                queue.get_nowait()
            queue.put_nowait(json.dumps(self.payload(role,team),ensure_ascii=False))

    def record(self, message, deltas):
        self.s["journal"].append((message, deltas))
        self.s["log"].append(message)
        for t,p in deltas:
            self.change_points(t,p)

    def change_points(self, team, delta):
        state = self.s
        scores = state["round_scores"][state["round"]-1]
        scores[team] = round(scores[team]+delta,1)
        state["scores"][team] = round(state["scores"][team]+delta,1)

    def results(self):
        state = self.s
        groups = state["final"]["groups"] if state["final"] else score_groups(state["scores"])
        return result_rows(state["scores"],groups,state["round_scores"])

    def export_results(self, fmt):
        final = self.s["final"]
        if not final or final["step"]!="done":
            raise ValueError("Chỉ xuất kết quả sau khi chốt thứ hạng")
        headings = ("Hạng","Đội","Vòng 1","Vòng 2","Vòng 3","Tổng điểm")
        rows = self.results()
        values = [tuple(row[key] for key in ("rank","team","round1","round2","round3","total")) for row in rows]
        if fmt=="json":
            blob = json.dumps(rows,ensure_ascii=False,indent=2).encode()
        elif fmt=="csv":
            stream = io.StringIO(newline="")
            writer = csv.writer(stream)
            writer.writerow(headings)
            writer.writerows(values)
            blob = stream.getvalue().encode("utf-8-sig")
        elif fmt=="xlsx":
            book = Workbook()
            sheet = book.active
            sheet.title = "Xếp hạng"
            sheet.append(headings)
            for row in values:
                sheet.append(row)
            sheet.freeze_panes = "A2"
            stream = io.BytesIO()
            book.save(stream)
            blob = stream.getvalue()
        else:
            raise ValueError("Định dạng xuất không hợp lệ")
        return dict(type="results_file",name=f"pks-ket-qua.{fmt}",content=base64.b64encode(blob).decode())

    def apply_final(self, role, team, m, received_ns):
        state = self.s
        final = state["final"]
        action = m.get("action")
        if m.get("slot")!=state["slot"]:
            raise ValueError("Lượt câu phụ đã thay đổi")
        if final["step"]=="done":
            raise ValueError("Đã công bố kết quả chung cuộc")
        if state["paused_remaining"] is not None:
            raise ValueError("Đồng hồ câu phụ đang tạm dừng")
        if role=="team" and action=="answer" and final["step"]=="open":
            value = m.get("value")
            if (team not in final["eligible"] or str(team) in final["answers"]
                    or value not in ("A","B","C","D") or time.monotonic()>=self.due):
                raise ValueError("Đáp án câu phụ không hợp lệ")
            final["answers"][str(team)] = {"answer":value,"received_ns":received_ns}
            if len(final["answers"])==len(final["eligible"]):
                final["step"] = "closed"
                state.update(phase="closed",deadline=0)
                self.due = 0
            return True
        if role!="admin":
            raise ValueError("Không có quyền điều khiển câu phụ")
        step = final["step"]
        if action=="tie_start" and step=="preview":
            final["step"] = "open"
            state.update(phase="open",slot=secrets.token_hex(8))
            self.deadline(15)
        elif action=="tie_reveal" and step=="closed":
            correct = self.ties[final["index"]]["correct"]
            final["winner"] = settle_tie(final["groups"],final["answers"],correct)
            final["step"] = "result"
            if final["winner"] is not None:
                state["log"].append(f'Câu phụ {final["index"]+1}: ưu tiên đội {final["winner"]+1}')
        elif action=="tie_next" and step=="result":
            eligible = next_tie(final["groups"])
            if not eligible:
                final["step"] = "done"
                return True
            index = final["index"]+1
            if index>=len(self.ties):
                raise ValueError("Đã hết câu phụ, chưa thể công bố đủ thứ hạng")
            final.update(index=index,eligible=eligible,step="preview",answers={},winner=None)
            state.update(slot=secrets.token_hex(8),deadline=0,expired=False)
        else:
            raise ValueError("Thao tác chưa được phép trong lượt câu phụ")
        return True

    def new_slot(self):
        self.due = 0
        self.s.update(phase="idle",deadline=0,answers={},buzz=[],revealed=False,opened=False,
                      expired=False,eligible=TEAMS[:],kind="question",slot=secrets.token_hex(8),
                      paused_remaining=None,paused_phase=None,round_one_result=[])

    def expire(self):
        if self.due and time.monotonic()>=self.due:
            self.due=0
            self.s.update(phase="closed", expired=True)
            if self.s["final"] and self.s["final"]["step"]=="open":
                self.s["final"]["step"] = "closed"
                return True
            if self.s["round"]==2 and self.s["obstacle"] is not None:
                expire_obstacle(self.s)
            if self.s["round"]==3:
                phase = self.s["finale_stage"]
                if phase in ("prepare","present"):
                    self.s["finale_stage"] = "ready" if phase=="prepare" else "scoring"
            return True
        return False

    def ballot(self, judge, message):
        state = self.s
        key = str(judge)
        if state["finale_stage"]!="scoring" or key in state["judging"] or message.get("slot")!=state["slot"]:
            raise ValueError("Chưa đến lượt chấm hoặc phiếu đã được ghi nhận")
        values = message.get("criteria")
        if not isinstance(values,list) or len(values)!=3:
            raise ValueError("Cần đủ ba tiêu chí chấm điểm")
        state["judging"][key] = [number(value,0,limit)
                                 for value,limit in zip(values,(40,30,30))]

    def apply(self, role, team, m, received_ns=None):
        s = self.s
        a = m.get("action")
        if s["final"] and a not in ("ping","audio","stage_ready","pause","resume","restore"):
            return self.apply_final(role,team,m,self.receipt_time() if received_ns is None else received_ns)
        if role=="judge":
            if a!="ballot":
                raise ValueError("Giám khảo chỉ có quyền nộp phiếu")
            self.ballot(team,m)
            return True
        if a=="ping":
            return False
        if s["round"]==2 and s["obstacle"] is not None:
            if isinstance(a,str) and a.startswith("ob_"):
                return apply_obstacle(self,role,team,m)
            if role=="team" or a not in ("stage_ready","audio","round","pause","resume","restore"):
                raise ValueError("Sử dụng bảng điều khiển tiến trình vòng 2")
        if role=="screen":
            if a!="stage_ready" or type(m.get("ready")) is not bool:
                raise ValueError("Màn hình chỉ có quyền trình chiếu")
            s["stage_ready"] = m["ready"]
            return True
        if role=="team":
            if m.get("slot")!=s["slot"]:
                raise ValueError("Lượt đã thay đổi, hãy kiểm tra màn hình")
            t = str(team)
            if self.due and time.monotonic() >= self.due:
                raise ValueError("Đã hết thời gian")
            if a=="pick" and s["round"] in (2,3) and s["phase"]=="idle" and team==s["turn"]:
                if s["round"]==3:
                    if str(team) in s["finale_results"]:
                        raise ValueError("Đội đã hoàn thành vòng Về đích")
                    i = secrets.choice([item for item in TEAMS if item not in s["used"]])
                    s["finale_stage"] = "prepare"
                else:
                    i = number(m.get("value"),0,5)
                    if i in s["used"]:
                        raise ValueError("Ô đã được chọn")
                s.update(index=i, phase="open", eligible=[team], opened=True)
                s["used"].append(i)
                self.deadline(120 if s["round"]==3 else 30)
            elif a=="answer" and s["round"]==1 and s["phase"]=="open" and t not in s["answers"] and m.get("value") in tuple("ABCD"):
                received_ns = self.receipt_time() if received_ns is None else received_ns
                elapsed = ROUND_ONE_SECONDS - (self.due-time.monotonic())
                s["answers"][t] = dict(answer=m["value"], received_ns=received_ns,
                                       seconds=round(max(0, elapsed), 3))
                if len(s["answers"]) == len(TEAMS):
                    self.due = 0
                    s.update(phase="closed", deadline=0)
            elif a=="buzz" and s["phase"]=="buzz" and team in s["eligible"] and not s["buzz"]:
                s["buzz"].append(team)
                s.update(phase="closed",deadline=0)
                self.due=0
            else:
                raise ValueError("Thao tác không hợp lệ trong lượt này")
            return True
        if role!="admin":
            raise ValueError("Không có quyền điều hành")
        if s["paused_remaining"] is not None and a not in {
            "audio", "resume", "restore", "replace_round_one"
        }:
            raise ValueError("Lượt đang tạm dừng")
        if a=="audio":
            audio=s["audio"]
            if "cue" in m:
                if m["cue"] not in CUES:
                    raise ValueError("Âm thanh không hợp lệ")
                audio.update(seq=audio["seq"]+1,cue=m["cue"])
            elif "mute" in m and type(m["mute"]) is bool:
                audio["mute"]=m["mute"]
            elif "volume" in m:
                audio["volume"]=number(m["volume"],0,100)
            else: raise ValueError("Thiếu lệnh âm thanh")
        elif a=="import_bank":
            self.set_editable_bank(m)
        elif a=="rank_final" and s["round"]==3 and len(s["finale_results"])==6:
            groups = score_groups(s["scores"])
            eligible = next_tie(groups)
            if eligible and not self.ties:
                raise ValueError("Cần cấu hình ngân hàng câu phụ PKS_TIE_PATH")
            s["final"] = dict(groups=groups,eligible=eligible,index=0,answers={},
                              winner=None,step="preview" if eligible else "done")
            s.update(slot=secrets.token_hex(8),expired=False,deadline=0)
        elif a=="round":
            r=number(m.get("value"),1,3)
            if self.mode=="competition" and r==2 and not self.obstacles:
                raise ValueError("Chưa cấu hình bộ hình chính thức PKS_OBSTACLE_PATH")
            if s["round"]==2 and s["obstacle"] is not None and r==3 and s["obstacle"]["step"]!="complete":
                raise ValueError("Chưa hoàn tất sáu hình ảnh")
            if self.mode=="competition" and (r!=s["round"]+1 or s["phase"]!="closed" or (s["round"]==1 and (s["index"]!=9 or not s["revealed"]))):
                raise ValueError("Chưa hoàn tất vòng trước hoặc vòng đã khóa")
            if self.mode!="competition" and s["phase"] in ("open","buzz"):
                raise ValueError("Đóng lượt hiện hành trước khi chuyển vòng")
            s.update(round=r,index=0,turn=0,tiles=[],used=[],blocked=[],keyword_revealed=False,finale_stage=None,judging={})
            s["obstacle"] = initial_obstacle() if r==2 and self.obstacles else None
            self.new_slot()
        elif a=="bank":
            value=m.get("value")
            if value not in ("main","reserve") or s["opened"] or s["round"]!=1 or s["index"]!=0 or s["consumed"] or s["scores"]!=[0]*6:
                raise ValueError("Chỉ đổi toàn bộ ngân hàng trước khi bắt đầu")
            s["bank"]=value
        elif a=="reserve":
            index=number(m.get("value"),0,len(self.active_bank["reserve"][str(s["round"])])-1)
            target=number(m.get("target",s["index"]),0,COUNTS[str(s["round"])]-1)
            key=f'{s["round"]}:{index}'
            if s["opened"] or s["phase"]!="idle" or s["bank"]!="main" or key in s["consumed"] or (s["round"]!=1 and target in s["used"]) or (s["round"]==1 and target<s["index"]) or f'{s["round"]}:{target}' in s["swaps"]:
                raise ValueError("Chỉ dùng một câu dự phòng chưa dùng trước khi mở lượt")
            s["swaps"][f'{s["round"]}:{target}']=index
            s["consumed"].append(key)
        elif a=="turn" and s["phase"]=="idle" and s["round"]!=1:
            t=number(m.get("value"),0,5)
            if s["round"]==3 and str(t) in s["finale_results"]:
                raise ValueError("Đội này đã nộp bài")
            s["turn"]=t
        elif a=="replace_round_one" and s["round"]==1 and s["phase"]=="closed":
            index = number(m.get("value"),0,len(self.active_bank["reserve"]["1"])-1)
            reason = m.get("reason")
            key = f"1:{index}"
            if s["bank"]!="main" or key in s["consumed"]:
                raise ValueError("Cần chọn câu dự phòng chưa dùng")
            if not isinstance(reason,str) or not 1 <= len(reason.strip()) <= 300:
                raise ValueError("Cần ghi lý do đã được BGK xác nhận")
            result = s["round_one_result"]
            if result and not s["revealed"]:
                raise ValueError("Trạng thái điểm không hợp lệ")
            label = f'Hủy câu {s["index"]+1} vòng 1: {reason.strip()}'
            for row in result:
                self.change_points(row["team"],-row["points"])
            s["journal"] = [(entry, delta) for entry, delta in s["journal"]
                            if entry != f'Chấm câu {s["index"]+1}']
            s["log"].append(label)
            s["swaps"][self.key()] = index
            s["consumed"].append(key)
            self.new_slot()
        elif a=="preview" and s["round"]==1 and s["phase"]=="idle":
            s["opened"] = True
        elif a=="open" and s["round"]==1 and s["phase"]=="idle":
            if "duration" in m:
                number(m["duration"], 1, 600)
            s.update(phase="open", opened=True, eligible=TEAMS[:], slot=secrets.token_hex(8))
            self.deadline(ROUND_ONE_SECONDS)
        elif a=="pause" and s["phase"] in ("open","buzz"):
            self.pause()
        elif a=="close" and s["round"]==2 and s["phase"] in ("open","buzz"):
            self.due=0
            s.update(phase="closed", deadline=0)
        elif a=="resume" and s["phase"]=="closed" and s["paused_remaining"] is not None:
            remaining = s["paused_remaining"]
            s.update(phase=s["paused_phase"],
                     paused_remaining=None, paused_phase=None, deadline=self.now()+remaining)
            self.due = time.monotonic()+remaining
        elif a=="present" and s["round"]==3 and s["finale_stage"]=="ready":
            s.update(phase="open", finale_stage="present")
            self.deadline(180)
        elif a=="finish_present" and s["round"]==3 and s["finale_stage"]=="present":
            self.due=0
            s.update(deadline=0, phase="closed", finale_stage="scoring")
        elif a=="ballot" and s["round"]==3:
            judge = number(m.get("judge"),0,self.judge_count-1)
            self.ballot(judge,m)
        elif a=="publish_finale" and s["round"]==3 and s["finale_stage"]=="scoring":
            if len(s["judging"])!=self.judge_count:
                raise ValueError("Chưa đủ phiếu chấm")
            total = sum(sum(ballot) for ballot in s["judging"].values())
            average = (Decimal(total)/self.judge_count).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
            t = s["turn"]
            s["finale_results"][str(t)] = {
                "points":float(average), "question":self.question()["text"], "ballots":copy.deepcopy(s["judging"])
            }
            self.record(f"Về đích đội {t+1}", [[t,float(average)]])
            s["finale_stage"] = "published"
        elif a=="reveal" and s["round"]!=3 and s["opened"] and s["phase"]=="closed" and not s["revealed"]:
            if s["round"]==1 and s["paused_remaining"] is not None:
                raise ValueError("Tiếp tục đồng hồ trước khi công bố điểm")
            s["revealed"]=True
            if s["round"]==1:
                if any("received_ns" not in entry for entry in s["answers"].values()):
                    raise ValueError("Lượt V2 thiếu thời điểm nhận. Hãy chạy với tệp trạng thái V3 riêng.")
                result = rank_correct_answers(s["answers"], self.question()["correct"])
                s["round_one_result"] = result
                self.record(f'Chấm câu {s["index"]+1}', [[x["team"],x["points"]] for x in result])
        elif a=="next" and s["phase"]=="closed" and s["opened"]:
            if s["round"]==1:
                if not s["revealed"] or s["index"]>=9: raise ValueError("Chưa thể chuyển câu")
                s["index"]+=1
            else:
                if len(s["used"])>=6: raise ValueError("Đã hết ô của vòng")
                if s["round"]==3:
                    if s["finale_stage"]!="published":
                        raise ValueError("Cần công bố điểm đội hiện tại")
                    s["turn"]=next(t for t in TEAMS if str(t) not in s["finale_results"])
                    s.update(finale_stage=None,judging={})
                else:
                    s["turn"]=(s["turn"]+1)%6
                s["index"]=next(i for i in TEAMS if i not in s["used"])
            self.new_slot()
        elif a=="buzzopen" and s["round"]==2 and s["opened"] and s["phase"]=="closed":
            kind=m.get("kind")
            if kind not in ("question","keyword") or (kind=="question" and s["revealed"]): raise ValueError("Loại chuông không hợp lệ lúc này")
            duration=number(m.get("duration",20),1,600)
            if kind=="keyword" and s["keyword_revealed"]: raise ValueError("Từ khóa đã công bố")
            s.update(phase="buzz",buzz=[],kind=kind,slot=secrets.token_hex(8))
            s["eligible"]=[t for t in TEAMS if (t not in s["blocked"] if kind=="keyword" else t!=s["turn"])]
            self.deadline(duration)
        elif a=="block" and s["round"]==2 and s["kind"]=="keyword" and s["phase"]=="closed" and len(s["buzz"])==1:
            if s["buzz"][0] not in s["blocked"]: s["blocked"].append(s["buzz"][0])
        elif a=="tile" and s["round"]==2 and s["phase"]=="closed" and s["opened"] and s["index"] not in s["tiles"]:
            s["tiles"].append(s["index"])
        elif a=="keyword_reveal" and s["round"]==2 and s["phase"]=="closed":
            s["keyword_revealed"]=True
        elif a=="score" and s["phase"] not in ("open","buzz"):
            t=number(m.get("team"),0,5)
            p=number(m.get("points"),-1000,1000)
            reason = m.get("reason")
            if not isinstance(reason,str) or not 1 <= len(reason.strip()) <= 300:
                raise ValueError("Cần lý do điều chỉnh do BGK xác nhận")
            self.record(f'Điều chỉnh vòng {s["round"]} · Đội {t+1}: {p:+d} điểm · {reason.strip()}',[[t,p]])
        elif a=="undo" and s["phase"] not in ("open","buzz") and s["journal"]:
            if not s["journal"][-1][0].startswith(f'Điều chỉnh vòng {s["round"]} ·'):
                raise ValueError("Dùng chức năng hủy và thay câu để đảo điểm vòng 1")
            label,d=s["journal"].pop()
            for t,p in d: self.change_points(t,-p)
            if label.startswith("Thực hành") and d and d[0][0] in s["marked"]: s["marked"].remove(d[0][0])
            s["log"].append("Hoàn tác: "+label)
        elif a=="restore" and s["phase"] not in ("open","buzz"):
            incoming=self.decode(m["backup"])
            # Keep a separate signed copy of the current event before replacing it.
            safety=self.path.with_name(self.path.name+".previous-"+secrets.token_hex(5))
            fd=os.open(safety,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
            with os.fdopen(fd,"w",encoding="utf8") as f: json.dump(self.signed(),f,ensure_ascii=False)
            self.s=incoming
            self.pause()
            self.s["stage_ready"]=s["stage_ready"]
        else:
            raise ValueError("Thao tác không hợp lệ lúc này")
        return True


@asynccontextmanager
async def lifespan(app):
    arena=Arena()
    app.state.arena=arena
    async def tick():
        while True:
            await asyncio.sleep(.1)
            async with arena.lock:
                if arena.expire():
                    try: arena.save()
                    except OSError: app.state.storage_fault=True
                    arena.publish()
    app.state.storage_fault=False
    task=asyncio.create_task(tick())
    try: yield
    finally:
        task.cancel()
        with suppress(asyncio.CancelledError): await task


app=FastAPI(title="PKS QUIZ ARENA",lifespan=lifespan,docs_url=None,redoc_url=None,openapi_url=None)


@app.get("/health")
def health():
    return {"ok":True, "storage_warning":app.state.storage_fault,
            "version":os.getenv("RENDER_GIT_COMMIT","local")}


@app.get("/")
def home():
    return FileResponse(BASE/"index.html", headers={"Cache-Control":"no-store","X-Content-Type-Options":"nosniff","Referrer-Policy":"no-referrer","Content-Security-Policy":"default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self' ws: wss:; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"})


@app.get("/arena.js")
def script():
    return FileResponse(BASE/"arena.js",media_type="application/javascript",headers={"Cache-Control":"no-store","X-Content-Type-Options":"nosniff"})


@app.get("/results")
def retired_results():
    return JSONResponse({"error":"Xuất kết quả từ màn hình điều hành"},410,headers={"Cache-Control":"no-store"})


@app.websocket("/ws")
async def socket(ws:WebSocket):
    arena=app.state.arena
    origin=ws.headers.get("origin")
    host=ws.headers.get("host","")
    try: valid_origin=origin and urlsplit(origin).scheme in ("http","https") and urlsplit(origin).netloc.lower()==host.lower()
    except ValueError: valid_origin=False
    if not valid_origin:
        await ws.close(code=1008)
        return
    await ws.accept()
    connection=None
    writer=None
    queue=None
    try:
        ip=ws.client.host if ws.client else "unknown"
        now=time.monotonic()
        while arena.admissions and arena.admissions[0]<now-60: arena.admissions.popleft()
        arena.failures={k:v for k,v in arena.failures.items() if v[0]>now}
        if len(arena.admissions)>=240 or arena.failures.get(ip,(0,0))[1]>=12:
            await ws.send_json({"type":"error","fatal":True,"error":"Quá nhiều lượt đăng nhập. Thử lại sau."})
            await ws.close(code=1008)
            return
        arena.admissions.append(now)
        raw=await asyncio.wait_for(ws.receive_text(),8)
        if len(raw)>1024: raise ValueError("Thông tin đăng nhập quá dài")
        cred=json.loads(raw)
        if not isinstance(cred,dict): raise ValueError("Lệnh không hợp lệ")
        role=cred.get("role")
        team=cred.get("team") if role in ("team","judge") else -1
        code=cred.get("code","")
        if not isinstance(role,str):
            raise ValueError("Vai trò không hợp lệ")
        expected = {"admin":arena.pin, "screen":arena.stage_code}.get(role)
        role_codes = {"team":arena.codes, "judge":arena.judge_codes}.get(role, ())
        if type(team) is int and 0 <= team < len(role_codes):
            expected = role_codes[team]
        if expected is None or not isinstance(code,str) or not hmac.compare_digest(code.encode(),expected.encode()):
            exp,n=arena.failures.get(ip,(now+60,0))
            arena.failures[ip]=(exp,n+1)
            await ws.send_json({"type":"error","fatal":True,"error":"Sai mã truy cập"})
            await ws.close(code=1008)
            return
        async with arena.lock:
            if any((r,t)==(role,team) for r,t,_ in arena.clients.values()):
                await ws.send_json({"type":"error","fatal":False,"error":"Vai trò này đã kết nối ở thiết bị khác"})
                await ws.close(code=1008)
                return
            connection=(role,team)
            queue=asyncio.Queue(maxsize=1)
            arena.clients[ws]=(*connection,queue)
            queue.put_nowait(json.dumps(arena.payload(role,team),ensure_ascii=False))
        # One writer per socket. Slow clients cannot delay the referee or other clients.
        send_lock=asyncio.Lock()
        async def send_message(payload):
            async with send_lock: await asyncio.wait_for(ws.send_text(payload),2)
        async def write_states():
            try:
                while True: await send_message(await queue.get())
            except Exception:
                with suppress(Exception): await ws.close(code=1011)
        writer=asyncio.create_task(write_states())
        incoming=deque()
        while True:
            raw=await ws.receive_text()
            received_ns=arena.receipt_time()
            current=time.monotonic()
            while incoming and incoming[0]<current-1: incoming.popleft()
            if len(incoming)>=40:
                await ws.close(code=1008)
                return
            incoming.append(current)
            limit=1_000_000 if role=="admin" else 12_000
            if len(raw)>limit:
                await ws.close(code=1009)
                return
            try:
                m=json.loads(raw)
                if not isinstance(m,dict): raise ValueError("Lệnh không hợp lệ")
                a=m.get("action")
                if a=="ping":
                    await send_message(json.dumps({"type":"pong","client":m.get("client"),"now":arena.now()}))
                    continue
                reply=None
                async with arena.lock:
                    if arena.expire():
                        try: arena.save()
                        except OSError: app.state.storage_fault=True
                        arena.publish()
                    if a=="bank_template" and role=="admin":
                        demo = read_bank(BASE/"questions.rehearsal.json")
                        content=base64.b64encode(export_template(demo)).decode()
                        reply=json.dumps(dict(type="results_file",name="PKS-Mau-nhap-V1-V3.xlsx",content=content))
                    elif a=="export_results" and role=="admin":
                        reply=json.dumps(arena.export_results(m.get("format")))
                    elif a=="export" and role=="admin":
                        reply={"type":"backup","backup":arena.signed()}
                        reply=json.dumps(reply,ensure_ascii=False)
                    else:
                        prior=copy.deepcopy(arena.s)
                        due=arena.due
                        try:
                            updated=arena.apply(role,team,m,received_ns)
                            if updated and a!="stage_ready":
                                arena.save()
                        except Exception:
                            arena.s,arena.due=prior,due
                            raise
                        if updated:
                            if a!="stage_ready": app.state.storage_fault=False
                            arena.publish()
                if reply: await send_message(reply)
            except (AttributeError,ValueError,TypeError,KeyError,IndexError) as e:
                message=str(e) if type(e) is ValueError else "Lệnh không hợp lệ"
                await send_message(json.dumps({"type":"error","error":message},ensure_ascii=False))
            except OSError:
                app.state.storage_fault=True
                await send_message(json.dumps({"type":"error","error":"Không ghi được dữ liệu. Lệnh chưa áp dụng."},ensure_ascii=False))
    except (WebSocketDisconnect,asyncio.TimeoutError,AttributeError,ValueError,RuntimeError):
        with suppress(Exception): await ws.close(code=1008)
    finally:
        if writer:
            writer.cancel()
            with suppress(asyncio.CancelledError): await writer
        async with arena.lock:
            if arena.clients.pop(ws,None) is not None and connection[0]=="screen":
                arena.s["stage_ready"]=False
                arena.publish()
