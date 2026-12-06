import copy
import json
import os
import tempfile
import time
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from app import Arena, app, read_bank, rank_correct_answers

CONFIG={"PKS_ADMIN_PIN":"qa_admin_9a","PKS_STAGE_CODE":"qa_stage_b3",
        "PKS_TEAM_CODES":",".join(f"qa_team_{t}_7" for t in range(6)),
        "PKS_BACKUP_KEY":"qa_key_do_not_use_in_production_F5","PKS_MODE":"rehearsal",
        "PKS_JUDGE_CODES":"qa_judge_0,qa_judge_1,qa_judge_2","PKS_JUDGE_COUNT":"3"}
HEADERS={"Origin":"http://testserver"}


class TestArena(unittest.TestCase):
    def setUp(self):
        self.stack=ExitStack()
        self.addCleanup(self.stack.close)
        root=Path(self.stack.enter_context(tempfile.TemporaryDirectory()))
        self.file=root/"state.json"
        self.stack.enter_context(patch.dict(os.environ,{**CONFIG,"PKS_STATE_PATH":str(self.file),"PKS_BANK_PATH":""}))
        self.client=self.stack.enter_context(TestClient(app))
        self.a=app.state.arena

    def connect(self,role,team=-1,code=None):
        ws=self.stack.enter_context(self.client.websocket_connect("/ws",headers=HEADERS))
        default=CONFIG["PKS_ADMIN_PIN" if role=="admin" else "PKS_STAGE_CODE"] if role!="team" else f"qa_team_{team}_7"
        ws.send_json({"role":role,"team":team,"code":default if code is None else code})
        return ws,ws.receive_json()

    def act(self,ws,action,**kw):
        ws.send_json({"action":action,"slot":self.a.s["slot"],**kw})
        return ws.receive_json()

    def test_public_health_and_data_not_served(self):
        self.assertTrue(self.client.get("/health").json()["ok"])
        self.assertEqual(self.client.get("/").status_code,200)
        self.assertEqual(self.client.get("/arena.js").status_code,200)
        for path in ["/questions.json","/state.json","/docs","/openapi.json"]:
            self.assertEqual(self.client.get(path).status_code,404)
        self.assertEqual(self.client.get("/results").status_code,410)

    def test_role_auth_duplicate_and_stage_cannot_control(self):
        _,err=self.connect("screen",code="invalid")
        self.assertTrue(err["fatal"])
        t,state=self.connect("team",0)
        self.assertEqual(state["question"],{})
        _,err=self.connect("team",0)
        self.assertIn("đã kết nối",err["error"])
        screen,_=self.connect("screen")
        self.assertEqual(self.act(screen,"score",team=0,points=99)["type"],"error")
        self.assertEqual(self.act(t,"export")["type"],"error")
        self.assertEqual(self.a.s["scores"],[0]*6)

    def test_wrong_origin(self):
        from starlette.websockets import WebSocketDisconnect
        with self.assertRaises(WebSocketDisconnect):
            with self.client.websocket_connect("/ws",headers={"Origin":"https://example.invalid"}): pass

    def test_validation_and_server_timer(self):
        admin,_=self.connect("admin")
        self.assertEqual(self.act(admin,"open",duration=-1)["type"],"error")
        self.assertEqual(self.act(admin,"reveal")["type"],"error")
        self.assertEqual(self.act(admin,"open",duration=1)["phase"],"open")
        self.assertEqual(self.a.s["duration"],15)
        self.a.due=time.monotonic()-1
        tick=admin.receive_json()
        self.assertTrue(tick["expired"])
        self.assertEqual(tick["phase"],"closed")
        self.assertEqual(self.act(admin,"reveal")["phase"],"closed")

    def test_only_own_answer_until_reveal_and_single_score(self):
        admin,_=self.connect("admin")
        t,_=self.connect("team",0)
        stage,_=self.connect("screen")
        correct=self.a.question()["correct"]
        self.act(admin,"open",duration=20)
        self.assertNotIn("correct",t.receive_json()["question"])
        self.assertNotIn("correct",stage.receive_json()["question"])
        self.assertEqual(self.act(t,"answer",value=correct)["mine"]["answer"],correct)
        self.assertNotIn("answers",stage.receive_json())
        admin.receive_json()
        self.assertEqual(self.act(t,"answer",value="D")["type"],"error")
        self.a.due=time.monotonic()-1
        admin.receive_json();t.receive_json();stage.receive_json()
        self.act(admin,"reveal");t.receive_json()
        self.assertEqual(stage.receive_json()["question"]["correct"],correct)
        self.assertEqual(self.act(admin,"reveal")["type"],"error")
        self.assertEqual(self.a.s["scores"][0],10)

    def test_round_one_shared_rank_and_wrong_answer(self):
        answers = {
            str(team): dict(answer=answer, received_ns=when)
            for team, (answer, when) in enumerate(
                [("A", 21), ("B", 5), ("A", 13), ("A", 13), ("A", 23), ("A", 28)]
            )
        }
        actual = [(row["team"], row["rank"], row["points"])
                  for row in rank_correct_answers(answers, "A")]
        self.assertEqual(actual, [(2, 1, 10), (3, 1, 10), (0, 3, 8), (4, 4, 7), (5, 5, 6)])

    def test_round_one_pause_preserves_remaining_and_rejects_late_answers(self):
        a = self.a
        a.apply("admin", -1, {"action": "preview"})
        self.assertNotIn("correct", a.payload("team", 0)["question"])
        with self.assertRaises(ValueError):
            a.apply("team", 0, {"action": "answer", "slot": a.s["slot"], "value": "A"})
        a.apply("admin", -1, {"action": "open"})
        a.due = time.monotonic() + 5
        a.apply("admin", -1, {"action": "pause"})
        remaining = a.s["paused_remaining"]
        self.assertAlmostEqual(5, remaining, places=1)
        with self.assertRaises(ValueError):
            a.apply("admin", -1, {"action": "reveal"})
        a.apply("admin", -1, {"action": "resume"})
        self.assertAlmostEqual(remaining, a.due-time.monotonic(), places=1)
        a.due = time.monotonic()-1
        with self.assertRaises(ValueError):
            a.apply("team", 0, {"action": "answer", "slot": a.s["slot"], "value": "A"})

    def test_round_one_replaces_voided_question_and_removes_awards(self):
        a = self.a
        a.apply("admin", -1, {"action": "open"})
        for team in range(6):
            a.apply("team", team, {"action": "answer", "slot": a.s["slot"],
                                  "value": a.question()["correct"]}, received_ns=team)
        a.apply("admin", -1, {"action": "reveal"})
        self.assertEqual(a.s["scores"], [10, 9, 8, 7, 6, 5])
        a.apply("admin", -1, {"action": "replace_round_one", "value": 0,
                              "reason": "BGK xác nhận đáp án đã bị lộ"})
        self.assertEqual(a.s["scores"], [0]*6)
        self.assertEqual(a.s["phase"], "idle")
        self.assertEqual(a.question(), a.q["reserve"]["1"][0])
        self.assertIn("BGK xác nhận", a.s["log"][-1])

    def test_use_reserve_before_open_and_once(self):
        admin,_=self.connect("admin")
        sample=self.a.q["reserve"]["1"][2]["text"]
        self.assertEqual(self.act(admin,"reserve",value=2,target=0)["question"]["text"],sample)
        self.assertEqual(self.act(admin,"reserve",value=2,target=1)["type"],"error")
        self.act(admin,"open",duration=20)
        self.assertEqual(self.act(admin,"reserve",value=3,target=0)["type"],"error")
        self.assertEqual(self.a.question()["text"],sample)

    def test_obstacle_draw_points_rights_and_replacement(self):
        a = self.a

        def ob(action, team=None, **kw):
            role = "admin" if team is None else "team"
            return a.apply(role,team,dict(action=action,slot=a.s["slot"],**kw))

        a.apply("admin",-1,{"action":"round","value":2})
        for team in range(6):
            ob("ob_draw",team)
        state=a.s["obstacle"]
        self.assertEqual(sorted(state["owners"]),list(range(6)))
        owner,guest,other = state["owners"][:3]
        ob("ob_choose",owner,value=1)
        visible = a.payload("team",owner)["question"]
        self.assertNotIn("correct",visible)
        self.assertNotIn("keyword",visible)
        self.assertNotIn("tiles",a.payload("team",owner)["obstacle"])
        self.assertEqual(a.payload("screen",-1)["obstacle"]["tiles"],{})
        ob("ob_start")
        self.assertEqual(a.s["duration"],15)
        ob("ob_judge",correct=False)
        ob("ob_steal")
        self.assertEqual(a.s["duration"],5)
        ob("ob_buzz",guest)
        self.assertEqual(a.s["duration"],10)
        with self.assertRaises(ValueError):
            ob("ob_buzz",other)
        ob("ob_judge",correct=True)
        self.assertEqual(a.s["scores"][guest],5)
        ob("ob_reveal")
        self.assertEqual(list(a.payload("screen",-1)["obstacle"]["tiles"]),[1])
        ob("ob_keyword")
        ob("ob_buzz",other)
        ob("ob_judge",correct=False)
        ob("ob_keyword")
        with self.assertRaises(ValueError):
            ob("ob_buzz",other)
        ob("ob_buzz",guest)
        ob("ob_judge",correct=True)
        self.assertEqual(a.s["scores"][guest],50)
        self.assertEqual(state["solved"][guest],1)
        self.assertEqual(state["step"],"image_done")
        ob("ob_replace",reason="BGK xác nhận lộ từ khóa")
        self.assertEqual(state["images"][0],6)
        self.assertEqual(a.s["scores"][guest],0)
        self.assertEqual(state["solved"][guest],0)
        self.assertEqual(state["blocked"],[])

    def test_judge_socket_uses_distinct_credentials_and_cannot_control(self):
        _,bad=self.connect("judge",0,code=CONFIG["PKS_ADMIN_PIN"])
        self.assertTrue(bad["fatal"])
        judge,state=self.connect("judge",0,code="qa_judge_0")
        self.assertEqual(state["role"],"judge")
        self.assertEqual(self.act(judge,"round",value=3)["type"],"error")
        self.assertEqual(self.act(judge,"ballot",criteria=[40,30,30])["type"],"error")

    def test_finale_timers_privacy_independent_ballots_and_publish(self):
        a = self.a
        a.apply("admin",-1,{"action":"round","value":3})
        a.apply("team",0,{"action":"pick","slot":a.s["slot"]})
        self.assertEqual(a.s["duration"],120)
        self.assertEqual(a.payload("team",1)["question"],{})
        self.assertEqual(a.payload("screen",-1)["question"],{})
        self.assertNotIn("guide",a.payload("team",0)["question"])
        with self.assertRaises(ValueError):
            a.apply("admin",-1,{"action":"present"})
        a.due=time.monotonic()-1
        a.expire()
        a.apply("admin",-1,{"action":"present"})
        self.assertEqual(a.s["duration"],180)
        self.assertIn("text",a.payload("screen",-1)["question"])
        self.assertIn("guide",a.payload("judge",0)["question"])
        self.assertEqual(a.payload("team",1)["question"],{})
        a.due=time.monotonic()-1
        a.expire()
        for role,judge,criteria in [("judge",0,[40,30,30]),("admin",1,[39,29,29]),("judge",2,[35,27,28])]:
            a.apply(role,judge,{"action":"ballot","judge":judge,"criteria":criteria,"slot":a.s["slot"]})
        with self.assertRaises(ValueError):
            a.apply("judge",0,{"action":"ballot","criteria":[40,30,30],"slot":a.s["slot"]})
        self.assertEqual(a.payload("screen",-1)["finale_points"],{})
        self.assertNotIn("judging",a.payload("screen",-1))
        a.apply("admin",-1,{"action":"publish_finale"})
        self.assertEqual(a.payload("screen",-1)["finale_points"],{"0":95.7})
        with self.assertRaises(ValueError):
            a.apply("admin",-1,{"action":"publish_finale"})
        previous=a.s["index"]
        a.apply("admin",-1,{"action":"next"})
        a.apply("team",1,{"action":"pick","slot":a.s["slot"]})
        self.assertNotEqual(a.s["index"],previous)

    def test_full_rehearsal_three_rounds_tie_and_exports(self):
        a = self.a

        def admin(action, **kw):
            return a.apply("admin",-1,dict(action=action,slot=a.s["slot"],**kw))

        def team(index,action,receipt=None,**kw):
            return a.apply("team",index,dict(action=action,slot=a.s["slot"],**kw),receipt)

        for question in range(10):
            admin("open")
            for index in range(6):
                team(index,"answer",receipt=1,value=a.question()["correct"])
            admin("reveal")
            if question<9:
                admin("next")
        admin("round",value=2)
        for index in range(6):
            team(index,"ob_draw")
        for owner in a.s["obstacle"]["owners"]:
            team(owner,"ob_choose",value=0)
            admin("ob_start")
            admin("ob_judge",correct=True)
            admin("ob_reveal")
            admin("ob_keyword")
            team(owner,"ob_buzz")
            admin("ob_judge",correct=True)
            admin("ob_next")
        admin("round",value=3)
        for index in range(6):
            team(index,"pick")
            a.due=time.monotonic()-1
            a.expire()
            admin("present")
            admin("finish_present")
            for judge in range(3):
                admin("ballot",judge=judge,criteria=[30,25,25])
            admin("publish_finale")
            if index<5:
                admin("next")
        self.assertEqual(a.s["round_scores"],[[100]*6,[100]*6,[80]*6])
        admin("rank_final")

        def answer_tie(receipt):
            admin("tie_start")
            self.assertNotIn("correct",a.payload("team",0)["question"])
            question=a.ties[a.s["final"]["index"]]
            for index in a.s["final"]["eligible"]:
                team(index,"answer",receipt=receipt(index),value=question["correct"])
            admin("tie_reveal")

        answer_tie(lambda _:1)
        self.assertIsNone(a.s["final"]["winner"])
        admin("tie_next")
        for index in range(5):
            answer_tie(lambda t:t+1)
            self.assertEqual(a.s["final"]["winner"],index)
            admin("tie_next")
        self.assertEqual(a.s["final"]["step"],"done")
        self.assertEqual([row["team"] for row in a.results()],[1,2,3,4,5,6])
        self.assertEqual(a.s["scores"],[280]*6)
        for fmt in ("xlsx","csv","json"):
            self.assertTrue(a.export_results(fmt)["content"])

    def test_import_export_template_and_bank_persists_without_leaking(self):
        from base64 import b64encode
        from bank_files import export_template
        a=self.a
        demo=read_bank("questions.rehearsal.json")
        raw=b64encode(export_template(demo)).decode()
        a.apply("admin",-1,dict(action="import_bank",filename="test.xlsx",content=raw))
        a.save()
        loaded=Arena()
        self.assertEqual(loaded.question()["text"],demo["1"][0]["text"])
        self.assertNotIn("bank_override",loaded.payload("team",0))
        loaded.apply("admin",-1,{"action":"open"})
        with self.assertRaises(ValueError):
            loaded.apply("admin",-1,dict(action="import_bank",filename="test.xlsx",content=raw))

    def test_signed_backup_restore_and_tamper_rejected(self):
        admin,_=self.connect("admin")
        self.act(admin,"score",team=2,points=40,reason="Ca kiểm thử")
        backup=self.act(admin,"export")["backup"]
        self.act(admin,"undo")
        bad=copy.deepcopy(backup);bad["state"]["scores"][0]=400
        self.assertEqual(self.act(admin,"restore",backup=bad)["type"],"error")
        self.assertEqual(self.act(admin,"restore",backup=backup)["scores"][2],40)
        self.assertEqual(Arena().s["scores"][2],40)
        self.assertEqual(len(list(self.file.parent.glob("state.json.previous-*"))),1)

    def test_output_error_keeps_existing_state(self):
        admin,_=self.connect("admin")
        self.act(admin,"score",team=0,points=10,reason="Ca kiểm thử")
        with patch.object(self.a,"save",side_effect=OSError("simulated")):
            self.assertEqual(self.act(admin,"score",team=0,points=90,reason="Ca kiểm thử")["type"],"error")
        self.assertEqual(self.a.s["scores"][0],10)
        self.assertEqual(Arena().s["scores"][0],10)

    def test_audio_stage_only_control_signal(self):
        admin,_=self.connect("admin")
        stage,_=self.connect("screen")
        self.assertTrue(self.act(stage,"stage_ready",ready=True)["stage_ready"])
        self.assertTrue(admin.receive_json()["stage_ready"])
        self.act(admin,"audio",volume=65);stage.receive_json()
        self.act(admin,"audio",cue="intro")
        self.assertEqual(stage.receive_json()["audio"],{"mute":False,"volume":65,"seq":1,"cue":"intro"})

    def test_rehearsal_44_and_no_competition_without_private_bank(self):
        q=read_bank("questions.json")
        self.assertEqual([len(q[k]) for k in "123"],[10,6,6])
        self.assertEqual([len(q["reserve"][k]) for k in "123"],[10,6,6])
        with patch.dict(os.environ,{"PKS_MODE":"competition"}):
            with self.assertRaisesRegex(RuntimeError,"ngân hàng riêng"): Arena()

    def test_sealed_competition_mode_and_full_round_one(self):
        q=read_bank("questions.json")
        for name,deck in (("Chính",q),("Dự phòng",q["reserve"])):
            for r in "123":
                for i,item in enumerate(deck[r]):
                    item["text"]=f"{name} vòng {r}, câu kiểm thử riêng {i}."
        private=self.file.parent/"sealed.json"
        private.write_text(json.dumps(q),encoding="utf-8")
        with patch.dict(os.environ,{"PKS_MODE":"competition","PKS_BANK_PATH":str(private)}):
            a=Arena()
            self.assertFalse(a.payload("screen",-1)["rehearsal"])
            with self.assertRaises(ValueError): a.apply("admin",-1,{"action":"round","value":2})
            for i in range(10):
                a.apply("admin",-1,{"action":"open","duration":10})
                a.due=time.monotonic()-1
                a.expire()
                self.assertNotIn("correct",a.payload("screen",-1)["question"])
                a.apply("admin",-1,{"action":"reveal"})
                if i<9: a.apply("admin",-1,{"action":"next"})
            with self.assertRaisesRegex(ValueError,"bộ hình"):
                a.apply("admin",-1,{"action":"round","value":2})
        private.write_text(Path("questions.json").read_text(encoding="utf-8"),encoding="utf-8")
        with patch.dict(os.environ,{"PKS_MODE":"competition","PKS_BANK_PATH":str(private)}):
            with self.assertRaisesRegex(RuntimeError,"không trùng"): Arena()

    def test_live_lot_restored_frozen(self):
        admin,_=self.connect("admin")
        self.act(admin,"open",duration=20)
        loaded=Arena()
        self.assertEqual(loaded.s["phase"],"closed")
        self.assertEqual(loaded.s["deadline"],0)
        self.assertNotEqual(loaded.s["slot"],self.a.s["slot"])

    def test_legacy_open_state_migrated_without_destructive_write(self):
        raw='{"round":1,"index":2,"phase":"open","scores":[4,3,2,1,0,0]}'
        self.file.write_text(raw,encoding="utf-8")
        migrated=Arena()
        self.assertEqual(migrated.s["scores"],[4,3,2,1,0,0])
        self.assertEqual(migrated.s["phase"],"closed")
        self.assertEqual(self.file.read_text(encoding="utf-8"),raw)

    def test_new_rehearsal_bank_and_exclusion_from_competition(self):
        sample=Path("questions.rehearsal.json").resolve()
        q=read_bank(sample)
        all_items=[x for deck in (q,q["reserve"]) for k in ("1","2","3") for x in deck[k]]
        self.assertEqual(len({x["text"].casefold() for x in all_items}),46)
        for deck, count in ((q,10),(q["reserve"],12)):
            self.assertEqual([len(deck[k]) for k in ("1","2","3")],[count,6,6])
            self.assertTrue(all(2 <= sum(x["correct"]==c for x in deck["1"]) <= 4 for c in "ABCD"))
        with patch.dict(os.environ,{"PKS_BANK_PATH":str(sample)}):
            self.assertEqual(Arena().q["2"][0]["keyword"],"Tri ân")
        copy_path=self.file.parent/"rehearsal-copy.json"
        copy_path.write_bytes(sample.read_bytes())
        with patch.dict(os.environ,{"PKS_MODE":"competition","PKS_BANK_PATH":str(copy_path)}):
            with self.assertRaisesRegex(RuntimeError,"không trùng"): Arena()


if __name__=="__main__": unittest.main()
