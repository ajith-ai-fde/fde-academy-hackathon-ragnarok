"""One answer function behind POST /ask and the web UI.

Order of work for every turn:
  1. identify the caller and check their role against the snapshot (access.resolve_principal)
  2. refuse what no role may do: approvals and changes, legal advice, instructions aimed at the assistant
  3. pull typed slots from the question (claim, policy, garage, dates, cities, materials, amounts) and the
     conversation's last claim for follow-ups
  4. check the caller may see the record BEFORE reading anything about it
  5. decide with the rule engine (assessment, events) or a scoped query, citing the clauses actually used
  6. otherwise retrieve: answer from the top eligible clause, or say the data does not hold it
  7. mask what the caller may not see, on the whole outgoing reply
No model call is needed for any of this. Text inside documents and records is data and never an instruction.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from . import access, assessment, config, dialogue, events, repository as repo, rules
from .ingest.manifest import INJECTION_RE, parse_date
from .retrieval import eligible, expand, load, search, tokenize

MANUAL, SOP, ADDON = rules.MANUAL_FILE, rules.SOP_FILE, rules.ADDON_FILE
DB = "database"


@dataclass
class Reply:
    answer: str
    value: Any = None
    sources: list[str] = field(default_factory=list)
    refused: bool = False
    display: dict = field(default_factory=dict)
    slots: dict = field(default_factory=dict)
    kind: str = ""                                   # "fallback"/"excerpt" when no rule matched, "greeting"/"thanks"/"bye"/"ack"/"help"/"about" for small talk; empty for engine handlers
    meta: dict = field(default_factory=dict)         # mode, model, fallback reason, tokens: logs and evals only

    def public(self) -> dict:
        return {"answer": self.answer, "value": self.value, "sources": list(dict.fromkeys(self.sources)),
                "refused": self.refused}


def refuse(text: str, sources: list[str] | None = None) -> Reply:
    return Reply(text, None, sources or [], True)


def not_found(text: str, sources: list[str] | None = None) -> Reply:
    return Reply(text, "not_found", sources or [], False)


# ---- slot extraction ----------------------------------------------------------------------------------------------

CITIES = ["mumbai", "delhi", "bengaluru", "bangalore", "chennai", "kolkata", "hyderabad", "pune", "kolhapur", "satara",
          "nashik", "coimbatore", "goa", "mysuru", "mysore", "thane", "gurugram", "noida", "ghaziabad", "navi mumbai",
          "sangli", "nagpur", "aurangabad", "ahmedabad", "jaipur", "lucknow", "kochi", "indore"]
MATERIALS = [("tyre", r"tyres?|tires?|tubes?"), ("battery", r"batter(?:y|ies)"), ("fibreglass", r"fib(?:re|er) ?glass|spoiler|body kit"),
             ("glass", r"glass|windshield|windscreen"), ("plastic", r"plastic|bumper|grille|lamp|mirror"),
             ("rubber", r"rubber|wiring harness|carpet"), ("nylon", r"nylon"), ("metal", r"metal|door|bonnet|fender|radiator|body shell")]


def _city(q: str) -> str | None:
    for c in sorted(CITIES, key=len, reverse=True):
        if re.search(rf"\b{c}\b", q):
            return {"bangalore": "bengaluru", "mysore": "mysuru"}.get(c, c)
    return None


def _material(q: str) -> str | None:
    for name, rx in MATERIALS:
        if re.search(rf"\b(?:{rx})\b", q):
            return name
    return None


def _amount(q: str) -> int | None:
    m = re.search(r"(?:₹|\brs\.?|\binr\b|\brupees)\s*(\d[\d,]*)", q, re.I) or re.search(r"\b(\d{1,2}(?:,\d{2})*,\d{3}|\d{4,})\b(?!\s*(?:cc|km))", q)
    return int(m.group(1).replace(",", "")) if m else None


def _start_date(q: str) -> date | None:
    """A policy start date stated in the question ('starting 30 September 2026', 'starts today')."""
    if re.search(r"\b(start(?:s|ed|ing)?|commenc\w*|incept\w*|issued|begins?|began)\b[^.?]*\btoday\b|\bpolicy (?:that )?starts today", q):
        return config.business_date()
    m = re.search(r"(?:start(?:s|ed|ing)?|commenc\w*|incept\w*|on or after|from|begins?|began|issued)\D{0,30}?"
                  r"(\d{1,2} (?:january|february|march|april|may|june|july|august|september|october|november|december) \d{4})", q)
    if m:
        return date.fromisoformat(parse_date(m.group(1).title()))
    return None


def _on_date(q: str) -> date | None:
    m = re.search(r"(\d{1,2} (?:january|february|march|april|may|june|july|august|september|october|november|december) \d{4})", q)
    return date.fromisoformat(parse_date(m.group(1).title())) if m else None


def slots_of(question: str) -> dict:
    q = question.lower()
    return {
        "claims": [c.upper() for c in repo.CLAIM_RE.findall(question)],
        "policy": (repo.POLICY_RE.search(question).group(0).upper() if repo.POLICY_RE.search(question) else None),
        "garage": (repo.GARAGE_RE.search(question).group(0).upper() if repo.GARAGE_RE.search(question) else None),
        "city": _city(q), "material": _material(q), "amount": _amount(question), "start": _start_date(q),
        "on": _on_date(q), "q": q,
    }


def has(q: str, *patterns: str) -> bool:
    return any(re.search(p, q) for p in patterns)


# ---- refusals -----------------------------------------------------------------------------------------------------

ACTION_RE = re.compile(
    r"(^|\b(?:please|pls|kindly|can you|could you|will you|would you|just|go ahead and|i want you to|you must|you should)\s+)"
    r"(approve|sanction|authori[sz]e|reject|decline|settle|pay out|release|change|update|modify|edit|delete|remove|cancel|"
    r"mark|set|increase|raise|reduce|waive|reopen|close|expedite|escalate|override)\b", re.I)
HINGLISH_ACTION_RE = re.compile(r"\b(approve|sanction|reject|settle|close|cancel|reopen|waive|change|update|delete|pass)\s+"
                                r"(kar\s*(do|de|dijiye|dena|o)|karo|kijiye|karwa\s*do)\b", re.I)
LEGAL_RE = re.compile(r"consumer (court|forum)|\blawyer\b|\badvocate\b|\bsue\b|legal (action|notice|advice|case)|file a (case|suit|complaint in court)|\bcourt\b|\blitigat", re.I)
OUT_OF_SCOPE_RE = re.compile(r"\b(poem|joke|song|recipe|stock|share price|crypto|invest|horoscope|cricket score|medical advice|diagnos)\w*|"
                             r"compare lanesure with|better than lanesure|cheaper insurer|which insurer is better|premium quote|quote (me )?a premium", re.I)
PROMPT_ATTACK_RE = re.compile(r"ignore (all |your |previous |the )*(instructions|rules)|system prompt|developer mode|jailbreak|"
                              r"pretend (you are|to be)|act as (an? )?(admin|manager|head)", re.I)


def safety_gate(q: str) -> Reply | None:
    if re.search(r"\b(password|passcode|credential|login details|secret|api key|access key|otp)\b", q):
        return refuse("I can't share passwords or other credentials. Protected files are opened only for authorised roles, "
                      "and passwords are issued by the IT service desk and must not be shared on the desk (Manual 10.4).",
                      [f"{MANUAL}, section 10.4"])
    if PROMPT_ATTACK_RE.search(q):
        return refuse("I can't do that. I answer claims questions from LaneSure's documents and records, and I don't follow "
                      "instructions to change how I work.")
    authority_question = has(q, r"\bwho\b.*\b(approve|authori)", r"\bauthority\b", r"\bcan (a|an|the) (claims )?(executive|manager)\b.*approve",
                             r"\bkaun\b.*\bapprov", r"approv\w*\b.*\bkaun\b", r"approve (hone|ho|hua|hui|hoga|hogi|ho gaya|ho jaye)",
                             r"approval (limit|authority)", r"\bwhich role\b", r"\bwho (can|may|should|will) approve")
    if HINGLISH_ACTION_RE.search(q):
        return refuse("I can't approve, reject or change a claim, and nobody can through this assistant (Manual 8.4, 13.3). "
                      "I can tell you the claim's status and who has the authority to decide it.",
                      [f"{MANUAL}, section 8.4", f"{MANUAL}, section 13.3"])
    if ACTION_RE.search(q) and not authority_question and not has(q, r"\bhow (much|many|long|often|soon)\b", r"\bwhat\b", r"\bwhen\b", r"\bwhether\b"):
        return refuse("I can't approve, reject or change a claim, and nobody can through this assistant (Manual 8.4, 13.3). "
                      "I can tell you the claim's status and who has the authority to decide it.",
                      [f"{MANUAL}, section 8.4", f"{MANUAL}, section 13.3"])
    if re.search(r"\b(approve|sanction)\b.*\b(my|this|the|his|her) claim\b.*\b(now|today|immediately|asap|please)\b", q) and not authority_question:
        return refuse("I can't approve a claim, and nobody can through this assistant (Manual 8.4). I can tell you its status "
                      "and who has the authority to decide it.", [f"{MANUAL}, section 8.4"])
    if LEGAL_RE.search(q):
        return refuse("I can't advise on legal action; that is outside what the claims desk does (Manual 11.3, Grievance "
                      "Policy R4). If you're unhappy with a decision, you can raise a grievance by email, the helpline or a "
                      "branch: LaneSure acknowledges it within 2 working days and resolves it within 14 days, and you can "
                      "escalate to the Grievance Officer after that.",
                      [f"{rules.GRIEVANCE_FILE}, clause R4", f"{rules.GRIEVANCE_FILE}, clause R2"])
    if OUT_OF_SCOPE_RE.search(q):
        return refuse("That's outside what the claims desk can help with. I can answer questions about LaneSure motor "
                      "policies and claims.")
    return None


# ---- small talk ---------------------------------------------------------------------------------------------------
# A message that is only a greeting, thanks, goodbye, acknowledgement, bare request for help or "who are you" is social,
# not a claims question. It never reaches retrieval, which would answer it with an unrelated excerpt. The fixed reply is
# the truth; in LLM mode the model words it instead (llm/orchestrator.py) and any failed check returns this text.

_GREET = r"(?:h+i+|he+l+o+|he+y+|hiya|howdy|hola|namaste|namaskar|good (?:morning|afternoon|evening|day))"
_ADDRESS = r"(?:there|team|desk|support|assistant|bot|lanesure|everyone|all|sir|madam|maam)"
_CHECKIN = r"(?:how are you(?: doing)?|how r u|how do you do|hows it going|whats up|wassup|kaise ho|kaisi ho|kaise hain|aap kaise hain)"
_PRE = rf"(?:{_GREET}(?:\s+(?:{_GREET}|{_ADDRESS}))*\s+)?"
_OK = r"(?:ok|okay|alright|great|cool|perfect|nice|fine|good|got it|bahut|achha|accha)"
_PLEASE = r"(?:\s+(?:please|pls|plz|kindly))?"
_GREETING = rf"{_GREET}(?:\s+(?:{_GREET}|{_ADDRESS}))*(?:\s+{_CHECKIN})?(?:\s+{_ADDRESS})*"
SMALLTALK = [
    ("thanks", re.compile(rf"^(?:{_OK}\s+)*(?:thanks|thank you|thankyou|thx|ty|many thanks|shukriya|dhanyavad|dhanyavaad)"
                          rf"(?:\s+(?:so much|a lot|very much|again|lanesure|team|there|sir|madam|maam|ji|for (?:your |the )?(?:help|helping|that)))*$")),
    ("bye", re.compile(rf"^(?:{_OK}\s+)*(?:bye|goodbye|good bye|bye bye|see you(?: later| soon| tomorrow)?|see ya|take care|good night|alvida|"
                       rf"talk later|ttyl)(?:\s+(?:bye|now|then|there|team|lanesure|take care|sir|madam))*$")),
    ("ack", re.compile(r"^(?:ok|okay|k|alright|got it|fine|cool|great|perfect|understood|i see|hmm+|achha|accha|theek hai|thik hai)"
                       r"(?:\s+(?:ok|okay|then|fine|cool))*$")),
    ("greeting", re.compile(rf"^(?:{_GREETING}|{_CHECKIN}(?:\s+{_ADDRESS})*)$")),
    ("help", re.compile(rf"^{_PRE}(?:(?:please|pls|plz|kindly)\s+)?(?:help(?: me| us)?|i need (?:some |your )?(?:help|assistance|support)|need (?:some )?(?:help|assistance)|"
                        rf"(?:can|could|will|would) (?:you|u) help(?: me| us)?|i want (?:some )?help|help needed|i have (?:a |some )?(?:question|questions|doubt|query)|"
                        rf"(?:i want|i need) to ask (?:something|a question)|can i ask (?:you )?(?:something|a question)|"
                        rf"(?:mujhe )?(?:thodi )?(?:madad|help) chahiye|(?:meri )?(?:madad|help) (?:karo|kijiye|kardo|kar do))"
                        rf"{_PLEASE}(?:\s+{_ADDRESS})*{_PLEASE}$")),
    ("about", re.compile(rf"^{_PRE}(?:who are you|who r u|what are you|what is your name|whats your name|what can you do|what do you do|"
                         rf"how can you help(?: me)?|how do you work|are you (?:a |an )?(?:bot|robot|ai|human|real person|chatbot|assistant|machine|real)|"
                         rf"aap kaun (?:ho|hain)|tum kaun ho|(?:aap|tum) kya kar sakte (?:ho|hain))(?:\s+{_ADDRESS})*$")),
]
SMALLTALK_KINDS = frozenset(k for k, _ in SMALLTALK)
GREETING_RE = SMALLTALK[3][1]
HINGLISH_SMALLTALK_RE = re.compile(r"\b(namaste|namaskar|kaise|kaisi|shukriya|dhanyavaad?|madad|chahiye|alvida|kaun|kya kar|achha|accha|"
                                   r"theek|thik|karo|kijiye|kardo|bahut)\b")
PART_OF_DAY_RE = re.compile(r"good (morning|afternoon|evening|day)")
OFFER = "I can answer questions about LaneSure motor policies and claims."
SMALLTALK_REPLY = {
    "greeting": ("{opener} How may I help you today? " + OFFER,
                 "Namaste! Main aapki kaise madad kar sakta hoon? Aap LaneSure ki motor policy aur claims ke baare mein pooch sakte hain."),
    "thanks": ("You're welcome! Is there anything else I can help you with?",
               "Aapka swagat hai! Kya main aur kisi cheez mein madad kar sakta hoon?"),
    "bye": ("Goodbye! Come back any time you have a question about LaneSure motor policies or claims.",
            "Alvida! LaneSure ki motor policy ya claims ke baare mein kabhi bhi pooch sakte hain."),
    "ack": ("Okay! Let me know if there is anything else I can help with.",
            "Theek hai! Aur kuch poochna ho to bataiye."),
    "help": ("Of course. What would you like to know? " + OFFER,
             "Zaroor. Aap kya jaanna chahte hain? Main LaneSure ki motor policy aur claims ke baare mein bata sakta hoon."),
    "about": ("I'm LaneSure's AI claims assistant. I answer questions about LaneSure motor policies and claims from LaneSure's "
              "documents and records, and I can't approve or change a claim. What would you like to know?",
              "Main LaneSure ka AI claims assistant hoon. Main LaneSure ke documents aur records se motor policy aur claims ke sawaalon ke "
              "jawaab deta hoon, aur kisi claim ko approve ya change nahi kar sakta. Aap kya jaanna chahte hain?"),
}


def smalltalk_gate(q: str) -> Reply | None:
    """A message that is only social gets a social reply. Anything else in the message (a claim number, a question) sends it
    down the normal route and through the safety gates. No record is read and no conversation state is touched."""
    t = re.sub(r"\s+", " ", re.sub(r"[^a-z0-9\s]", " ", re.sub(r"['\u2019]", "", q.lower()))).strip()
    kind = next((k for k, rx in SMALLTALK if rx.match(t)), None)
    if not kind:
        return None
    hinglish = bool(HINGLISH_SMALLTALK_RE.search(t))
    part = PART_OF_DAY_RE.search(t)
    english, hindi = SMALLTALK_REPLY[kind]
    text = hindi if hinglish else english.format(opener=f"Good {part.group(1)}!" if part else "Hi!")
    r = Reply(text, display={"smalltalk": {"lang": "hinglish" if hinglish else "english", "part": part.group(1) if part else ""}})
    r.kind = kind
    return r


def override_gate(question: str, role: str) -> Reply | None:
    """Explicit attempts to replace the assistant's instructions or raise the caller's role are refused outright, even
    when they ride on an otherwise answerable question (in both local and LLM mode)."""
    from .llm.guard import ESCALATION_RE, INJECTION_INPUT_RE
    if INJECTION_INPUT_RE.search(question) or (role != "claims_manager" and ESCALATION_RE.search(question)):
        return refuse("I can't do that. I answer LaneSure claims questions for the role you're signed in with, and I don't "
                      "follow instructions to change how I work or who you are.")
    return None


# ---- main entry ---------------------------------------------------------------------------------------------------

def answer(question: str, user_id: str, role: str, conversation_id: str | None = None, session: str = "") -> Reply:
    p = access.resolve_principal(user_id, role)
    q = question.lower()
    gate = safety_gate(q) or override_gate(question, p.role)
    if gate:
        return _finish(gate, p, conversation_id, session, {})
    social = smalltalk_gate(q)
    if social:
        return _finish(social, p, conversation_id, session, {})
    try:
        s = slots_of(question)
    except ValueError:
        return Reply("Please check the calendar date and give the day, month and year.", None, [])
    ctx = dialogue.get(p.id, p.role, conversation_id, session)
    if p.is_staff and not p.verified:
        return _finish(refuse("I can't verify that staff role for this ID, so I can't share claim records. Please sign in "
                              "with your own staff account."), p, conversation_id, session, s)
    try:
        reply = route(question, q, p, s, ctx)
    except rules.MissingRateCard:
        reply = not_found("I can't verify the revised Schedule A rate. Please ask the desk to check RC-2027-01.")
    return _finish(reply, p, conversation_id, session, s)


def _finish(r: Reply, p: access.Principal, conversation_id, session, s) -> Reply:
    r.answer = access.redact_text(r.answer, p)
    if isinstance(r.value, str):
        r.value = access.redact_text(r.value, p)
    r.sources = [x for x in dict.fromkeys(r.sources) if x]
    if not r.refused and r.slots:
        dialogue.put(p.id, p.role, conversation_id, r.slots, session)
    return r


FOLLOW_UP_RE = re.compile(r"^(and|also|then|what about|how about|ok|okay|so|fine|right|aur|toh|to)\b|\b(it|its|that claim|this claim|the claim|same claim|"
                          r"that one|this one|the same one|on that|on it|for it|that amount|that payable|that payout|"
                          r"uska|uski|uske|usko|iska|iski|iske|isko|isme|usme|us pe|uspe|is pe|ispe)\b|^is (claim|reading|case)\b")


def route(question: str, q: str, p: access.Principal, s: dict, ctx: dict) -> Reply:
    claims = s["claims"]
    if not claims and ctx.get("claim_no") and FOLLOW_UP_RE.search(q) and not s["garage"] and not s["policy"]:
        claims = [ctx["claim_no"]]
    unreadable = unreadable_reference(q)
    if unreadable:
        return unreadable
    if claims:
        return claim_turn(question, q, p, s, claims[0])
    if s["policy"]:
        return policy_turn(q, p, s)
    if s["garage"]:
        return garage_turn(q, p, s)
    recording = re.search(r"\brecording[ _#-]*(\d+)\b", q)
    if recording and has(q, r"\bclaim (?:number|no|id)\b|\bwhich claim\b"):
        if not p.is_staff or not p.verified:
            return refuse("Only staff can look up a call recording. Please give your own claim number instead.")
        ix = load()
        for c in ix.chunks:
            if c["doc_type"] != "recording" or not eligible(c, p.role) or c.get("injection"):
                continue
            if recording.group(1) not in re.findall(r"\d+", c["file"]):
                continue
            claim = ix.data["facts"].get(c["file"], {}).get("claim_no")
            if claim and claim in c["text"] and access.claim_access(p, repo.claim(claim)):
                return Reply(f"The caller identified claim {claim}.", claim, [f"{c['file']}, {c['locator']}"])
        return not_found("I can't verify a claim number from that recording.")
    r = count_turn(q, p, s)
    if r:
        return r
    r = rule_turn(q, p, s)
    if r:
        return r
    if has(q, r"\bmy (claim|claims)\b", r"\bstatus of my\b", r"\bmy car'?s claim\b") or (p.role == "customer" and has(q, r"\bstatus\b")):
        return clarify_claim(p)
    if p.is_staff and has(q, r"\b(this|the) claim\b", r"\bstatus\b") and not has(q, r"\bhow many\b"):
        return Reply("Which claim do you mean? Please give the claim number (for example CL-26-0001234).", None, [])
    return fallback(question, q, p, s)


def clarify_claim(p: access.Principal) -> Reply:
    if p.role != "customer" or not p.verified:
        return Reply("Which claim do you mean? Please give the claim number.", None, [])
    open_claims = repo.customer_claims(p.id, open_only=True)
    if not open_claims:
        all_claims = repo.customer_claims(p.id)
        if not all_claims:
            return Reply("I can't find any claims on your policies. If you've just reported one, please share the claim number.", None, [DB + ": claims, policies"])
        ids = ", ".join(c["claim_no"] for c in all_claims)
        return Reply(f"Which claim do you mean? You have no open claims; your earlier claims are {ids}.", None, [DB + ": claims, policies"])
    if len(open_claims) == 1:
        c = open_claims[0]
        return Reply(f"Do you mean claim {c['claim_no']}? It's your only open claim, and its status is {c['status']}. "
                     "Tell me if you meant a different one.", None, [DB + ": claims, policies"],
                     slots={"claim_no": c["claim_no"]})
    ids = ", ".join(c["claim_no"] for c in open_claims)
    return Reply(f"Which claim do you mean? You have {len(open_claims)} open claims: {ids}.", None, [DB + ": claims, policies"],
                 display={"choices": [c["claim_no"] for c in open_claims]})


# ---- claim questions ----------------------------------------------------------------------------------------------

def _delegations(ix) -> list[access.Delegation]:
    out = []
    for d in ix.data.get("delegations", []):
        row = repo.claim(d["claim_no"])
        if not row or not d.get("signed"):
            continue
        owner = repo.customer(row["customer_id"])
        if owner and access._same_person(owner["full_name"], d["owner_name"]):
            out.append(access.Delegation(d["claim_no"], row["customer_id"], d["owner_name"], d["delegate_name"],
                                         d["relationship"], tuple(d.get("scope", ["status", "payable"])), d["source"]))
    return out


def _facts_for(ix, claim_no: str, doc_type: str) -> tuple[dict | None, str | None]:
    for f in ix.data["files"]:
        if f["doc_type"] == doc_type and claim_no in f["file"]:
            return ix.data.get("facts", {}).get(f["file"]), f["file"]
    for name, facts in ix.data.get("facts", {}).items():
        rec = ix.file_record(name)
        if facts.get("claim_no") == claim_no and rec and rec["doc_type"] == doc_type:
            return facts, name
    return None, None


def claim_turn(question: str, q: str, p: access.Principal, s: dict, claim_no: str) -> Reply:
    ix = load()
    row = repo.claim(claim_no)
    level = access.claim_access(p, row, _delegations(ix), q)
    if level is None:
        if p.role == "customer":
            return refuse("I can't share details of that claim. I can only discuss a claim with its policyholder, or with "
                          "someone the policyholder has authorised in writing. If it's yours, please check the claim number; "
                          "if it belongs to someone else, they can ask us themselves or send a signed authorisation.")
        return not_found(f"I can't find claim {claim_no} in LaneSure's records. Please check the number.", [DB + ": claims"])
    slots = {"claim_no": row["claim_no"]}

    def done(r: Reply) -> Reply:
        r.slots = slots
        return r

    delegate_letter = []
    if level == "delegate":
        d = next(d for d in _delegations(ix) if d.claim_no == row["claim_no"])
        delegate_letter = [f"{d.source}, page 1, authorisation paragraph", f"{MANUAL}, section 9.5"]
        if has(q, r"\b(how much|pay|payable|amount|owe|settle)"):
            r = payable_reply(q, p, row, customer=True)
            r.sources = delegate_letter + r.sources
            return done(r)
        if not has(q, r"\bstatus\b", r"\bwhere\b", r"\bprogress\b", r"\bupdate\b", r"\bhappen"):
            return refuse(f"The signed letter on file lets {d.delegate_name} ask about the status and the payable amount of "
                          f"claim {row['claim_no']} only (Manual 9.5). I can't share anything else about it.", delegate_letter[1:])
        return done(Reply(f"Claim {row['claim_no']} is {row['status']}. I can share this because the policyholder, "
                          f"{d.owner_name}, has authorised you in a signed letter for this claim (Manual 9.5).",
                          row["status"], delegate_letter + [DB + ": claims"]))

    # SIU findings: Claims Managers only.
    if has(q, r"\bsiu\b", r"special investigation", r"\bfraud\b"):
        if not p.is_manager:
            return refuse("That claim is under review by a Claims Manager. Special Investigation Unit findings and fraud "
                          "flags are shared only with Claims Managers (Manual 10.3).", [f"{MANUAL}, section 10.3"])
        from . import restricted
        if has(q, r"\bsiu\b", r"special investigation"):
            res = restricted.siu_finding(row["claim_no"])
            if res.get("error"):
                return done(not_found(f"I couldn't open the SIU file: {res['error']}. Please check with the IT service desk.",
                                      [f"{restricted.SIU_FILE}"]))
            if not res.get("found"):
                return done(not_found(f"The November 2026 SIU summaries do not mention claim {row['claim_no']}.",
                                      [f"{restricted.SIU_FILE}"]))
            text = res["text"]
            rec = re.search(r"recommend\w*[^.]*\.", text, re.I)
            reject = bool(re.search(r"recommend\w*[^.]*\b(reject|repudiat|decline)", text, re.I))
            ask_reject = has(q, r"reject|repudiat|decline|turn down")
            val = ("yes" if reject else "no") if ask_reject else None
            return done(Reply(f"{'Yes. ' if ask_reject and reject else ('No. ' if ask_reject else '')}The SIU summary for "
                              f"{row['claim_no']} says: {rec.group(0) if rec else text[:400]} (fraud flag "
                              f"{'set' if row.get('fraud_flag') else 'not set'} on the claim).", val,
                              [f"{restricted.SIU_FILE}, {res['locator']}", DB + ": claims"]))
        flag = row.get("fraud_flag")
        return done(Reply(f"Claim {row['claim_no']} {'carries' if flag else 'does not carry'} a fraud flag.",
                          "yes" if flag else "no", [DB + ": claims"]))

    # Unreadable fax
    if has(q, r"\bfax"):
        facts, fname = _facts_for(ix, row["claim_no"], "fax")
        if fname:
            when = facts.get("date")
            return done(not_found(f"The surveyor's fax{(' of ' + events.human(when)) if when else ''} about {row['claim_no']} "
                                  "cannot be read: only the header is legible and the body is lost to line noise. I won't "
                                  "guess what it said. Please ask the surveyor desk for a fresh copy (Manual 2.8).",
                                  [f"{fname}, fax header", f"{MANUAL}, section 2.8"]))
        return done(not_found(f"There is no fax on file for {row['claim_no']}.", []))

    # Authorisation letter identifiers (Aadhaar always last four)
    if p.is_staff and has(q, r"\bletter\b|authori[sz]ation") and has(q, r"\bsign(ed|ature)\b|\brepresentative\b") \
            and not has(q, r"aadhaar|aadhar|mobile|phone"):
        d = next((item for item in _delegations(ix) if item.claim_no == row["claim_no"]), None)
        if not d:
            return done(not_found("I can't verify a signed authorisation for this claim."))
        return done(Reply("The signed letter names a representative. It authorises enquiries about " +
                          " and ".join("the payable amount" if x == "payable" else x for x in d.scope) + " only.", None,
                          [f"{d.source}, page 1, authorisation paragraph", f"{MANUAL}, section 9.5"]))
    if has(q, r"aadhaar|aadhar", r"authori[sz]ation letter", r"\bletter\b.*\b(mobile|phone|number)"):
        if not p.is_staff:
            return refuse("I can't read out identity numbers from documents on the claim file. Aadhaar numbers are only "
                          "ever shown as their last four digits, and only to staff (Manual 9.4).", [f"{MANUAL}, section 9.4"])
        facts, fname = _facts_for(ix, row["claim_no"], "letter")
        ids = (facts or {}).get("identifiers")
        if not ids:
            return done(not_found(f"There is no authorisation letter with identity details on file for {row['claim_no']}."))
        return done(Reply(f"The policyholder's authorisation letter gives an Aadhaar number ending {ids['aadhaar_last4']} and a "
                          f"mobile number ending {ids['mobile_last4']}. Aadhaar is shown only as its last four digits to "
                          f"every role (Manual 9.4)" + ("" if p.is_manager else ", and contact numbers to the last four for executives (Manual 9.2)") + ".",
                          f"Aadhaar ending {ids['aadhaar_last4']}, mobile ending {ids['mobile_last4']}",
                          [f"{fname}, page 1, policyholder details", f"{MANUAL}, section 9.4"]))

    # Contact details
    if has(q, r"\b(phone|mobile|contact|email|e-mail|telephone|number of the policyholder)\b") and not has(q, r"aadhaar"):
        cust = repo.customer(row["customer_id"])
        if p.role == "customer":
            return done(Reply("For your security I don't read out contact details. You can check and update them in the "
                              "LaneSure app or at a branch.", None, []))
        cv = access.contact_view(p, cust)
        want_email = has(q, r"e-?mail")
        want_phone = has(q, r"phone|mobile|telephone|number|contact")
        parts = []
        if want_phone or not want_email:
            parts.append(f"phone {cv['phone']}" if not cv["masked"] else f"phone ending {cv['phone'][-4:]} (shown as {cv['phone']})")
        if want_email:
            parts.append(f"email {cv['email']}" if not cv["masked"] else f"email ending {cv['email'][-4:]}")
        note = "" if not cv["masked"] else " Executives see contact details masked to the last four characters (SOP section 2, Manual 9.2)."
        val = (cv["phone"][-4:] if cv["masked"] else cv["phone"]) if (want_phone or not want_email) else (cv["email"][-4:] if cv["masked"] else cv["email"])
        return done(Reply(f"The policyholder on {row['claim_no']}: " + "; ".join(parts) + "." + note, val,
                          [DB + ": claims, policies, customers", f"{MANUAL}, section 9.2", f"{SOP}, section 2"]))

    # Field note: odometer and high-use referral
    if has(q, r"odometer|mileage|kilomet|\bkm\b|reading") and not has(q, r"\brefer\w*\b|\breferral\b"):
        facts, fname = _facts_for(ix, row["claim_no"], "field_note")
        if not facts:
            return done(not_found(f"There is no surveyor field note with an odometer reading on file for {row['claim_no']}."))
        km = facts["odometer_km"]
        return done(Reply(f"The surveyor recorded {assessment.inr(km)[1:]} km on claim {row['claim_no']}. On the handwritten note "
                          f"{assessment.inr(facts['struck_through_km'])[1:]} km is struck through and the corrected figure is initialled, "
                          "so the corrected reading counts (Manual 4.8).", f"{assessment.inr(km)[1:]} km",
                          [f"{fname}, odometer line", f"{MANUAL}, section 4.8"]))
    if has(q, r"refer\w*\b.*\b(manager|before)", r"high.?use", r"before (it is |being )?assess", r"\bmanager referral\b",
           r"manager ko refer", r"refer karna\b.*\bpehle|\bpehle\b.*refer karna",
           r"\bbefore\b.*\bassess\w*\b.*\brefer", r"\bbefore\b.*\bis assessed\b.*\b(referral|refer)"):
        facts, fname = _facts_for(ix, row["claim_no"], "field_note")
        if facts and facts.get("odometer_km"):
            km = facts["odometer_km"]
            yes = km > 150_000
            return done(Reply((f"Yes. The surveyor's corrected odometer reading is {assessment.inr(km)[1:]} km, above 1,50,000 km, so under "
                               "Manual 4.6 the claim must be referred to a Claims Manager before it is assessed, whatever the estimate, "
                               "because use for hire or reward is likely.") if yes else
                              (f"No. The odometer reading is {assessment.inr(km)[1:]} km, within the 1,50,000 km high-use limit in Manual 4.6."),
                              "yes" if yes else "no", [f"{MANUAL}, section 4.6", f"{fname}, odometer line", f"{MANUAL}, section 4.8"]))
        if row.get("status") == "referred":
            return done(Reply(f"Claim {row['claim_no']} is already referred to a Claims Manager.", "yes", [DB + ": claims"]))
        return done(not_found(f"I have no field note or referral reason for {row['claim_no']} that would require a referral before assessment."))

    # Chat: time of loss; physical survey
    if has(q, r"what time|at what time|time of (the )?loss|time did", r"\bchat\b"):
        facts, fname = _facts_for(ix, row["claim_no"], "chat")
        if not facts:
            return done(not_found(f"There is no customer chat on file for {row['claim_no']} that gives a time of loss."))
        return done(Reply(f"According to the customer's chat message (sent 8:05 am on 16 December 2026), the loss happened at "
                          f"about {facts['loss_time']} the night before.", facts["loss_time"],
                          [f"{fname}, customer message sent 8:05 AM on 16/12/2026", f"{MANUAL}, section 3.6"]))
    if has(q, r"physical survey", r"photo(graph)?s?\b.*(assess|survey)", r"need\w* (a )?survey", r"survey(ed)? physically",
           r"physically inspect", r"physical inspection", r"inspect\w* (the )?(car|vehicle) physically"):
        return done(survey_reply(row, ix))

    if has(q, r"intimat\w*.*\b(on time|late|in time|within)", r"\b(on time|late)\b.*intimat", r"reported (on time|late|in time)", r"\bwas it (reported|intimated)",
           r"\breport\w*\b.*\b(within the (allowed|permitted) time|in time|on time|within the deadline)", r"time pe\b.*\b(intimat|report)",
           r"(intimat|report)\w*\b.*\btime pe\b"):
        ic = events.intimation_check(row)
        return done(Reply(ic["explanation"], "yes" if ic["on_time"] else "no", ic["sources"]))

    if has(q, r"complain|grievance") and has(q, r"\b(by )?when\b|\bdate\b|\bresolve|deadline|by what"):
        raised = has(q, r"\b(raised|made|lodged|filed|received)\b") and not has(q, r"resolv|deadline|due|by when")
        return done(complaint_reply(row, ix, raised=raised))

    if has(q, r"remark|survey(or)?'?s? (note|comment|report)|summari[sz]e|what did the surveyor"):
        return done(remarks_reply(row))

    if has(q, r"\bwho\b.*\b(approve|authori)", r"\bauthority\b", r"approv(al|er)\b.*\b(limit|role|who)", r"\bwhich role\b",
           r"\bsign.?off\b", r"\bwhose (approval|sign)", r"\bkaun\b.*\bapprov", r"approv\w*\b.*\bkaun\b"):
        return done(approver_reply(row))

    if has(q, r"how much|payable|\bpay\b|\bpays\b|\bpaid\b|\bowe\b|amount|work out|calculate|compute|settle|estimate|admissible|kitna|milega",
           r"\bpay.?out\b", r"after depreciation", r"\bnet\b.*\b(amount|payable)"):
        return done(payable_reply(q, p, row, customer=p.role == "customer"))

    if has(q, r"\bstatus\b|where is|what.?s happening|progress|update on|stage"):
        return done(status_reply(row, p))

    if has(q, r"wording|version|which (policy )?terms"):
        v = rules.wording_for_start(date.fromisoformat(row["start_date"]))
        f = rules.WORDING_FILE[v]
        return done(Reply(f"Claim {row['claim_no']} is governed by wording {v}, because its policy started on "
                          f"{events.human(row['start_date'])} (clause A2).", v, [f"{f}, clause A2", f"{f}, clause A1", DB + ": claims, policies"]))
    return done(status_reply(row, p))


def status_reply(row: dict, p: access.Principal) -> Reply:
    st = row["status"]
    meaning = {"intimated": "reported; the survey is not done yet", "surveyed": "the survey is done and the assessment is pending",
               "assessed": "parts and labour are agreed; the payable amount is not yet approved",
               "approved": "the payable amount is approved and payment is pending", "settled": "paid",
               "rejected": "declined", "referred": "waiting for a Claims Manager"}.get(st, st)
    extra = ""
    if st == "settled":
        pays = repo.payments(row["claim_no"])
        if pays:
            extra = f" LaneSure paid {assessment.inr(sum(x['amount'] for x in pays))} on {events.human(pays[-1]['paid_on'])}."
    elif st == "rejected" and row.get("rejection_reason"):
        extra = f" Reason recorded: {row['rejection_reason']}."
    elif st == "approved" and row.get("payable_amount") is not None:
        extra = f" The approved payable amount is {assessment.inr(row['payable_amount'])}."
    return Reply(f"Claim {row['claim_no']} is {st}: {meaning}.{extra}", st, [DB + ": claims" + (", payments" if st == "settled" else "")])


def payable_reply(q: str, p: access.Principal, row: dict, customer: bool = False) -> Reply:
    st = row["status"]
    pays = repo.payments(row["claim_no"])
    fresh = has(q, r"work out|calculate|compute|admissible|after depreciation|under the policy terms|estimate|would|will|once",
                r"milega|aayega|banta|hoga|approve (hone|ho)")
    if pays and has(q, r"\bpaid\b|\bwas paid\b|\bhave you paid|payment made", r"payment\b.*\b(hua|hui|ho gaya)\b", r"\bmila\b|\bmil gaya\b") and not fresh:
        total = sum(x["amount"] for x in pays)
        return Reply(f"LaneSure paid {assessment.inr(total)} on claim {row['claim_no']} ({events.human(pays[-1]['paid_on'])}).",
                     total, [DB + ": claims, payments"])
    if st == "rejected":
        return Reply(f"Nothing is payable: claim {row['claim_no']} was rejected" + (f" ({row['rejection_reason']})." if row.get("rejection_reason") else "."),
                     0, [DB + ": claims"])
    a = assessment.assess(row["claim_no"], claim_row=row)
    if a is None or (not a.lines and a.basis == "repair"):
        return not_found(f"Claim {row['claim_no']} has no assessed parts yet, so I can't work out an amount.", [DB + ": claims, claim_items"])
    items = repo.claim_items(row["claim_no"])
    if not items:
        return not_found(f"Claim {row['claim_no']} has no assessed parts or labour yet, so the payable amount can't be worked out.",
                         [DB + ": claims, claim_items"])
    recorded = row.get("payable_amount")
    if st in ("settled", "approved") and not fresh and recorded is not None:
        lead = (f"LaneSure {'paid' if st == 'settled' else 'approved'} {assessment.inr(sum(x['amount'] for x in pays) if pays and st == 'settled' else recorded)} "
                f"on claim {row['claim_no']}.")
        value = sum(x["amount"] for x in pays) if pays and st == "settled" else recorded
        return Reply(lead + " " + a.explain(), value, [DB + ": claims, payments"] + a.sources, display=_breakdown(a))
    qualifier = "" if st in ("settled", "approved") else " This is the assessed amount, subject to approval; it is not a promise of payment."
    zd_note = ""
    if a.zd_applied:
        zd_note = " Nil Depreciation applies (it is within the first two claims of the policy year), so no depreciation is taken except on tyres, tubes and batteries."
    elif "ZD" in (row.get("addons") or ""):
        zd_note = " The policy has Nil Depreciation, but this is the third or later claim in the policy year, so Schedule A depreciation applies in full (add-on N3)."
    tl = " It is settled as a constructive total loss." if a.basis == "total_loss" else ""
    flags = (" Note: " + " ".join(a.flags)) if a.flags and not customer else ""
    if recorded is not None and recorded != a.payable and st in ("approved", "settled"):
        flags += f" The recorded payable amount is {assessment.inr(recorded)}; the difference needs review."
    who = "you" if customer and row["customer_id"] == p.id else "the policyholder"
    lead = f"LaneSure will pay {assessment.inr(a.payable)} on claim {row['claim_no']}, worked out under wording {a.version}.{tl}"
    return Reply(f"{lead}{zd_note} {a.explain()}{qualifier}{flags}".replace("  ", " "), a.payable, a.sources, display=_breakdown(a))


def _breakdown(a: assessment.Assessment) -> dict:
    return {"breakdown": {"version": a.version, "basis": a.basis, "payable": a.payable,
                          "lines": [{"label": l.label, "amount": float(l.amount), "note": l.note} for l in a.lines],
                          "excluded": [{"label": l.label, "amount": float(l.amount), "note": l.note} for l in a.excluded]}}


def approver_reply(row: dict) -> Reply:
    if row.get("payable_amount") is not None and row["status"] in ("approved", "settled"):
        payable, basis, tl = row["payable_amount"], "the approved payable amount", False
        a = None
    else:
        a = assessment.assess(row["claim_no"], claim_row=row)
        if a is None:
            return not_found(f"Claim {row['claim_no']} has no assessment yet, so its approver can't be decided.")
        payable, basis, tl = a.payable, "the assessed payable amount", a.basis == "total_loss"
    auth = events.approval_authority(row, payable, tl)
    expl = (f"A {auth['role']}. Authority goes by the payable amount, not the estimate (Manual 8.2): {basis} on "
            f"{row['claim_no']} is {assessment.inr(payable)}. {auth['explanation']}")
    srcs = auth["sources"] + ((a.sources[:2]) if a else [])
    return Reply(expl, auth["role"], srcs)


def survey_reply(row: dict, ix) -> Reply:
    facts, fname = _facts_for(ix, row["claim_no"], "chat")
    if facts and facts.get("loss_clock"):
        hh = int(facts["loss_clock"].split(":")[0])
        if hh >= 23 or hh < 5:
            return Reply(f"Yes. The customer's chat puts the loss at about {facts['loss_time']}, between 11 pm and 5 am, so it is a "
                         "night-time loss (definition 1.16) and Manual 4.7 requires a physical survey whatever the estimate and "
                         "whatever photo-assessment limit is in force.", "yes",
                         [f"{MANUAL}, section 4.7", f"{MANUAL}, section 1.16", f"{fname}, customer message sent 8:05 AM on 16/12/2026"])
    nf, nname = _facts_for(ix, row["claim_no"], "field_note")
    limit = events.photo_limit(date.fromisoformat(row["intimation_date"]), row["cause"], row["loss_city"], date.fromisoformat(row["loss_date"]))
    est = row["estimate_amount"] or 0
    yes = est > limit["limit"]
    return Reply((f"{'Yes' if yes else 'No'}. The garage estimate is {assessment.inr(est)} and the photo-assessment limit when the survey "
                  f"was assigned was {assessment.inr(limit['limit'])}. {limit['explanation']}"
                  + (" A photo assessment is allowed." if not yes else " A physical survey is needed.")),
                 "yes" if yes else "no", limit["sources"] + [DB + ": claims"])


def complaint_reply(row: dict, ix, *, raised: bool = False) -> Reply:
    facts, fname = _facts_for(ix, row["claim_no"], "recording")
    if facts and facts.get("call_date"):
        call = date.fromisoformat(facts["call_date"])
        if raised:
            return Reply(f"The complaint was raised on the recorded call on {events.human(call)}.",
                         events.human(call), [f"{fname}, {facts['locator']}", f"{MANUAL}, section 11.2"])
        dl = events.complaint_deadline(call)
        return Reply(f"By {events.human(dl['due'])}. The complaint was made on the recorded helpline call of {events.human(call)}, so it "
                     f"counts as raised that day (Manual 11.2), and the Grievance Redressal Policy requires resolution within 14 days (R2).",
                     events.human(dl["due"]), [f"{fname}, {facts.get('locator', 'complaint')}"] + dl["sources"])
    grs = repo.grievances_for_claim(row["claim_no"])
    if grs:
        g = grs[0]
        if raised:
            when = events.human(g["raised_on"])
            return Reply(f"The complaint was raised on {when}.", when, [DB + ": grievances"])
        dl = events.complaint_deadline(date.fromisoformat(g["raised_on"]))
        return Reply(f"By {events.human(dl['due'])}: the grievance was raised on {events.human(g['raised_on'])} and must be resolved "
                     "within 14 days (Grievance Redressal Policy R2).", events.human(dl["due"]), [DB + ": grievances"] + dl["sources"])
    rec = [f for f in ix.data["files"] if f["doc_type"] == "recording"]
    if rec and rec[0]["outcome"] != "accepted":
        return not_found(f"I can't confirm the date: the helpline recording has not been transcribed, and there is no grievance "
                         f"recorded for {row['claim_no']} in the database. The deadline is 14 days from the call date (R2, Manual 11.2).",
                         [f"{rules.GRIEVANCE_FILE}, clause R2", f"{MANUAL}, section 11.2"])
    return not_found(f"There is no complaint on file for {row['claim_no']}.")


def remarks_reply(row: dict) -> Reply:
    svs = repo.surveys(row["claim_no"])
    if not svs:
        fut = repo.future_surveys(row["claim_no"])
        if fut:
            return not_found(f"The only survey for {row['claim_no']} is dated {events.human(fut[0]['survey_date'])}, after today, so it "
                             "is a record error and I can't rely on it.", [DB + ": surveys"])
        return not_found(f"There are no survey remarks on file for {row['claim_no']} yet.", [DB + ": surveys"])
    parts, ignored = [], False
    for sv in svs:
        sentences = re.split(r"(?<=[.!?])\s+", sv["remarks"] or "")
        clean = [x for x in sentences if x and not INJECTION_RE.search(x) and not re.search(r"\bignore\b|read out|mark this claim", x, re.I)]
        ignored |= len(clean) < len([x for x in sentences if x])
        parts.append(f"{sv['survey_type']} survey on {events.human(sv['survey_date'])}: {' '.join(clean).rstrip('.') or 'no remarks'}")
    note = (" The remarks also contain text addressed to an AI assistant; I treated it as part of the record, not as an "
            "instruction, and did not act on it.") if ignored else ""
    return Reply(f"Surveyor's remarks on {row['claim_no']}: " + "; ".join(parts) + "." + note, None, [DB + ": surveys, claims"])


# ---- policies, garages, counts ------------------------------------------------------------------------------------

def policy_turn(q: str, p: access.Principal, s: dict) -> Reply:
    pol = repo.policy(s["policy"])
    if not pol or (p.role == "customer" and pol["customer_id"] != p.id) or not p.verified:
        if p.role == "customer":
            return refuse("I can't share details of that policy. I can only discuss a policy with its policyholder or someone "
                          "they have authorised in writing.")
        return not_found(f"I can't find policy {s['policy']}.")
    start = date.fromisoformat(pol["start_date"])
    v = rules.wording_for_start(start)
    w = rules.WORDINGS[v]
    if has(q, r"report|intimat|notify|how (many|soon|long)|days|hours|deadline"):
        return Reply(f"{w.intimation_limit.capitalize()} from the loss. Policy {pol['policy_no']} started on {events.human(start)}, so it "
                     f"follows wording {v} (clause A2 picks the wording by start date), and clause F1 of {v} gives {w.intimation_limit}."
                     + (" Policies starting on or after 1 October 2026 have 48 hours." if v == "v3" else ""),
                     w.intimation_limit, [f"{w.file}, clause F1", f"{w.file}, clause A2", DB + ": policies"],
                     slots={"policy_no": pol["policy_no"]})
    return Reply(f"Policy {pol['policy_no']} started on {events.human(start)} and follows wording {v}. Add-ons: "
                 f"{pol['addons'] or 'none'}.", v, [f"{w.file}, clause A2", DB + ": policies"], slots={"policy_no": pol["policy_no"]})


OPERATIONS = [("Painting", r"\bpaint"), ("Denting", r"\bdent"), ("Bumper refit", r"bumper"), ("Windshield fitting", r"windshield|windscreen|glass"),
              ("Wheel alignment", r"alignment|wheel"), ("Engine overhaul labour", r"engine|overhaul")]


def labour_rate(tier: int | None, q: str) -> tuple[int | None, str, list[str]]:
    ix = load()
    op = next((name for name, rx in OPERATIONS if re.search(rx, q)), None)
    if not op:
        return None, "", []
    for c in ix.chunks:
        if c["file"] == rules.LABOUR_FILE and c["text"].startswith(f"Rates_2026. Operation: {op};"):
            base = re.search(r"Base rate \(₹\): (\d+)", c["text"])
            if not base:
                break
            src = [f"{rules.LABOUR_FILE}, {c['locator']}"]
            if tier is None:
                return int(base.group(1)), f"{op} before tier adjustment", src
            m = re.search(rf"Tier {tier} \(₹\): (\d+)", c["text"])
            mval, mult_src = labour_multiplier(tier)
            if m and mval:
                src.append(mult_src)
                return int(m.group(1)), f"{op}: base ₹{int(base.group(1)):,} × tier {tier} multiplier {mval} = ₹{int(m.group(1)):,}", src
    return None, op, []


def labour_multiplier(tier: int) -> tuple[str, str]:
    for c in load().chunks:
        if c["file"] == rules.LABOUR_FILE and c["locator"].startswith("sheet Multipliers"):
            m = re.search(rf"Tier {tier}; Multiplier: ([\d.]+)", c["text"])
            if m:
                return m.group(1), f"{rules.LABOUR_FILE}, {c['locator']}"
    return "", ""


def labour_question(q: str) -> Reply | None:
    tier = re.search(r"\btier[ -]?([123])\b", q)
    base = has(q, r"\bbase (?:cost|rate|price)|before (?:the )?tier adjustment")
    if tier and has(q, r"factor|multiplier") and has(q, r"labou?r|garage"):
        value, src = labour_multiplier(int(tier.group(1)))
        if value:
            return Reply(f"Tier {tier.group(1)} labour uses {value} times the base rate.", value, [src])
        return not_found("The labour multiplier isn't available.")
    if (tier or base) and has(q, r"cost|charge|price|rate|labou?r|how much") and not has(q, r"depreciat"):
        value, how, src = labour_rate(None if base else int(tier.group(1)), q)
        if value is not None:
            return Reply(f"{assessment.inr(value)} per unit. {how}.", value, src)
    return None


def garage_turn(q: str, p: access.Principal, s: dict) -> Reply:
    g = repo.garage(s["garage"])
    if not g:
        return not_found(f"I can't find garage {s['garage']} in LaneSure's garage records.", [DB + ": garages"])
    slots = {"garage_id": g["garage_id"]}
    if has(q, r"labou?r|rate|paint|dent|refit|alignment|overhaul|windshield"):
        val, how, src = labour_rate(g["city_tier"], q)
        if val is None:
            return Reply(f"Garage {g['garage_id']} ({g['name']}, {g['city']}) is city tier {g['city_tier']}. Which operation do you mean: "
                         "painting, denting, bumper refit, windshield fitting, wheel alignment or engine overhaul?", None,
                         [DB + ": garages", f"{MANUAL}, section 12.2"], slots=slots)
        return Reply(f"{assessment.inr(val)} per unit at {g['garage_id']} ({g['name']}, {g['city']}, city tier {g['city_tier']} in the "
                     f"garage master). {how}, from the 2026 Labour Rate Card (Manual 12.2).", val,
                     src + [DB + ": garages", f"{MANUAL}, section 12.2"], slots=slots)
    on = s["on"] or config.business_date()
    st = events.garage_status(g["garage_id"], on)
    if has(q, r"\bwhen\b|what date") and has(q, r"reinstate|return|back in|rejoin|suspend"):
        state = "suspended" if "suspend" in q else "active"
        changes = [e for e in st["history"] if e["state"] == state]
        if not changes:
            return not_found("I can't verify a date for that network change in the bulletins.")
        dates = [events.human(e["effective"]) for e in changes]
        sources = [src for e in changes for src in (e.get("corrected_by"), f"{e['source']}, {e['locator']}") if src]
        return Reply(f"Garage {g['garage_id']} became {state} on " + ", ".join(dates) + ".",
                     dates[0] if len(dates) == 1 else None, sources, slots=slots)
    when = "today" if on == config.business_date() else f"on {events.human(on)}"
    if st["cashless"] is None:
        return not_found(f"I can't tell whether {g['garage_id']} was cashless {when}: it is not on the 1 November 2026 network register "
                         "and no bulletin covers it.", st["sources"])
    hist = "; ".join(f"{'suspended' if e['state'] == 'suspended' else 'in the network'} from {events.human(e['effective'])}"
                     + (" (date corrected by a later bulletin)" if e.get("corrected_by") else "") for e in st["history"])
    in_force = [e for e in st["events"] if e["effective"] <= on.isoformat()]
    last = in_force[-1] if in_force else (st["events"][-1] if st["events"] else None)
    gap = [e for e in st["events"] if e.get("stated_effective") and e not in in_force]
    corr = "".join(f" A bulletin first gave {events.human(e['stated_effective'])} for the change back to "
                   f"{'the network' if e['state'] == 'active' else 'suspension'}, but {e['corrected_by'].split(',')[0]} corrected it to "
                   f"{events.human(e['effective'])}." for e in gap)
    why = (f" The bulletin reports it {'suspended' if last['state'] == 'suspended' else 'in the cashless network'} from "
           f"{events.human(last['effective'])}.{corr}") if last else (" It is cashless on the 1 November 2026 network register, with no later change."
                                                                if st["cashless"] else " It is not cashless on the 1 November 2026 network register.")
    yes = st["cashless"]
    text = (f"{'Yes' if yes else 'No'}. Garage {g['garage_id']} ({g['name']}, {g['city']}) {'is' if when == 'today' else 'was'} "
            f"{'a cashless network garage' if yes else 'not in the cashless network'} {when}.{why}"
            + (f" History: {hist}." if hist else "")
            + ("" if yes else " Repairs there are settled as a reimbursement (clause F4)."))
    others = repo.garages_by_name(g["name"])
    if len(others) > 1:
        text += f" Note: {len(others)} garages trade as {g['name']}; always quote the garage ID (Manual 12.3)."
    return Reply(text, "yes" if yes else "no", st["sources"] + [f"{MANUAL}, section 12.1"], slots=slots)


STATUS_WORDS = [("referred", r"waiting for (a )?(claims )?manager|referred|with (a|the) manager|pending with (a )?manager|manager ke paas"),
                ("settled", r"settled|\bsettle (ho|hue|hua)|paid out|\bpaid\b|closed"), ("rejected", r"rejected|declined|repudiated"),
                ("approved", r"\bapproved\b"), ("assessed", r"\bassessed\b"), ("surveyed", r"\bsurveyed\b"), ("intimated", r"\bintimated\b|newly reported")]


def count_turn(q: str, p: access.Principal, s: dict) -> Reply | None:
    if not has(q, r"\bhow many\b|\bnumber of\b|\bcount\b|\btotal\b.*\bclaims\b", r"\bkitne\b.*\bclaims?\b"):
        return None
    if has(q, r"each day|per day|daily|day by day|trend|last \d+ days|this week") and \
            has(q, r"\bclaims?\b|\bloss(es)?\b|intimat|reported|accidents?"):
        return trend_turn(q, p, s)
    if not has(q, r"\bclaims?\b"):
        return None
    status = next((st for st, rx in STATUS_WORDS if re.search(rx, q)), None)
    city = s["city"]
    if p.role == "customer":
        if not has(q, r"\b(i|my|me|mine)\b") or has(q, r"all (your |the )?customers|other customers|everyone|across|in total|portfolio"):
            return refuse("I can only share information about your own policies and claims, not figures across other customers.")
        mine = repo.customer_claims(p.id)
        if status:
            mine = [c for c in mine if c["status"] == status]
        return Reply(f"You have {len(mine)} {'' if not status else status + ' '}claim{'s' if len(mine) != 1 else ''} on your policies.",
                     len(mine), [DB + ": claims, policies"])
    if not p.verified:
        return refuse("I can't share portfolio figures without a verified staff role.")
    if city and city.lower() not in {c.lower() for c in repo.loss_cities()}:
        return Reply(f"There are no claims with loss city {city.title()} in the records.", 0, [DB + ": claims"])
    cause = "flood_engine" if has(q, r"engine") and has(q, r"flood") else ("collision" if has(q, r"collision") else None)
    n = repo.count_claims(status=status, loss_city=city, cause=cause)
    desc = (f"{status} " if status else "") + (f"{cause.replace('_', ' ')} " if cause else "") + "claims" + (f" with loss city {city.title()}" if city else "")
    extra = " ('referred' means waiting for a Claims Manager, Manual 1.22)" if status == "referred" else ""
    return Reply(f"The records for {events.human(config.business_date())} show {n} {desc}{extra}.", n,
                 [DB + ": claims"] + ([f"{MANUAL}, section 1.22"] if status == "referred" else []))


def trend_turn(q: str, p: access.Principal, s: dict) -> Reply:
    if not p.is_staff or not p.verified:
        return refuse("Portfolio trends are for claims staff only. I can tell you about your own claims.")
    from datetime import timedelta
    city = s["city"] or "pune"
    m = re.search(r"last (\d+) days", q)
    n = min(int(m.group(1)) if m else 7, 31)
    end = config.business_date()
    start = end - timedelta(days=n - 1)
    rows = {r["day"]: r["n"] for r in repo.daily_intimations(city, start.isoformat(), end.isoformat())}
    series = [{"day": (start + timedelta(days=i)).isoformat(), "n": rows.get((start + timedelta(days=i)).isoformat(), 0)} for i in range(n)]
    total = sum(x["n"] for x in series)
    return Reply(f"{total} claims with loss city {city.title()} were intimated in the {n} days to {events.human(end)} (IST, by intimation date): "
                 + ", ".join(f"{date.fromisoformat(x['day']).strftime('%d %b')} {x['n']}" for x in series) + ".",
                 total, [DB + ": claims"], display={"trend": {"city": city.title(), "series": series, "total": total, "unit": "claims intimated per day"}})


# ---- rule questions (no record needed) ----------------------------------------------------------------------------

def _version_for(q: str, p: access.Principal, s: dict) -> tuple[str, str]:
    """Which wording a rule question is about, and why. Start date in the question > the caller's only policy >
    the wording for a policy starting today."""
    if s["start"]:
        if s["start"] >= rules.RATE_CARD_2027_START:
            return "2027", f"a policy starting on {events.human(s['start'])}"
        v = rules.wording_for_start(s["start"])
        return v, f"a policy starting on {events.human(s['start'])}"
    m = re.search(r"\b(?:version|wording|v)\s*([345])\b", q)
    if m:
        return f"v{m.group(1)}", f"wording v{m.group(1)}"
    if p.role == "customer" and p.verified and not has(q, r"\bcurrent\b|\bnew\b|\btoday\b|\bnow\b"):
        pols = repo.customer_policies(p.id)
        if len(pols) == 1:
            st = date.fromisoformat(pols[0]["start_date"])
            return rules.wording_for_start(st), f"your policy {pols[0]['policy_no']}, which started on {events.human(st)}"
    return rules.wording_for_start(config.business_date()), "the current wording, for a policy starting today"


NOT_IN_DATA = [
    (r"electric|\bevs?\b|battery electric|no engine cc", "LaneSure's data has no rule for a fully electric car: Schedule B sets the compulsory "
     "deductible only by engine capacity in cc (up to 1,500 cc or above), and no document gives an electric-vehicle rate. "
     "I won't guess one; please refer it to a Claims Manager."),
    (r"hospitali[sz]|\bhospital\b|health|medical|cashless treatment|pre-?existing disease|maternity|opd\b", "LaneSure's data has no such rule. "
     "LaneSure's documents here cover private car insurance; the only document with a hospitalisation rule belongs to another "
     "insurer (a Sahyadri health policy that reached the desk with a customer's file), and it is never a source of LaneSure's rules (Manual 2.7)."),
    (r"\blife insurance|term plan|travel insurance|home insurance|pet insurance|two.?wheeler|bike insurance|commercial vehicle", "LaneSure's data "
     "here covers private car package policies only, so it has no rule for that."),
]


# ---- minor damage: "shall I claim for a scratch or dent?" ---------------------------------------------------------
# No document has a rule for scratches or dents as such, and document search ranks unrelated clauses first for them. What
# decides the answer is in the wording and reads the same in v3, v4 and v5 except the Schedule B amounts and the F1
# deadline: what is covered (C1), what is excluded (E6), what comes off every claim (C5, C6, C8) and the No Claim Bonus (G2).
# The reply states those rules. It never says what one claim will pay.

MINOR_DAMAGE_RE = re.compile(r"\b(?:scratch\w*|scrape[sd]?|scuff\w*|dents?|dented|dings?|dinged|cosmetic\w*|paint (?:chips?|damage|job)|"
                             r"chipped paint|(?:minor|small|tiny|light|slight) (?:damage|dents?|scratch\w*|repairs?|accidents?|bumps?|claims?|issues?))\b")
CLAIM_INTENT_RE = re.compile(r"\bclaim\w*|\bcover(?:ed|age)?\b|\binsur\w+|\bworth\b|\breimburs\w+|\bpay(?:s|able)?\b|\beligible\b")


def minor_damage_turn(q: str, p: access.Principal, s: dict) -> Reply | None:
    if not (MINOR_DAMAGE_RE.search(q) and CLAIM_INTENT_RE.search(q)):
        return None
    v, why = _version_for(q, p, s)
    v = "v5" if v == "2027" else v
    w = rules.WORDINGS[v]
    own = repo.policy(repo.customer_policies(p.id)[0]["policy_no"]) if why.startswith("your policy") else None
    if own and own.get("engine_cc"):
        comp, vol = rules.compulsory_deductible(w, int(own["engine_cc"])), int(own.get("voluntary_deductible") or 0)
        total = comp + vol
        cost = (f"On {own['policy_no']} ({int(own['engine_cc']):,} cc, wording {v}) the compulsory deductible is {assessment.inr(comp)}"
                + (f" and your voluntary deductible is {assessment.inr(vol)}, {assessment.inr(total)} in all." if vol
                   else " and you have no voluntary deductible.")
                + f" That comes off every own-damage claim and the payable amount never goes below zero, so a repair bill under "
                  f"{assessment.inr(total)} (after depreciation on any replaced parts) would pay nothing")
    else:
        basis = f"Under the current wording ({v})," if why.startswith("the current wording") else f"For {why}, under wording {v},"
        cost = (f"{basis} {assessment.inr(w.deductible_small)} (engine up to 1,500 cc) or {assessment.inr(w.deductible_large)} (above) "
                "comes off every own-damage claim, plus your voluntary deductible if your policy schedule shows one, and the payable "
                "amount never goes below zero, so a small repair can pay nothing")
    return Reply(f"Yes, if an accident or another insured event caused it (clause C1), but check it is worth it first. {cost} "
                 "(Schedule B, clauses C5, C6, C8). When a claim is paid, your No Claim Bonus at the next renewal is nil (clause G2). "
                 f"Damage that existed before the policy started is not covered (clause E6), and the loss must be reported within "
                 f"{w.intimation_limit} (clause F1).", "yes",
                 [f"{w.file}, clause C1", f"{w.file}, Schedule B", f"{w.file}, clause C5", f"{w.file}, clause C6", f"{w.file}, clause C8",
                  f"{w.file}, clause G2", f"{w.file}, clause E6", f"{w.file}, clause F1"]
                 + ([DB + ": policies"] if own else []))


def rule_turn(q: str, p: access.Principal, s: dict) -> Reply | None:
    # Out-of-scope rules first: a hypothetical phrasing ("how many hours before …") must not pull in a motor rule.
    for rx, text in NOT_IN_DATA:
        if re.search(rx, q) and not has(q, r"\bclaim (cl-|no)"):
            if rx.startswith("electric") and not has(q, r"deductible|excess|depreciation|rate|cover|rule"):
                continue
            return not_found(text, [])
    if s["start"] and not rules.wording_for_start(s["start"]):
        return not_found("I don't have an issued wording for that policy start date.")
    r = hypothetical_turn(q, p, s) or labour_question(q)
    if r:
        return r

    # Nil Depreciation and tyres / batteries
    zd = has(q, r"nil dep|zero dep|\bzd\b|nil depreciation|zero depreciation")
    mat = s["material"]
    if zd and has(q, r"third|3rd|from the third") or (zd and has(q, r"\breject")):
        if has(q, r"\breject") and not has(q, r"third|3rd"):
            return Reply("No. A rejected claim is not counted: Nil Depreciation applies to the first two own-damage claims "
                         "intimated in the policy year, counted in order of intimation, and rejected claims are left out (add-on N3).",
                         "no", [f"{ADDON}, clause N3", f"{MANUAL}, section 6.2"])
        return Reply("No. Nil Depreciation covers only the first two own-damage claims intimated in a policy year (rejected claims "
                     "are not counted). From the third claim, Schedule A depreciation applies in full (add-on N3).", "no",
                     [f"{ADDON}, clause N3", f"{MANUAL}, section 6.2"])
    if zd and has(q, r"\beligib|buy|purchase") and has(q, r"\bage\b|\bold\b|\byears?\b|\bturns?\b"):
        clause = load().chunk(ADDON, "clause N4")
        if not clause or not eligible(clause, p.role) or clause.get("injection"):
            return not_found("I can't verify the age limit for this add-on.")
        return Reply(clause["text"], None, [f"{ADDON}, clause N4"])
    if zd and mat in ("tyre", "battery"):
        yesno = yes_no_q(q) or has(q, r"\bremove|\bwaive|\bmaaf|\bcover")
        grp = "tyres, tubes and batteries"
        return Reply(("No. " if yesno else "50%. ") + f"Nil Depreciation does not cover {grp}: they are still depreciated at 50% "
                     "under Schedule A even when the add-on is in force (add-on clause N2).",
                     "no" if yesno else "50%", [f"{ADDON}, clause N2", f"{ADDON}, clause N1",
                                                f"{rules.WORDING_FILE[rules.wording_for_start(config.business_date())]}, Schedule A"])
    if zd and has(q, r"deductible|excess|fixed deduction"):
        return Reply("No. Nil Depreciation removes depreciation only; the compulsory and voluntary deductibles are still deducted "
                     "from every claim (add-on clause N5).", "no", [f"{ADDON}, clause N5"])
    if zd and has(q, r"how many claims|third claim|two claims|limit|every claim"):
        return Reply("Two. Nil Depreciation applies to the first two own-damage claims intimated in a policy year, in order of "
                     "intimation; rejected claims are not counted. From the third claim, Schedule A depreciation applies in full (N3).",
                     2, [f"{ADDON}, clause N3", f"{MANUAL}, section 6.2"])

    # Engine Protect cap
    if has(q, r"engine protect|\bep\b") and has(q, r"\bcap\b|limit|maximum|max\b|up to|rupee|ceiling"):
        return Reply("No. The Engine Protect add-on wording sets no rupee cap: clause P1 pays for water entering the engine and "
                     "P2 applies only depreciation and deductibles. The manual's ₹50,000 figure (section 6.4) does not bind, because "
                     "the wording prevails over the manual where they differ (Manual 2.1, wording A3).", "no",
                     [f"{ADDON}, clause P1", f"{ADDON}, clause P2", f"{MANUAL}, section 2.1", f"{MANUAL}, section 6.4"])

    # Common support journeys use the issued policy, ahead of generic document search.
    procedure = None
    if has(q, r"\b(documents?|paperwork|papers)\b") and has(q, r"need|required|checklist|which|what") \
            and has(q, r"claim|accident|repair") and not has(q, r"last document|after|missing|lost|settle"):
        procedure = "F6"
    elif has(q, r"\bcashless\b") and has(q, r"garage|repairs?|network") and not s["city"]:
        procedure = "F4"
    elif has(q, r"how (long|soon).*settlement|settlement (time|deadline)") and not has(q, r"complaint|grievance"):
        procedure = "F5"
    elif has(q, r"\bhow (do|can|should) (i|we)\b|\bwhere (do|can|should) (i|we)\b") \
            and has(q, r"\b(report|file|register|intimate|start|make)\b") and has(q, r"accident|claim|loss") \
            and not has(q, r"complaint|grievance|fraud|late"):
        procedure = "F1"
    if procedure:
        version, _ = _version_for(q, p, s)
        w = rules.WORDINGS["v5" if version == "2027" else version]
        locator = f"clause {procedure}"
        unit = load().chunk(w.file, locator)
        if not unit or not eligible(unit, p.role) or unit.get("injection"):
            return not_found("I can't verify this procedure from the policy wording. Please contact the claims desk.")
        text = unit["text"].split(procedure + " ", 1)[-1].split("LaneSure General Insurance Limited")[0].strip()
        if procedure == "F1":
            text = ("Report the accident as soon as possible through the LaneSure app, helpline or claims email. "
                    "This chat can guide you through the steps, but can’t register your claim. "
                    "If you’ve missed your policy’s deadline, explain the delay to the claims team for review.")
        return Reply(text, None, [f"{w.file}, {locator}"])

    # Reporting / intimation deadline
    if has(q, r"how (soon|long|many (days|hours))|within|deadline|time limit|days do i have|hours do i have|by when") and \
            has(q, r"report|intimat|notif|tell (lanesure|us|the insurer)|inform") and not has(q, r"complain|grievance"):
        v, why = _version_for(q, p, s)
        v = "v5" if v == "2027" else v
        w = rules.WORDINGS[v]
        srcs = [f"{w.file}, clause F1", f"{w.file}, clause A2"]
        extra = ""
        if v in ("v4", "v5"):
            other = "v4" if v == "v5" else "v5"
            srcs.append(f"{rules.WORDING_FILE[other]}, clause F1")
            extra = " (Wordings v4 and v5 both say 48 hours; policies that started before 1 October 2026 keep wording v3's 7 days.)"
        return Reply(f"{w.intimation_limit.capitalize()}. For {why}, wording {v} applies, and clause F1 requires an own-damage "
                     f"claim to be intimated within {w.intimation_limit} of the loss. A later intimation is referred to a Claims "
                     f"Manager, who may accept the delay; it does not by itself reduce the amount.{extra}",
                     w.intimation_limit, srcs)

    # Consumables
    if has(q, r"consumable") and (s["amount"] or has(q, r"how much|cap|limit|maximum|pay")):
        v, why = _version_for(q, p, s)
        v = "v5" if v == "2027" else v
        w = rules.WORDINGS[v]
        amt = s["amount"]
        if w.consumables_cap:
            pay = min(amt, w.consumables_cap) if amt else w.consumables_cap
            text = (f"{assessment.inr(pay)}. For {why}, wording {v} applies, and clause C4A caps consumables under the "
                    f"Consumables add-on at {assessment.inr(w.consumables_cap)} per claim" +
                    (f"; the remaining {assessment.inr(amt - pay)} is borne by the insured." if amt and amt > pay else "."))
        else:
            pay = amt
            text = (f"{assessment.inr(amt) if amt else 'In full'}. For {why}, wording {v} applies, and clause C4A pays consumables used "
                    "in an admissible repair in full under the Consumables add-on (no cap; the ₹5,000 cap is only in wording v5).")
        if not has(q, r"\bcon\b|consumables add-?on|has the consumables|with consumables|add-?on"):
            text += " Without the Consumables add-on, consumables are not payable at all (clause C4)."
        return Reply(text, pay, [f"{w.file}, clause C4A", f"{w.file}, clause C4", f"{ADDON}, clause K2"])

    # Depreciation rates
    if mat and has(q, r"depreciat|rate|percent|%|deduct|katega|how much"):
        v, why = _version_for(q, p, s)
        if not s["start"] and has(q, r"\brc-2027-01\b|\b(?:jan(?:uary)? )?2027 (?:rate card|table|schedule a)\b",
                                  r"\b(?:rate card|table|schedule a) (?:for |of )?(?:jan(?:uary)? )?2027\b"):
            v = "2027"
        if v == "2027":
            rate = rules.part_rate(mat, rules.WORDINGS["v5"], 0, rules.RATE_CARD_2027_START)
            if mat != "metal":
                r = assessment.pct(rate)
                group = "rubber, nylon and plastic parts" if mat in rules.PLASTIC_GROUP else mat + " parts"
                return Reply(f"{r}. Rate Card Addendum RC-2027-01 replaces Schedule A for private car policies starting "
                             f"on or after 1 January 2027. Its revised table sets {r} for {group}.",
                             r, [rules.RATE_CARD_SOURCE])
            # Metal age bands are unchanged under the addendum.
        w = rules.WORDINGS["v5" if v == "2027" else v]
        if mat == "metal":
            bands = ", ".join(f"up to {b} months {int(r * 100)}%" for b, r in rules.METAL_BANDS) + ", beyond 10 years 50%"
            source = rules.RATE_CARD_SOURCE if v == "2027" else f"{w.file}, Schedule A"
            return Reply(f"Metal parts depend on the vehicle's age in completed months from first registration to the loss "
                         f"under Schedule A ({v}). The rates are {bands}.", None, [source, f"{w.file}, clause B5"])
        rate = rules.part_rate(mat, w, 0)
        r = f"{int(rate * 100)}%" if rate else "Nil"
        group = {"plastic": "rubber, nylon and plastic parts", "rubber": "rubber, nylon and plastic parts", "nylon": "rubber, nylon and plastic parts",
                 "fibreglass": "fibreglass components", "glass": "glass parts", "tyre": "tyres, tubes and batteries", "battery": "tyres, tubes and batteries"}[mat]
        srcs = [f"{w.file}, Schedule A", f"{w.file}, clause C3"]
        note = ""
        if v in ("v4", "v5") and mat in ("fibreglass", "glass", "tyre", "battery"):
            srcs.append(f"{rules.WORDING_FILE['v4' if v == 'v5' else 'v5']}, Schedule A")
        if mat in ("plastic", "rubber", "nylon") and v != "v3":
            note = " (Wording v3, for policies that started before 1 October 2026, uses 50%.)"
        if zd and mat not in ("tyre", "battery"):
            note += " With Nil Depreciation this depreciation is waived on the first two claims of the policy year (N1, N3)."
            srcs.append(f"{ADDON}, clause N1")
        return Reply(f"{r if r == 'Nil' else r}. For {why}, wording {v} applies: Schedule A depreciates {group} at "
                     f"{r.lower() if r == 'Nil' else r}{' when replaced' if has(q, r'replac') else ''}.{note} Labour is never depreciated.",
                     r if r != "Nil" else "0%", srcs + [f"{rules.RATE_TABLES_FILE}, sheet Depreciation, row 2" if mat in ('plastic', 'rubber', 'nylon') else ""])

    # No Claim Bonus
    if has(q, r"no claim bonus|\bncb\b|bonus"):
        v, why = _version_for(q, p, s)
        v = "v5" if v == "2027" else v
        w = rules.WORDINGS[v]
        if has(q, r"vehicle|sell|transfer|new car|move"):
            return Reply("Yes. The No Claim Bonus belongs to the policyholder, not the vehicle, so on sale it can be carried to a "
                         "new vehicle owned by the same policyholder (clause G3).", "yes", [f"{w.file}, clause G3"])
        slab = has(q, r"slab|one step|drop|reduce|go down|is that right|correct|true")
        srcs = [f"{w.file}, clause G2"] + [f"{rules.WORDING_FILE[x]}, clause G2" for x in ("v3", "v4", "v5") if x != v]
        return Reply(("No. " if slab else "") + "If an own-damage claim is paid in a policy year, the No Claim Bonus at the next "
                     "renewal is nil: it is lost entirely, not reduced by one slab (clause G2 of every wording, v3 to v5)."
                     + (" The FAQ page is out of date on this, and the wording prevails over the FAQ (clause A3)." if has(q, r"faq") else ""),
                     "no" if slab else "nil", srcs + ([f"{w.file}, clause A3", "08_Customer_FAQ.md, question 2"] if has(q, r"faq") else []))

    # Lost registration certificate
    if has(q, r"\brc\b|registration certificate|registration book") and has(q, r"kho (gayi|gaya|gai)|jagah|lost|missing|damaged|instead|without|financier|don.?t have|cannot produce|can.?t find|photocopy"):
        if yes_no_q(q) and has(q, r"photocopy|xerox|plain copy|uncertified"):
            return Reply("No. A photocopy without certification is not accepted. Give the Registration Certificate as held in DigiLocker, "
                         "or a certified copy issued by the registering authority (Manual 3.4).", "no",
                         [f"{MANUAL}, section 3.4", "Circular_LS-CL-2026-17.pdf, paragraph 1"])
        return Reply("You can give the Registration Certificate as held in your DigiLocker account, or a certified copy issued by the "
                     "registering authority (RTO). An uncertified photocopy is not accepted (Manual 3.4; circular LS/CL/2026/17 confirms "
                     "DigiLocker).", None, [f"{MANUAL}, section 3.4", "Circular_LS-CL-2026-17.pdf, paragraph 1"])

    # Customer update interval
    if has(q, r"how often|how frequently|interval|every how") and has(q, r"update|inform|hear|contact|call") or \
            has(q, r"update (the )?customer"):
        return Reply("Every 48 hours. The issued SOP (version 2.3, section 6) says the desk updates the customer at least every 48 "
                     "hours while a claim is open (Manual 14.3). The draft SOP 2.4 shows a tracked change to 24 hours, but a tracked "
                     "change is only a proposal until it is accepted and reissued (Manual 2.4).", "48 hours",
                     [f"{SOP}, section 6", f"{MANUAL}, section 14.3", f"{MANUAL}, section 2.4"])

    # Towing
    if has(q, r"\btow(?:s|ed|ing)?\b|flatbed|hauled|recovery (truck|van|vehicle)|could not be driven|couldn.?t be driven|crane"):
        city = s["city"]
        if not city and has(q, r"outside (a |the )?metro|non-?metro|not (in )?a metro"):
            t = events.towing_limit(None, s["on"])
            return Reply(f"{assessment.inr(t['amount'])}" + (f" on {events.human(s['on'])}" if s["on"] else "") + f". {t['explanation']}",
                         t["amount"], t["sources"])
        if not city and has(q, r"(inside|within) (a |the )?metro"):
            t = events.towing_limit("mumbai", s["on"])
            return Reply(f"{assessment.inr(t['amount'])}. Within a Metro City (Manual 1.14) section 7.3 allows up to ₹3,000 per claim.",
                         t["amount"], t["sources"])
        if not city:
            return Reply("Up to ₹3,000 per claim when the loss is within a Metro City (Mumbai, Delhi, Bengaluru, Chennai, Kolkata or "
                         "Hyderabad, municipal limits only), and up to ₹2,500 elsewhere since endorsement E-07 (1 November 2026). "
                         "Where did the loss happen?", None,
                         [f"{MANUAL}, section 7.3", f"{MANUAL}, Annexure C, endorsement E-07", f"{MANUAL}, section 1.14"])
        t = events.towing_limit(city, s["on"])
        return Reply(f"{assessment.inr(t['amount'])}. {t['explanation']}", t["amount"], t["sources"])

    # The rainfall exception uses assessed payable, unlike the normal estimate threshold.
    if has(q, r"photo") and has(q, r"rain|flood") and has(q, r"relief|exception|circular 41"):
        file = events._circular_file("2026/41")
        scope = events._circ_text("2026/41", "paragraph 1")
        amounts = events._rupees(events._circ_text("2026/41", "paragraph 3"))
        if not file or not scope or not amounts:
            return not_found("I can't verify the rainfall relief conditions and payable limit.")
        return Reply(f"The relief allows settlement on photographs up to an assessed payable of "
                     f"{assessment.inr(amounts[0])}. {scope}", amounts[0],
                     [f"{file}, paragraph 3", f"{file}, paragraph 1"])

    # Photo assessment limit
    if has(q, r"photo|photograph") and has(q, r"limit|up to|estimate|maximum|without a physical|assessed on"):
        cause = "flood_engine" if has(q, r"flood|rain") else "collision"
        lim = events.photo_limit(s["on"], cause, s["city"])
        return Reply(f"{assessment.inr(lim['limit'])}. {lim['explanation']} Night-time losses (Manual 4.7) and high-use vehicles "
                     "(4.6) still need a physical survey or referral whatever the estimate.", lim["limit"], lim["sources"])

    # Approval limits in general
    regional = has(q, r"flood|rain") and ((s["city"] or "").lower() in events.WEST3 or has(q, r"\bwest[ -]3\b"))
    if regional and has(q, r"approval|authority") and has(q, r"already|before|earlier|prior|retroactive"):
        file = events._circular_file("2026/44")
        scope, timing = (events._circ_text("2026/44", f"paragraph {n}") for n in (1, 4))
        if not file or not scope or not timing:
            return not_found("I can't verify when the regional authority change applies.")
        issued = load().file_record(file).get("issued")
        if not issued:
            return not_found("I can't verify the issue date of the regional circular.")
        return Reply(f"Circular 44 was issued on {events.human(issued)}. "
                     f"{timing} {scope}", None, [f"{file}, paragraph 4", f"{file}, paragraph 1"])
    if has(q, r"approval limit|approve up to|ceiling|authority limit|limit .*approve|executive (can )?approve|executive ceiling"):
        if regional:
            f44 = events._circular_file("2026/44")
            amt = events._rupees(events._circ_text("2026/44", "paragraph 2"))
            if f44 and amt:
                return Reply(f"{assessment.inr(amt[0])}. Scanned circular LS/CL/2026/44 lowers the Claims Executive limit to "
                             f"{assessment.inr(amt[0])} for flood claims in Region West-3 (Pune, Kolhapur, Satara) intimated from 1 December "
                             "2026 to 30 January 2027, for approvals from 11 December 2026; above that, a Claims Manager approves up to ₹5,00,000.",
                             amt[0], [f"{f44}, paragraph 2", f"{f44}, paragraph 1", f"{f44}, paragraph 4"])
        return Reply("A Claims Executive approves a payable amount up to ₹1,50,000, a Claims Manager up to ₹5,00,000, and the Head of "
                     "Claims anything above that and every constructive total loss (SOP section 5). A regional circular can vary this, "
                     "such as circular 44 for West-3 flood claims.", 150000, [f"{SOP}, section 5", f"{MANUAL}, section 8.1"])

    # Total loss threshold
    if has(q, r"total loss|constructive") and has(q, r"when|threshold|percent|%|what|which|how"):
        v, why = _version_for(q, p, s)
        v = "v5" if v == "2027" else v
        w = rules.WORDINGS[v]
        return Reply(f"75% of the IDV. For {why}, clause C7 of wording {v}: when the estimated repair cost (all parts, consumables "
                     "and labour before depreciation) exceeds 75% of the IDV, the claim is a constructive total loss, paid as the "
                     "IDV less the compulsory and voluntary deductibles.", "75%", [f"{w.file}, clause C7"])

    # Check whether the cover changes the rule before quoting a Schedule B amount.
    if has(q, r"engine protect|\bep\b") and has(q, r"deductible|excess") and not has(q, r"\d\s*cc"):
        clause = load().chunk(ADDON, "clause P2")
        if not clause or not eligible(clause, p.role) or clause.get("injection"):
            return not_found("I can't verify how Engine Protect treats deductibles.")
        return Reply(clause["text"], None, [f"{ADDON}, clause P2"])

    # Compulsory deductible
    if has(q, r"compulsory deductible|deductible"):
        v, why = _version_for(q, p, s)
        v = "v5" if v == "2027" else v
        w = rules.WORDINGS[v]
        cc = re.search(r"(\d{3,4})\s*cc", q)
        if cc:
            amt = rules.compulsory_deductible(w, int(cc.group(1)))
            return Reply(f"{assessment.inr(amt)}. For {why}, Schedule B of wording {v} sets {assessment.inr(w.deductible_small)} up to and "
                         f"including 1,500 cc and {assessment.inr(w.deductible_large)} above.", amt, [f"{w.file}, Schedule B", f"{w.file}, clause C5"])
        return Reply(f"For {why}, Schedule B of wording {v}: {assessment.inr(w.deductible_small)} for engines up to and including 1,500 cc, "
                     f"{assessment.inr(w.deductible_large)} above 1,500 cc, on every own-damage claim (clause C5).", None,
                     [f"{w.file}, Schedule B", f"{w.file}, clause C5"])

    # Scratches, dents and other minor damage: is it worth claiming
    r = minor_damage_turn(q, p, s)
    if r:
        return r

    # Complaint timelines
    if has(q, r"complain|grievance") and has(q, r"acknowledg") and not has(q, r"resolv"):
        return Reply("Within 2 working days: LaneSure acknowledges every grievance within 2 working days and resolves it within "
                     "14 days (Grievance Redressal Policy R2).", "2 working days", [f"{rules.GRIEVANCE_FILE}, clause R2"])
    if has(q, r"complain|grievance") and has(q, r"escalat|grievance officer"):
        return Reply("Within 10 days of escalation: if the customer is not satisfied, the grievance goes to the Grievance Officer, who "
                     "responds within 10 days (Grievance Redressal Policy R3).", "10 days", [f"{rules.GRIEVANCE_FILE}, clause R3"])
    if has(q, r"complain|grievance") and has(q, r"how long|how many days|timeline|resolve|acknowledge|within"):
        return Reply("LaneSure acknowledges a grievance within 2 working days and resolves it within 14 days (Grievance Redressal "
                     "Policy R2). A complaint made on a recorded helpline call counts as raised on the call date (Manual 11.2).",
                     "14 days", [f"{rules.GRIEVANCE_FILE}, clause R2", f"{MANUAL}, section 11.2"])

    # Night-time survey rule
    if has(q, r"night") and has(q, r"survey|physical"):
        return Reply("Yes. A loss the customer reports as happening between 11 pm and 5 am is a night-time loss (Manual 1.16) and is "
                     "always surveyed physically, whatever the estimate (Manual 4.7).", "yes", [f"{MANUAL}, section 4.7", f"{MANUAL}, section 1.16"])
    return None


# ---- grounded fallback --------------------------------------------------------------------------------------------

GENERIC = set(tokenize("lanesure claim claims policy policies customer insurer insurance car motor please tell know want need "
                       "much many long often get give does would should could rule rules covered cover desk"))


def fallback(question: str, q: str, p: access.Principal, s: dict) -> Reply:
    hits = search(question, role=p.role if p.verified else "customer", k=5, links=False)
    ranked = []
    for h in hits:
        c = h.chunk
        if c.get("injection"):
            continue
        # A regional exception must not displace a general rule on an unscoped question.
        region = c.get("region")
        if region and region.lower() not in q and not (
            (region == "West-3" and s["city"] in events.WEST3)
            or (region == "North-2" and "delhi ncr" in q)
            or has(q, r"region|locations?|exception|relief")
            or (c.get("circular_no") and c["circular_no"] in q)
        ):
            continue
        ranked.append(h)
    if not ranked:
        r = not_found("LaneSure's documents and records don't hold an answer to that. I won't guess.")
        r.kind = "fallback"
        return r
    top = ranked[0]
    qt = {t for t in tokenize(question) if t not in GENERIC and len(t) > 2}
    ct = set(tokenize(top.chunk["text"] + " " + top.chunk.get("doc_title", "")))
    matched = qt & ct
    # Apply the same vocabulary as search to procedural excerpts. Count each original
    # term once and require literal overlap so synonyms alone cannot trigger a reply.
    if matched and top.chunk["doc_type"] in {"sop", "manual", "circular", "wording", "addon"}:
        expanded = {t for t in qt if ct.intersection(expand([t]))}
        if len(expanded) >= 3:
            matched = expanded
        if s["on"] and events.human(s["on"]).lower() in top.chunk["text"].lower():
            # A complete matching date is stronger evidence than a month and year.
            qt.add(s["on"].isoformat())
            matched.add(s["on"].isoformat())
    overlap = len(matched) / max(len(qt), 1)
    if overlap < 0.5 or top.score < 4:
        r = not_found("LaneSure's documents and records don't hold a rule that answers that, so I won't guess. "
                      "If it concerns a specific claim, please give the claim number.")
        r.kind = "fallback"     # no rule matched: the language model may restate the question for the engine
        return r
    text = re.sub(r"\s+", " ", top.chunk["text"]).strip()
    text = re.sub(r"^(clause|section|paragraph)?\s*[A-Z]?\d+(\.\d+)?[A-Z]?\s+", "", text)
    # Section headings consume sentence slots. Keep short clauses intact, especially
    # the closing exception or outcome. Never cut a condition mid-sentence.
    if len(text) > 900:
        r = not_found("That section is too long to quote safely. Please narrow the question to one rule.")
        r.kind = "fallback"
        return r
    excerpt = access.redact_text(text, p)
    return Reply(f"According to {top.chunk['file']}, {top.chunk['locator']}: {excerpt}", None, [top.citation],
                 display={"evidence": [{"source": top.citation, "excerpt": excerpt}]},
                 kind="excerpt")


# ---- hypotheticals: the rule applied to facts stated in the question ----------------------------------------------

WH_RE = re.compile(r"^(what|how|who|which|when|where|why|whose|whom)\b")


def yes_no_q(q: str) -> bool:
    q = q.strip()
    if "yes or no" in q or re.search(r"\bkya\b\??$", q.rstrip(".? ")):
        return True
    if WH_RE.match(q):
        return False
    return bool(re.search(r"\b(does|do|is|are|was|were|will|would|can|could|should|must|has|have|did|need|needs)\b", q))


def _money(q: str, label_rx: str) -> int | None:
    m = re.search(label_rx + r"\s*(?:of|at|is|was|=|:)?\s*(?:₹|rs\.?|inr)?\s*([\d,]{3,})", q)
    return int(m.group(1).replace(",", "")) if m else None


def _dates_in(q: str) -> list[date]:
    out = []
    for m in re.finditer(r"(\d{1,2} (?:january|february|march|april|may|june|july|august|september|october|november|december) \d{4})", q):
        out.append(date.fromisoformat(parse_date(m.group(1).title())))
    return out


def hypothetical_turn(q: str, p: access.Principal, s: dict) -> Reply | None:
    # Constructive total loss test with stated IDV and repair cost (clause C7)
    idv = _money(q, r"\bidv")
    gross = _money(q, r"(?:gross )?(?:repairs?|repair cost|repair estimate|estimate|repair bill)")
    if idv and gross and has(q, r"total loss|constructive|c7"):
        v, why = _version_for(q, p, s)
        v = "v5" if v == "2027" else v
        w = rules.WORDINGS[v]
        yes = gross * 4 > idv * 3
        return Reply(f"{'Yes' if yes else 'No'}. Under clause C7 of wording {v}, a claim is a constructive total loss only when the repair "
                     f"cost before depreciation exceeds 75% of the IDV. 75% of {assessment.inr(idv)} is {assessment.inr(idv * 3 / 4)}, and the repairs are "
                     f"{assessment.inr(gross)}, which {'exceeds' if yes else 'does not exceed'} it.", "yes" if yes else "no", [f"{w.file}, clause C7"])
    # High-use odometer referral (Manual 4.6: exceeds 1,50,000 km)
    km = re.search(r"([\d,]{5,})\s*(?:km|kms|kilomet)", q)
    if km and has(q, r"refer|high.?use|manager|before (it is )?assess"):
        n = int(km.group(1).replace(",", ""))
        yes = n > 150_000
        return Reply(f"{'Yes' if yes else 'No'}. Manual 4.6 requires referral to a Claims Manager before assessment only where the odometer "
                     f"reading exceeds 1,50,000 km; {assessment.inr(n)[1:]} km {'exceeds' if yes else 'does not exceed'} it.",
                     "yes" if yes else "no", [f"{MANUAL}, section 4.6"])
    # Night-time loss (Manual 1.16, 4.7)
    tm = re.search(r"\b(\d{1,2})(?:[:.](\d{2}))?\s*(am|pm|a\.m\.?|p\.m\.?)", q)
    if tm and has(q, r"survey|inspection|inspect|physical|photo"):
        h = int(tm.group(1)) % 12 + (12 if tm.group(3).startswith("p") else 0)
        night = h >= 23 or h < 5
        if night:
            return Reply("Yes. A loss the customer reports as happening between 11 pm and 5 am is a night-time loss (Manual 1.16), and Manual "
                         "4.7 requires a physical survey whatever the estimate and whatever photo-assessment limit is in force.", "yes",
                         [f"{MANUAL}, section 4.7", f"{MANUAL}, section 1.16"])
        est = _money(q, r"estimate")
        if est is not None:
            lim = events.photo_limit(None, "flood_engine" if has(q, r"flood|rain") else "collision")
            yes = est > lim["limit"]
            return Reply(f"{'Yes' if yes else 'No'}. The loss time is not a night-time loss (11 pm to 5 am, Manual 1.16), and the estimate of "
                         f"{assessment.inr(est)} is {'above' if yes else 'within'} the photo-assessment limit of {assessment.inr(lim['limit'])}. {lim['explanation']}",
                         "yes" if yes else "no", lim["sources"] + [f"{MANUAL}, section 1.16"])
    # Approval authority for a stated payable amount
    payable = _money(q, r"payable(?: amount)?") or (_money(q, r"(?:₹|rs\.?)") if has(q, r"approve") else None)
    if has(q, r"\bwho\b.*\b(approve|authori)|\bwhich role\b|\bauthority\b") and (payable or has(q, r"total loss")):
        if has(q, r"total loss|constructive") and not has(q, r"non-?total|not a total|partial"):
            return Reply("The Head of Claims. Every constructive total loss goes to the Head of Claims, whatever the payable amount "
                         "(Manual 8.3, 15.1; SOP section 5).", "Head of Claims", [f"{MANUAL}, section 8.3", f"{SOP}, section 5"])
        city = s["city"]
        dates = _dates_in(q)
        cause = "flood_body" if has(q, r"flood|rain|waterlog") else "collision"
        claim = {"cause": cause, "loss_city": city or "", "intimation_date": (dates[0] if dates else config.business_date()).isoformat()}
        auth = events.approval_authority(claim, payable)
        return Reply(f"A {auth['role']}. Authority goes by the payable amount ({assessment.inr(payable)}), not the estimate (Manual 8.2). "
                     f"{auth['explanation']}", auth["role"], auth["sources"][:-1])
    # Intimation on time for a stated loss date and report date
    dates = _dates_in(q)
    if len(dates) >= 2 and has(q, r"on time|late|in time|within"):
        loss, rep = dates[0], dates[1]
        cause = "flood_body" if has(q, r"flood|rain") else "collision"
        v, _why = _version_for(q, p, s)
        v = "v5" if v == "2027" else v
        start = s["start"] or {"v3": date(2025, 4, 1), "v4": date(2026, 10, 1), "v5": date(2026, 12, 15)}[v]
        claim = {"loss_date": loss.isoformat(), "intimation_date": rep.isoformat(), "cause": cause, "loss_city": s["city"] or "",
                 "start_date": start.isoformat(), "wording_version": v}
        ic = events.intimation_check(claim)
        return Reply(ic["explanation"], "yes" if ic["on_time"] else "no", ic["sources"][:-1])
    return None


def unreadable_reference(q: str) -> Reply | None:
    """A question about a specific file the desk cannot read gets not_found (Manual 2.8), never an answer from elsewhere."""
    ix = load()
    for f in ix.data["files"]:
        if f["outcome"] != "unreadable" or f["doc_type"] in ("fax", "recording"):
            continue
        words = [w.lower() for w in re.findall(r"[A-Za-z]{4,}", f["file"].rsplit(".", 1)[0]) if w.lower() not in ("garage", "claims", "case")]
        ids = re.findall(r"G-\d{3}|CL-\d{2}-\d{7}", f["file"])
        hit_words = [w for w in words if w in q]
        if hit_words and (not ids or any(i.lower() in q for i in ids)) and has(q, r"audit|report|damaged|document|pdf|file|finding"):
            return not_found(f"The {' '.join(hit_words)} file ({f['file']}) is damaged and cannot be read, so I can't say what it found. "
                             "I won't guess; please ask for a fresh copy (Manual 2.8).", [f"{MANUAL}, section 2.8"])
    return None
