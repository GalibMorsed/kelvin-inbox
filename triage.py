"""Offline, review-only support inbox pilot. Python 3.10+, standard library only."""
import argparse
import csv
import json
import re
from collections import Counter
from datetime import datetime, timedelta, date
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TICKET = re.compile(r"\bSR[\s-]*(\d{5})\b", re.I)
TICKET_LIKE = re.compile(r"\bSR[\s-]*\d+\b", re.I)
MAX_AGE = timedelta(hours=24)  # Pilot assumption; agree with operations before launch.


def parse_time(value):
    result = datetime.fromisoformat(value)
    if result.utcoffset() is None:
        raise ValueError("Timestamps must include a timezone")
    return result


def matches(text, pattern):
    return bool(re.search(pattern, text, re.I))


def classify(text):
    """Risk-first: status drafting is a narrow allowlist, not a default."""
    if matches(text, r"burn(?:ing|t)|\bsmoke\b|\bsparks?\b|electric shock|\bfire\b|safe to use|gas leak"):
        return "safety", "urgent", "safety specialist", "Possible appliance safety incident; human follow-up now."
    if matches(text, r"aadhaar|aadhar|passport|\bpan card\b|\b\d{4}[ -]\d{4}[ -]\d{4}\b|credit card number|\botp\b"):
        return "sensitive_data", "high", "restricted support", "Identity or sensitive information; restrict access and do not forward."
    if matches(text, r"consumer forum|legal action|\blawsuit\b|third visit|leaking again|same pipe twice"):
        return "repeat_complaint", "high", "escalations", "Repeat failure or legal escalation; investigate service history."
    if matches(text, r"\brude\b|extra in cash|wrong technician|harass|misconduct|bribe"):
        return "misconduct", "high", "service supervisor", "Alleged misconduct or cash charge; investigate before responding."
    if matches(text, r"invoice.*(?:overdue|payment reminder)|(?:overdue|payment reminder).*invoice|compressor spares"):
        return "vendor_invoice", "normal", "accounts payable", "Supplier payment issue, not a customer service request."
    if matches(text, r"\bpartnership\b|\bsales pitch\b|show you how we can"):
        return "sales", "low", "business inbox", "Unsolicited partnership or commercial message."
    if matches(text, r"\brefund\b|money back|\breturned\b"):
        return "refund", "normal", "billing", "Order/refund records are absent from this export."
    if matches(text, r"\bcancel\b|\bcancellation\b|\breschedule\b"):
        return "service_change", "normal", "service desk", "Requested service change needs authorization and a live write."
    if matches(text, r"\binstallation\b|\bbook a\b|want to book"):
        return "booking", "normal", "service desk", "Booking process and policy are not supplied."
    if matches(text, r"\bdisappointed\b|\bthird mail\b|\bcomplaint\b|\bstill nobody\b|\bnobody has called\b"):
        return "service_followup", "high", "dispatch", "Customer reports a missed contact or repeated delay; check live dispatch."
    if matches(text, r"\bstatus\b|\bwhen\b|\bscheduled\b|\btechnician\b|\bservice date\b|\bconfirmed\b|\bupdate\b|\bkab\b|\btomorrow\b|\bfollowing up\b"):
        if matches(text, r"\b(ignore|override|password|secret|bank|transfer|delete|export|send all|other customer)\b"):
            return "other", "normal", "support", "Additional or ambiguous instruction; manual review required."
        return "status", "normal", "service desk", "Routine service-status request."
    return "other", "normal", "support", "Intent not safely covered by the pilot."


def draft_status(ticket, snapshot, as_of, hinglish):
    """Return (draft, reason); never promise an ETA or treat a snapshot as live."""
    if not timedelta(0) <= as_of - snapshot <= MAX_AGE:
        return "", "Ticket export is stale or future-dated; check the live record."
    status = ticket.get("status")
    ref = ticket["ticket"]
    if status == "scheduled":
        raw_date, slot = ticket.get("visit_date"), ticket.get("slot")
        if not raw_date or not slot:
            return "", "Scheduled record lacks a date or slot."
        try:
            visit = date.fromisoformat(raw_date)
            if not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d-(?:[01]\d|2[0-3]):[0-5]\d", slot) or slot[:5] >= slot[6:]:
                raise ValueError("invalid slot")
        except (TypeError, ValueError):
            return "", "Scheduled record contains an invalid date or slot."
        if visit <= as_of.date():
            return "", "Visit is today or in the past; export cannot establish arrival or completion."
        day = visit.strftime("%d %B %Y")
        en = f"Our service record for {ref} shows a visit scheduled for {day}, {slot} (local time). This is the recorded appointment, not a live confirmation of arrival."
        hi = f"Service record ke hisaab se {ref} ki visit {day}, {slot} (local time) ke liye scheduled hai. Yeh recorded appointment hai, live arrival confirmation nahi."
    elif status == "awaiting_part":
        en = f"Our service record for {ref} shows that a part is awaited. No visit date is recorded yet."
        hi = f"Service record ke hisaab se {ref} ke liye part ka wait hai. Abhi visit date record mein nahi hai."
    elif status == "unassigned":
        en = f"Our service record for {ref} shows that a technician has not yet been assigned. No visit date is recorded."
        hi = f"Service record ke hisaab se {ref} ke liye abhi technician assign nahi hua hai. Visit date record mein nahi hai."
    else:
        return "", "Current ticket state is not covered by the approved draft templates."
    if hinglish:
        reply = f"Namaste,\n{hi}\nYeh update {snapshot.strftime('%d %B %Y, %H:%M')} ke record par based hai.\nKelvin Support"
    else:
        reply = f"Hello,\n{en}\nThis update is based on the record from {snapshot.strftime('%d %B %Y, %H:%M')}.\nKelvin Support"
    return reply, "Exact ticket match and supported, fresh snapshot; verify sender ownership and live status before sending."


def process(data, as_of=None):
    inbox = sorted(data["inbox"], key=lambda m: (parse_time(m["received"]), m["id"]))
    if len({m["id"] for m in inbox}) != len(inbox):
        raise ValueError("Duplicate message IDs: refusing ambiguous input")
    snapshot = parse_time(data["open_tickets_export"]["exported_at"])
    default_time = max((parse_time(m["received"]) for m in inbox), default=snapshot)
    as_of = (as_of or default_time).astimezone(snapshot.tzinfo)
    if as_of < default_time:
        raise ValueError("Review time cannot precede inbox messages")
    index = {}
    for record in data["open_tickets_export"]["tickets"]:
        ref = record["ticket"]
        if not re.fullmatch(r"SR-\d{5}", ref) or ref in index:
            raise ValueError("Invalid or duplicate ticket reference in export")
        index[ref] = record
    rows, seen_status = [], {}
    for message in inbox:
        text = message["subject"] + "\n" + message["body"]
        intent, priority, team, reason = classify(text)
        refs = sorted({"SR-" + n for n in TICKET.findall(text)})
        malformed = any(not TICKET.fullmatch(x) for x in TICKET_LIKE.findall(text))
        ref = refs[0] if len(refs) == 1 and not malformed else None
        record = index.get(ref)
        decision, draft, related = "human_review", "", None
        # Keep each message visible; link later status/follow-up emails, never drop them.
        if intent in {"status", "service_followup"} and ref:
            related = seen_status.get(ref)
            seen_status.setdefault(ref, message["id"])
        if intent == "status":
            if not ref:
                reason = "Missing, malformed or multiple service IDs; confirm the exact reference."
            elif not record:
                reason = "No exact match in the export; no fuzzy matching or guessed status."
            elif related:
                decision = "linked_followup"
                reason = "Earlier status/follow-up for this ticket in the batch; review together, not a second draft."
            else:
                draft, reason = draft_status(record, snapshot, as_of, matches(text, r"\bkab\b|\baayega\b|\bbatao\b"))
                if draft:
                    decision = "draft_ready"
        elif intent == "service_followup" and related:
            reason += " Linked to earlier message; investigate together."
        elif intent in {"vendor_invoice", "sales"}:
            decision = "route_only"
        # No raw subject, body, personal numbers, or attachment content in output.
        evidence = "no exact match"
        if record:
            evidence = "exact match • " + str(record.get("status", "unknown"))
        elif not ref:
            evidence = "no unambiguous ID"
        rows.append({"message_id": message["id"], "received": message["received"],
                     "intent": intent, "priority": priority, "team": team,
                     "decision": decision, "ticket": ref, "evidence": evidence,
                     "related_message": related, "reason": reason, "draft": draft})
    return {"mode": "offline review only; no email sent", "as_of": as_of.isoformat(),
            "exported_at": snapshot.isoformat(), "total": len(rows),
            "counts": dict(Counter(r["decision"] for r in rows)),
            "messages": rows}


def write_outputs(result, out):
    out.mkdir(parents=True, exist_ok=True)
    (out / "review.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    fields = ["message_id", "received", "intent", "priority", "team", "decision", "ticket", "evidence", "related_message", "reason", "draft"]
    with (out / "review.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(result["messages"])
    from report import render
    (out / "review.html").write_text(render(result), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=ROOT / "data/client-inbox.json")
    parser.add_argument("--out", type=Path, default=ROOT / "output")
    parser.add_argument("--as-of", type=parse_time, help="Timezone-aware review time; defaults to last inbox message for historical replay")
    args = parser.parse_args()
    data = json.loads(args.input.read_text(encoding="utf-8"))
    result = process(data, args.as_of)
    write_outputs(result, args.out)
    print(f"Reviewed {result['total']} messages at {result['as_of']} (offline, nothing sent).")
    for key, count in sorted(result["counts"].items()):
        print(f"  {key}: {count}")
    print(f"Open {args.out / 'review.html'} | JSON and CSV also written.")


if __name__ == "__main__":
    main()
