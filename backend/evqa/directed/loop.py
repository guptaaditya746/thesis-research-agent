"""Two ways to answer one question with the same tools, checks, model and call budget.

    res = answer_question(q, "agent", corpus, lm, budget=14)     # the model picks each next step (NextAction)
    res = answer_question(q, "fixed", corpus, lm, budget=14)     # code order: search, open, read, verify, 1 repair

Both start with MakeChecklist. Every finding goes through the same submit: code anchor checks (tools.check_finding),
then a separate VerifyFinding call that sees only the source text and the finding (never the writer's reason).
Each part of a finding ends as verified, disputed (verifier said no, with its reason), rejected (a code check
failed, with the check) or not verified (unreadable verifier reply). The evidence record keeps all of them.
Code counts every model call against the budget (a retried reply counts too), and code writes the answer:
lookup = the values of findings whose value and every condition are verified; best = those values ranked by code.
A value whose conditions stay open is reported as found but not established, with the open condition and reason.
"""
from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from typing import Any

import dspy

from evqa.directed import prompts as P
from evqa.directed import tools as T
from evqa.extract.cells import _words_in, within

ATTEMPTS = 2
STOP = {"the", "and", "with", "what", "which", "did", "does", "for", "from", "that", "this", "when", "each",
        "how", "has", "have", "was", "were", "are", "its", "their", "into", "than", "reach", "give", "get"}
SHOW = 3500          # characters of a tool result shown to the agent as last_result


class OutOfCalls(Exception):
    pass


@dataclass
class Session:
    qid: str
    question: str
    corpus: T.Corpus
    lm: dspy.BaseLM
    budget: int
    verifier: dspy.BaseLM | None = None
    used: int = 0
    checklist: dict[str, Any] = field(default_factory=dict)
    findings: list[dict[str, Any]] = field(default_factory=list)
    searches: list[list[str]] = field(default_factory=list)
    opened: dict[str, list[tuple[int, int]]] = field(default_factory=dict)
    trace: list[dict[str, Any]] = field(default_factory=list)

    def call(self, sig: type[dspy.Signature], *, lm: dspy.BaseLM | None = None,
             **inputs: Any) -> dspy.Prediction | None:
        """One model call per attempt, each counted; None when no attempt gave a readable reply."""
        for attempt in range(ATTEMPTS):
            if self.used >= self.budget:
                raise OutOfCalls
            self.used += 1
            try:
                with dspy.context(lm=self.lm if lm is None else lm, adapter=dspy.JSONAdapter()):
                    return dspy.Predict(sig)(**inputs, config={"attempt": attempt} if attempt else {})
            except Exception as exc:   # noqa: BLE001 - a service failure is re-raised, a bad reply asked again
                from evqa.llm import service_failed
                if service_failed(exc):
                    raise
        return None

    def log(self, **entry: Any) -> None:
        self.trace.append({"step": len(self.trace) + 1, "calls_used": self.used, **entry})

    # ------------------------------------------------------------------ checklist
    def make_checklist(self) -> None:
        feedback = ""
        for _ in range(ATTEMPTS):
            out = self.call(P.MakeChecklist, question=self.question, feedback=feedback)
            if out is None:
                break
            cl = out.checklist if isinstance(out.checklist, P.Checklist) else P.Checklist.model_validate(out.checklist)
            problems = checklist_problems(cl, self.question)
            self.log(action="checklist", result=cl.model_dump(), problems=problems)
            if not problems:
                self.checklist = cl.model_dump()
                return
            feedback = f"Rejected reply: {cl.model_dump_json()}. Failed checks: {'; '.join(problems)}"
        raise ValueError("no accepted checklist")

    def condition_ids(self) -> list[str]:
        return [c["id"] for c in self.checklist.get("conditions", [])]

    def expected_subjects(self) -> list[str]:
        return self.checklist.get("candidates") or [self.checklist["subject"]] if self.checklist.get("subject") else (
            self.checklist.get("candidates") or []
        )

    # ------------------------------------------------------------------ tools
    def do_search(self, terms: list[str]) -> str:
        hits = T.search(self.corpus, terms)
        self.searches.append(list(terms))
        return json.dumps(hits, ensure_ascii=False) if hits else "no passage holds these terms"

    def do_open(self, ref: str) -> str:
        text, windows = T.open_context(self.corpus, ref)
        if windows:
            paper = ref.strip("[] ").split(":")[0]
            for w in windows:   # every block shown may be cited by its own reference
                for j, p in enumerate(self.corpus.passages[paper]):
                    if p.start == w[0]:
                        self.opened.setdefault(f"{paper}:{j}", []).append(w)
        return text

    def submit(self, draft: dict[str, Any], by: str) -> dict[str, Any]:
        """Code checks, then (when the value passed them) one blind verifier call over the cited text."""
        checks = T.check_finding(self.corpus, draft, self.condition_ids(), self.opened)
        expected = self.expected_subjects()
        if expected and not any(same_name(draft.get("subject") or "", subject) for subject in expected):
            checks["value"] = "subject does not match the question"
        parts = {k: ({"status": "rejected", "reason": v} if v else {"status": "pending", "reason": ""})
                 for k, v in checks.items()}
        if parts["value"]["status"] == "pending":
            refs = list(dict.fromkeys([draft["value_ref"].strip("[] ")] + [
                str(c.get("ref", "")).strip("[] ") for c in draft.get("conditions") or []
                if parts.get(str(c.get("id")), {}).get("status") == "pending"]))
            source = "\n\n".join(T.open_context(self.corpus, r)[0] for r in refs)
            reqs = {c["id"]: c["text"] for c in self.checklist.get("conditions", [])}
            shown = {"subject": draft.get("subject"), "measure": draft.get("measure"), "value": draft.get("value"),
                     "quote": draft.get("value_quote"), "conditions": [
                         {"id": c["id"], "requirement": reqs.get(c["id"], ""), "value": c.get("value"),
                          "quote": c.get("quote")} for c in draft.get("conditions") or []
                         if parts.get(str(c.get("id")), {}).get("status") == "pending"]}
            out = self.call(P.VerifyFinding, lm=self.verifier, source=source,
                            finding=json.dumps(shown, ensure_ascii=False))
            got = {}
            for v in (out.verdicts if out is not None else []) or []:
                v = v if isinstance(v, P.PartVerdict) else P.PartVerdict.model_validate(v)
                got[v.part] = v
            for k, p in parts.items():
                if p["status"] != "pending":
                    continue
                if k not in got:
                    parts[k] = {"status": "not verified", "reason": "verifier gave no verdict"}
                elif got[k].supported:
                    parts[k] = {"status": "verified", "reason": got[k].reason}
                else:
                    parts[k] = {"status": "disputed", "reason": got[k].reason}
        finding = {"n": len(self.findings) + 1, "by": by, "draft": draft, "parts": parts}
        self.findings.append(finding)
        return finding

    # ------------------------------------------------------------------ record and answer
    def eligible(self) -> list[dict[str, Any]]:
        ids = self.condition_ids()
        return [f for f in self.findings if f["parts"]["value"]["status"] == "verified"
                and all(f["parts"].get(c, {}).get("status") == "verified" for c in ids)]

    def open_requirements(self) -> list[str]:
        if self.eligible() and self.checklist.get("operation") != "best":
            return []
        valued = [f for f in self.findings if f["parts"]["value"]["status"] == "verified"]
        out = [] if valued else ["value"]
        for c in self.checklist.get("conditions", []):
            if not any(f["parts"].get(c["id"], {}).get("status") == "verified" for f in valued):
                out.append(c["id"])
        if self.checklist.get("operation") == "best":
            have = {cand for cand in self.checklist.get("candidates", []) for f in self.eligible()
                    if same_name(cand, f["draft"].get("subject", ""))}
            out += [f"value for {c}" for c in self.checklist.get("candidates", []) if c not in have]
            if not self.checklist.get("candidates"):
                out.append("eligible comparison options")
        return out

    def record(self) -> dict[str, Any]:
        def short(f: dict[str, Any]) -> dict[str, Any]:
            d = f["draft"]
            return {"n": f["n"], "subject": d.get("subject"), "value": d.get("value"), "ref": d.get("value_ref"),
                    "conditions": {c.get("id"): c.get("value") for c in d.get("conditions") or []},
                    "parts": f["parts"]}
        by = {"verified": [], "disputed": [], "rejected": []}
        for f in self.findings:
            st = f["parts"]["value"]["status"]
            key = "verified" if st == "verified" else "rejected" if st == "rejected" else "disputed"
            if key == "verified" and any(f["parts"].get(c, {}).get("status") != "verified"
                                         for c in self.condition_ids()):
                key = "disputed"      # value verified, a condition not
            by[key].append(short(f))
        return {"open_requirements": self.open_requirements(), **by, "opened_refs": sorted(self.opened),
                "searches": self.searches}

    def answer(self) -> dict[str, Any]:
        cl, el = self.checklist, self.eligible()
        conds = {c["id"]: c["text"] for c in cl.get("conditions", [])}
        unresolved = []
        valued = [f for f in self.findings if f["parts"]["value"]["status"] == "verified"]
        for cid, text in conds.items():
            if not any(f["parts"].get(cid, {}).get("status") == "verified" for f in valued):
                why = [f["parts"][cid]["reason"] for f in self.findings if cid in f["parts"]]
                unresolved.append({"condition": text, "reason": why[-1] if why else "no finding stated it"})
        out: dict[str, Any] = {"operation": cl.get("operation"), "values": [], "unresolved": unresolved}
        if el:
            vals = [{"subject": f["draft"].get("subject"), "value": f["draft"].get("value"),
                     "number": str(number(f["draft"].get("value"))), "ref": f["draft"].get("value_ref"),
                     "finding": f["n"]} for f in el]
            if cl.get("operation") == "best":
                candidates = cl.get("candidates", [])
                direction = cl.get("direction")
                hib = direction == "higher"
                best_of: dict[str, dict] = {}
                for v in vals:
                    k = next((c for c in candidates if same_name(c, v["subject"])), v["subject"].casefold())
                    if k not in best_of or (Decimal(v["number"]) > Decimal(best_of[k]["number"])
                                            if hib else Decimal(v["number"]) < Decimal(best_of[k]["number"])):
                        best_of[k] = v
                ranked = sorted(best_of.values(), key=lambda v: Decimal(v["number"]), reverse=hib)
                out["values"] = ranked
                missing = [c for c in candidates if c not in best_of]
                found = "; ".join(f"{v['subject']} {v['value']} [{v['ref']}]" for v in ranked)
                if missing or len(candidates) < 2 or len(ranked) < 2 or direction not in ("higher", "lower"):
                    reasons = self.open_requirements() or ["comparison options or ranking direction"]
                    out.update(status="unresolved", sentence=f"Verified {found}. Still needed: {', '.join(reasons)}.")
                    return out
                tied = [v for v in ranked if Decimal(v["number"]) == Decimal(ranked[0]["number"])]
                if len(tied) > 1:
                    out["sentence"] = f"Tie: {', '.join(v['subject'] for v in tied)}. Verified {found}."
                else:
                    out["sentence"] = f"Best: {ranked[0]['subject']}. Verified {found}."
            else:
                distinct = {v["number"] for v in vals}
                out["values"] = vals
                head = "" if len(distinct) == 1 else "The sources give different values: "
                out["sentence"] = head + "; ".join(f"{v['subject']}: {v['value']} [{v['ref']}]" for v in vals) + "."
            out["status"] = "answered"
        elif valued:
            out["status"] = "unresolved"
            got = "; ".join(f"{f['draft'].get('subject')} {f['draft'].get('value')} [{f['draft'].get('value_ref')}]"
                            for f in valued)
            out["sentence"] = (f"Found {got}, but could not establish: "
                               + "; ".join(f"{u['condition']} ({u['reason']})" for u in unresolved) + ".")
        else:
            out["status"] = "not found"
            out["sentence"] = ("No verified value was found. Searched for: "
                               + "; ".join(", ".join(s) for s in self.searches) + ".")
        return out


def checklist_problems(cl: P.Checklist, question: str) -> list[str]:
    def inq(t: str) -> bool:
        return within(t, question) or _words_in(t, question)
    probs = []
    if not cl.measure.strip() or not inq(cl.measure):
        probs.append(f"measure {cl.measure!r} is not copied from the question")
    if cl.subject and not inq(cl.subject):
        probs.append(f"subject {cl.subject!r} is not copied from the question")
    for c in cl.conditions:
        if not inq(c.text):
            probs.append(f"condition {c.id} {c.text!r} is not copied from the question")
    for c in cl.candidates:
        if not inq(c):
            probs.append(f"candidate {c!r} is not copied from the question")
    if len({c.id for c in cl.conditions}) != len(cl.conditions):
        probs.append("condition ids repeat")
    return probs


def same_name(a: str, b: str) -> bool:
    a, b = (" ".join(s.casefold().split()) for s in (a, b))
    return bool(a and b) and (_name_inside(a, b) or _name_inside(b, a))


def _name_inside(name: str, text: str) -> bool:
    return re.search(rf"(?<![\w.+-]){re.escape(name)}(?![\w.+-])", text) is not None


def number(value: str) -> Decimal | None:
    m = T.NUMBER.search(str(value).replace(",", ""))
    try:
        return Decimal(m.group()) if m else None
    except InvalidOperation:
        return None


def _draft(x: Any) -> dict[str, Any]:
    d = x if isinstance(x, P.FindingDraft) else P.FindingDraft.model_validate(x)
    return d.model_dump()


def _short(f: dict[str, Any]) -> str:
    return json.dumps({"finding": f["n"], "parts": f["parts"]}, ensure_ascii=False)


# ---------------------------------------------------------------------- the two variants
def run_agent(s: Session) -> None:
    last = "start: nothing done yet"
    while True:
        out = s.call(P.NextAction, question=s.question, checklist=json.dumps(s.checklist, ensure_ascii=False),
                     record=json.dumps(s.record(), ensure_ascii=False), last_result=last[:SHOW],
                     calls_left=s.budget - s.used)
        if out is None:
            s.log(action="error", result="unreadable reply")
            last = "your last reply could not be read; reply with one action"
            continue
        action, reason = str(out.action), str(out.reason or "")
        if action == "search":
            last = s.do_search(list(out.terms or []))
            s.log(action=action, terms=list(out.terms or []), reason=reason, result=last[:600])
        elif action == "open_context":
            last = s.do_open(str(out.ref or ""))
            s.log(action=action, ref=str(out.ref or ""), reason=reason, result=last[:300])
        elif action == "submit_finding":
            if out.finding is None:
                last = "submit_finding needs a finding"
                s.log(action=action, reason=reason, result=last)
                continue
            f = s.submit(_draft(out.finding), "agent")
            last = _short(f)
            s.log(action=action, reason=reason, finding=f["draft"], result=f["parts"])
        else:
            s.log(action="stop", reason=reason, open=s.open_requirements())
            return


def run_fixed(s: Session) -> None:
    cl = s.checklist
    phrases = [cl.get("subject", ""), *cl.get("candidates", []), cl.get("measure", ""),
               *[c["text"] for c in cl.get("conditions", [])]]
    terms = list(dict.fromkeys(w for ph in phrases for w in re.findall(r"[\w@.\-]+", ph)
                               if len(w) > 2 and w.lower() not in STOP))[:8]   # content words, in checklist order
    hits = T.search(s.corpus, terms, max_terms=8)
    s.searches.append(terms)
    s.log(action="search", terms=terms, reason="fixed order", result=[h["ref"] for h in hits])
    refs = [h["ref"] for h in hits[:3]]
    texts = [s.do_open(r) for r in refs]
    s.log(action="open_context", ref=refs, reason="fixed order: top 3")
    source = "\n\n".join(texts)
    out = s.call(P.ProposeFindings, question=s.question, checklist=json.dumps(cl, ensure_ascii=False),
                 source=source, feedback="")
    drafts = [_draft(d) for d in (out.findings if out is not None else []) or []]
    s.log(action="propose", result=drafts)
    for d in drafts:
        f = s.submit(d, "fixed")
        s.log(action="submit_finding", finding=d, result=f["parts"])
    bad = [f for f in s.findings if any(p["status"] in ("rejected", "disputed", "not verified")
                                        for p in f["parts"].values())]
    if bad or not s.eligible():
        fb = "\n".join(f"finding {json.dumps(f['draft'], ensure_ascii=False)} -> " + "; ".join(
            f"{k}: {p['status']} ({p['reason']})" for k, p in f["parts"].items() if p["status"] != "verified")
            for f in bad) or "no finding met every condition"
        out = s.call(P.ProposeFindings, question=s.question, checklist=json.dumps(cl, ensure_ascii=False),
                     source=source, feedback=fb)
        drafts = [_draft(d) for d in (out.findings if out is not None else []) or []]
        s.log(action="repair", feedback=fb, result=drafts)
        for d in drafts:
            f = s.submit(d, "fixed-repair")
            s.log(action="submit_finding", finding=d, result=f["parts"])


def answer_question(q: dict[str, Any], variant: str, corpus: T.Corpus, lm: dspy.BaseLM, budget: int,
                    seed: dict[str, Any] | None = None) -> dict[str, Any]:
    """Run one variant on one question; returns {answer, record, trace, calls, seconds}."""
    s = Session(q["qid"], q["question"], corpus, lm, budget)
    t0 = time.monotonic()
    stopped = ""
    try:
        s.make_checklist()
        if seed is not None:   # replay a recorded candidate: code opens its passage and submits it first
            s.log(action="replay_open", ref=seed["value_ref"], result=s.do_open(seed["value_ref"])[:300])
            mapped = []
            for c in seed.get("conditions", []):
                hit = [k["id"] for k in s.checklist.get("conditions", [])
                       if _words_in(c.pop("text_in_question"), k["text"]) or same_name(c.get("value", ""), k["text"])]
                if hit:
                    mapped.append({**c, "id": hit[0]})
            seed = {**seed, "conditions": mapped}
            f = s.submit(seed, "replay")
            s.log(action="replay_submit", finding=seed, result=f["parts"])
        (run_agent if variant == "agent" else run_fixed)(s)
    except OutOfCalls:
        stopped = "call budget used up"
        s.log(action="stop", reason=stopped, open=s.open_requirements() if s.checklist else ["checklist"])
    except ValueError as e:
        stopped = str(e)
        s.log(action="stop", reason=stopped)
    ans = s.answer() if s.checklist else {"status": "not found", "sentence": "No checklist.", "values": []}
    return {"qid": s.qid, "question": s.question, "variant": variant, "checklist": s.checklist, "answer": ans,
            "record": s.record() if s.checklist else {}, "trace": s.trace, "calls": s.used, "budget": budget,
            "stopped": stopped, "seconds": round(time.monotonic() - t0, 1)}


def ref_of(corpus: T.Corpus, paper: str, quote: str) -> str:
    """The reference of the passage holding `quote` (for replays built from a saved run)."""
    for j, p in enumerate(corpus.passages[paper]):
        if re.sub(r"\s+", " ", quote).strip() in re.sub(r"\s+", " ", p.text):
            return f"{paper}:{j}"
    return ""
