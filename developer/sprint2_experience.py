"""Sprint 02: opt-in, scoped evidence memory and transparent simulated persona.

This module accepts independently measured verifier results, not prompts, outputs,
paths, model explanations or arbitrary free text. It never changes model weights,
writes project files, contacts outside systems, or initiates communication. The
caller must enforce owner authorization for all settings, review and deletion.
"""
from __future__ import annotations

import hashlib
import math
import time
from collections import defaultdict

TASKS = frozenset(("reasoning", "coding", "perception", "workflow", "general"))
STRATEGIES = frozenset(("direct", "decompose", "replan", "filter", "aggregate", "transform",
                        "sort", "group", "verify", "alternate", "mixed"))
VERIFIERS = frozenset(("typed_exact", "test_suite", "syntax", "readback", "pixel", "independent_check"))
TONES = frozenset(("balanced", "brief", "warm"))

def _bool(value):
    if type(value) is not bool:
        raise ValueError("Expected an explicit boolean")
    return int(value)

def _scope(value):
    if not isinstance(value, str) or not 1 <= len(value) <= 300 or not value.strip() or "\x00" in value:
        raise ValueError("Invalid scope")
    # Scope names are never persisted. Use an opaque owner-selected ID where practical.
    return hashlib.sha256(("luna-experience-v1|" + value.strip().casefold()).encode()).hexdigest()

def _member(value, choices):
    if not isinstance(value, str) or value not in choices:
        raise ValueError("Unsupported typed experience category")
    return value

def _duration(value):
    if value is not None and (type(value) is not int or not 0 <= value <= 86_400_000):
        raise ValueError("Invalid measured elapsed milliseconds")
    return value

class Store:
    """SQLite store using the application's injected parameterized SQL helper."""
    def __init__(self, sql, clock=time.time):
        self.sql = sql
        self.clock = clock
        sql("""create table if not exists s2_persona(
          id integer primary key check(id=1), learning integer not null,
          emotion integer not null, curiosity integer not null,
          rest_minutes integer not null, proactive integer not null, tone text not null)""")
        sql("insert or ignore into s2_persona values(1,0,0,0,60,0,'balanced')")
        sql("""create table if not exists s2_experience(
          id integer primary key autoincrement, scope_id text not null,
          task_kind text not null, strategy text not null, verifier text not null,
          passed integer not null, predicted integer, elapsed_ms integer,
          observed_at integer not null)""")
        sql("create index if not exists s2_experience_scope on s2_experience(scope_id,task_kind,id)")
        sql("create table if not exists s2_failure(id integer primary key autoincrement,scope_id text not null,task_kind text not null,strategy text not null,category text not null,observed_at integer not null)")
    def record_failure(self,scope,task_kind,strategy,category):
        # Schema/tool failures are NOT completed verifier outcomes. Separate category-only evidence.
        sid=_scope(scope);kind=_member(task_kind,TASKS);chosen=_member(strategy,STRATEGIES)
        if category not in ('invalid-plan','tool-error'):raise ValueError('Invalid failure category')
        rows=self.sql("insert into s2_failure(scope_id,task_kind,strategy,category,observed_at) select ?,?,?,?,? where (select learning from s2_persona where id=1)=1 returning id",sid,kind,chosen,category,int(self.clock()))
        if rows:self.sql("delete from s2_failure where scope_id=? and id not in (select id from s2_failure where scope_id=? order by id desc limit 500)",sid,sid)
        return rows[0]['id'] if rows else None
    def failure_records(self,scope):
        return self.sql('select id,task_kind,strategy,category,observed_at from s2_failure where scope_id=? order by id desc limit 100',_scope(scope))
    def delete_failure(self,scope,record_id):
        if type(record_id) is not int or record_id<=0:raise ValueError()
        return bool(self.sql('delete from s2_failure where scope_id=? and id=? returning id',_scope(scope),record_id))


    def settings(self):
        row = self.sql("select * from s2_persona where id=1")[0]
        return dict(learning=bool(row["learning"]), emotion=bool(row["emotion"]),
                    curiosity=bool(row["curiosity"]), proactive=bool(row["proactive"]),
                    rest_minutes=row["rest_minutes"], tone=row["tone"],
                    disclosure="Personality states are configured simulations, not feelings or consciousness. Experience is local evidence, not model training.")

    def configure(self, *, learning=None, emotion=None, curiosity=None,
                  rest_minutes=None, proactive=None, tone=None):
        # Update provided fields only so unrelated preferences do not race.
        values = {}
        for key, value in (("learning", learning), ("emotion", emotion), ("curiosity", curiosity), ("proactive", proactive)):
            if value is not None:
                values[key] = _bool(value)
        if rest_minutes is not None:
            if type(rest_minutes) is not int or rest_minutes not in (0,15,30,45,60,90,120):
                raise ValueError("Choose a supported rest interval")
            values["rest_minutes"] = rest_minutes
        if tone is not None:
            values["tone"] = _member(tone, TONES)
        if values:
            self.sql("update s2_persona set "+",".join(k+"=?" for k in values)+" where id=1", *values.values())
        return self.settings()

    def record(self, scope, task_kind, strategy, verifier, passed, predicted=None, elapsed_ms=None):
        """Record a completed independent verifier result. Never accepts payload text.

        Both successful and failed completed verifications are valid evidence.
        A cancelled/unrun verifier must not call this method. Prediction and timing
        are optional; absence is recorded as NULL, not guessed.
        """
        scope_id = _scope(scope)
        kind = _member(task_kind, TASKS)
        chosen = _member(strategy, STRATEGIES)
        source = _member(verifier, VERIFIERS)
        passed = _bool(passed)
        pred = None if predicted is None else _bool(predicted)
        elapsed_ms = _duration(elapsed_ms)
        observed = int(self.clock())
        # A single statement gates the write on current opt-in, so disabling learning
        # cannot race a stale preference read. Keep up to 500 records per scope.
        rows = self.sql("""insert into s2_experience(scope_id,task_kind,strategy,verifier,passed,predicted,elapsed_ms,observed_at)
          select ?,?,?,?,?,?,?,? where (select learning from s2_persona where id=1)=1 returning id""",
          scope_id, kind, chosen, source, passed, pred, elapsed_ms, observed)
        if not rows:
            return None
        self.sql("""delete from s2_experience where scope_id=? and id not in
          (select id from s2_experience where scope_id=? order by id desc limit 500)""", scope_id, scope_id)
        return rows[0]["id"]

    def review(self, scope, limit=100):
        if type(limit) is not int or not 1 <= limit <= 500:
            raise ValueError("Invalid review limit")
        return self.sql("""select id, task_kind,strategy,verifier,passed,predicted,elapsed_ms,observed_at
                         from s2_experience where scope_id=? order by id desc limit ?""", _scope(scope), limit)

    def delete(self, scope, record_id):
        if type(record_id) is not int or record_id <= 0:
            raise ValueError("Invalid experience ID")
        return bool(self.sql("delete from s2_experience where scope_id=? and id=? returning id", _scope(scope), record_id))

    def clear(self, scope, *, confirmed=False):
        if confirmed is not True:
            raise PermissionError("Require explicit owner confirmation")
        return len(self.sql("delete from s2_experience where scope_id=? returning id", _scope(scope)))

    def recall(self, scope, task_kind):
        """Recall aggregate evidence, not generated claims; disabled when opted out."""
        kind = _member(task_kind, TASKS)
        if not self.settings()["learning"]:
            return []
        rows = self.sql("""select strategy,verifier,passed,predicted,elapsed_ms from s2_experience
                         where scope_id=? and task_kind=? order by id""", _scope(scope), kind)
        groups = defaultdict(list)
        for row in rows:
            groups[(row["strategy"], row["verifier"])].append(row)
        results = []
        for (strategy, verifier), items in groups.items():
            total = len(items)
            successes = sum(i["passed"] for i in items)
            predictions = [i["predicted"] == i["passed"] for i in items if i["predicted"] is not None]
            # Compare only measured successful runs, in the same task kind and verifier;
            # latency across different workloads is not a causal learning measurement.
            times = [i["elapsed_ms"] for i in items if i["passed"] and i["elapsed_ms"] is not None]
            early, recent = None, None
            if len(times) >= 2:
                mid = len(times)//2
                early = round(sum(times[:mid]) / mid, 1)
                recent = round(sum(times[mid:]) / len(times[mid:]), 1)
            earlier_rate, later_rate = None, None
            if total >= 2:
                split = total//2
                earlier_rate = round(sum(i["passed"] for i in items[:split])/split,3)
                later_rate = round(sum(i["passed"] for i in items[split:])/len(items[split:]),3)
            results.append(dict(strategy=strategy, verifier=verifier,
                samples=total, successes=successes, failures=total-successes,
                pass_rate=round(successes/total,3), prediction_samples=len(predictions),
                prediction_accuracy=round(sum(predictions)/len(predictions),3) if predictions else None,
                earlier_mean_ms=early, later_mean_ms=recent,
                observed_latency_change_ms=round(recent-early,1) if early is not None else None,
                earlier_pass_rate=earlier_rate, later_pass_rate=later_rate,
                promotion_eligible=total>=2 and successes/total>=.8 and bool(items[-1]["passed"]),
                last_verified_pass=bool(items[-1]["passed"])))
        return sorted(results,key=lambda r:(r["promotion_eligible"],r["pass_rate"],r["samples"]),reverse=True)

    def signal(self, *, active=False, failures=0, elapsed_seconds=0):
        if type(active) is not bool or type(failures) is not int or not 0 <= failures <= 100000:
            raise ValueError("Invalid activity evidence")
        if type(elapsed_seconds) not in (float,int) or not math.isfinite(elapsed_seconds) or not 0 <= elapsed_seconds <= 1_000_000:
            raise ValueError("Invalid active duration")
        s = self.settings()
        rest_due = active and s["rest_minutes"]>0 and elapsed_seconds>=s["rest_minutes"]*60
        state = "Off — no emotional simulation"
        if s["emotion"]:
            state = ("Simulated caution — recent verification failure" if failures else
                     "Simulated focused state — active task" if active else "Simulated neutral state — idle")
        curiosity = "Consider an approved alternative after reviewing evidence." if s["curiosity"] and failures else None
        prompt = None
        if s["proactive"]:
            if rest_due:
                prompt = "A configured rest interval has elapsed. Pause at a safe checkpoint?"
            elif curiosity:
                prompt = curiosity
            elif not active:
                prompt = "Ready for your next objective."
        return dict(state=state, simulated=bool(s["emotion"]), curiosity=curiosity,
                    rest_due=bool(rest_due), proactive_prompt=prompt,
                    signal_only=True, tone=s["tone"], disclosure=s["disclosure"])
