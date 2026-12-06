"""Final ranking and tie-break scoring."""
from itertools import groupby


def score_groups(scores):
    ordered = sorted(range(len(scores)), key=lambda team: -scores[team])
    return [list(group) for _, group in groupby(ordered, key=lambda team: scores[team])]


def next_tie(groups):
    return next((group for group in groups if len(group)>1), [])


def settle_tie(groups, answers, correct):
    group = next_tie(groups)
    timed = sorted((entry["received_ns"], team) for team in group
                   if (entry:=answers.get(str(team))) and entry["answer"]==correct)
    if not timed or len(timed)>1 and timed[0][0]==timed[1][0]:
        return None
    winner = timed[0][1]
    index = groups.index(group)
    groups[index:index+1] = [[winner],[team for team in group if team!=winner]]
    return winner


def result_rows(scores, groups, rounds):
    rows = []
    for group in groups:
        rank = len(rows)+1
        for team in group:
            rows.append(dict(rank=rank,team=team+1,total=scores[team],
                             round1=rounds[0][team],round2=rounds[1][team],round3=rounds[2][team]))
    return rows
