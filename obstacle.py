"""Round-two flow. Arena owns timing, per-device views and persistence."""
import secrets

OWNER_POINTS = (90, 60, 40, 20)
GUEST_POINTS = (45, 30, 20, 10)


def initial_obstacle():
    return dict(step="draw", owners=[], images=list(range(6)), image=0, clue=None,
                opened=[], blocked=[], solved=[0]*6, winner=None, solution=False,
                score_entries=[], reserves=[], draws=list(range(6)), solution_by=None)


def expire_obstacle(state):
    obstacle = state["obstacle"]
    step = obstacle["step"]
    next_step = {
        "own":"steal_ready", "steal_buzz":"reveal_ready", "steal_answer":"reveal_ready",
        "keyword_buzz":"clue_done", "keyword_answer":"keyword_ready",
    }.get(step)
    if next_step is None:
        return
    if step=="keyword_answer":
        obstacle["blocked"].append(obstacle["winner"])
    obstacle.update(step=next_step, winner=None)


def apply_obstacle(arena, role, team, message):
    state = arena.s
    obstacle = state["obstacle"]
    action = message.get("action")
    if message.get("slot") != state["slot"]:
        raise ValueError("Lượt Vượt chướng ngại vật đã thay đổi")
    step = obstacle["step"]
    image = obstacle["image"]
    owner = obstacle["owners"][image] if len(obstacle["owners"])==6 else None
    if state["paused_remaining"] is not None:
        raise ValueError("Lượt đang tạm dừng")

    def transition(next_step, *, duration=0, eligible=()):
        obstacle["step"] = next_step
        state.update(slot=secrets.token_hex(8), deadline=0, expired=False,
                     eligible=list(eligible), phase="closed")
        arena.due = 0
        if duration:
            state["phase"] = "buzz" if next_step.endswith("_buzz") else "open"
            arena.deadline(duration)

    def award(points, label, awarded_team):
        text = f"Hình {image+1} · {label} · Đội {awarded_team+1}"
        arena.record(text, [[awarded_team, points]])
        obstacle["score_entries"].append((text, awarded_team, points))

    if role=="team" and action=="ob_draw" and step=="draw" and team==obstacle["draws"][0]:
        remaining = [t for t in range(6) if t not in obstacle["owners"]]
        if not obstacle["owners"]:
            obstacle["owners"] = [None]*6
        slots = [i for i, t in enumerate(obstacle["owners"]) if t is None]
        if team not in remaining:
            raise ValueError("Đội đã bốc thăm")
        obstacle["owners"][secrets.choice(slots)] = team
        obstacle["draws"].pop(0)
        transition("choose" if not obstacle["draws"] else "draw")
    elif role=="team" and action=="ob_choose" and step=="choose" and team==owner:
        clue = message.get("value")
        if type(clue) is not int or not 0 <= clue < 4 or clue in obstacle["opened"]:
            raise ValueError("Gợi ý không hợp lệ hoặc đã mở")
        obstacle["clue"] = clue
        transition("preview")
    elif role=="team" and action=="ob_buzz" and step in ("steal_buzz","keyword_buzz"):
        if team not in state["eligible"]:
            raise ValueError("Đội không đủ quyền giành lượt")
        obstacle["winner"] = team
        transition(step.replace("_buzz","_answer"),duration=10,eligible=[team])
    elif role!="admin":
        raise ValueError("Đội chưa được thao tác trong lượt này")
    elif action=="ob_start" and step=="preview":
        transition("own",duration=15,eligible=[owner])
    elif action=="ob_judge" and step in ("own","steal_answer","keyword_answer"):
        correct = message.get("correct")
        if type(correct) is not bool:
            raise ValueError("Cần xác nhận đúng hoặc sai")
        winner = owner if step=="own" else obstacle["winner"]
        if step=="keyword_answer":
            if correct:
                points = OWNER_POINTS if winner==owner else GUEST_POINTS
                award(points[len(obstacle["opened"])-1],"Từ khóa",winner)
                if winner!=owner:
                    obstacle["solved"][winner] += 1
                obstacle.update(solution=True,solution_by=winner)
                transition("image_done")
            else:
                obstacle["blocked"].append(winner)
                transition("keyword_ready")
        else:
            if correct:
                award(10 if step=="own" else 5,f'Gợi ý {obstacle["clue"]+1}',winner)
            transition("steal_ready" if step=="own" and not correct else "reveal_ready")
        obstacle["winner"] = None
    elif action=="ob_steal" and step=="steal_ready":
        transition("steal_buzz",duration=5,eligible=[t for t in range(6) if t!=owner])
    elif action=="ob_reveal" and step=="reveal_ready":
        obstacle["opened"].append(obstacle["clue"])
        transition("keyword_ready")
    elif action=="ob_keyword" and step=="keyword_ready":
        eligible = [t for t in range(6) if t not in obstacle["blocked"] and
                    (t==owner or obstacle["solved"][t]<2)]
        if eligible:
            transition("keyword_buzz",duration=5,eligible=eligible)
        else:
            transition("clue_done")
    elif action=="ob_replace" and step not in ("draw","complete"):
        reason = message.get("reason")
        reserve = next((i for i in range(6,len(arena.obstacles)) if i not in obstacle["reserves"]),None)
        if reserve is None or not isinstance(reason,str) or not 1 <= len(reason.strip()) <= 300:
            raise ValueError("Cần còn hình dự phòng và lý do được BGK xác nhận")
        if obstacle["solution_by"] is not None and obstacle["solution_by"]!=owner:
            obstacle["solved"][obstacle["solution_by"]] -= 1
        labels = set()
        for label, awarded_team, points in obstacle["score_entries"]:
            arena.change_points(awarded_team,-points)
            labels.add(label)
        state["journal"] = [(label, delta) for label, delta in state["journal"] if label not in labels]
        state["log"].append(f"Hủy hình {image+1}: {reason.strip()}")
        obstacle["images"][image] = reserve
        obstacle["reserves"].append(reserve)
        obstacle.update(clue=None,opened=[],blocked=[],winner=None,solution=False,
                        score_entries=[],solution_by=None)
        transition("choose")
    elif action=="ob_next" and step=="clue_done":
        if len(obstacle["opened"])==4:
            obstacle["solution"] = True
            transition("image_done")
        else:
            obstacle["clue"] = None
            transition("choose")
    elif action=="ob_next" and step=="image_done":
        if image==5:
            transition("complete")
        else:
            obstacle.update(image=image+1,clue=None,opened=[],blocked=[],
                            winner=None,solution=False,score_entries=[],solution_by=None)
            transition("choose")
    else:
        raise ValueError("Thao tác chưa được phép trong tiến trình vòng 2")
    return True
