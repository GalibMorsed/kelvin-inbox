"""Generate a self-contained, read-only review queue (no server or network)."""
from html import escape

LABELS = {"draft_ready": "Draft ready", "human_review": "Human review",
          "linked_followup": "Linked follow-up", "route_only": "Route only"}


def render(result):
    def esc(value):
        return escape(str(value if value is not None else "—"), quote=True)

    rows = []
    for r in result["messages"]:
        d = r["decision"]
        priority = r["priority"]
        draft = ("<details><summary>Read draft</summary><p class='draft'>" + esc(r["draft"]) + "</p></details>") if r["draft"] else "<span class='muted'>No draft</span>"
        link = f"<small>Linked to {esc(r['related_message'])}</small>" if r["related_message"] else ""
        rows.append(f"""<tr data-decision="{esc(d)}" data-priority="{esc(priority)}">
        <td><strong>{esc(r['message_id'])}</strong><small>{esc(r['received'][11:16])}</small></td>
        <td><span class="priority {esc(priority)}">{esc(priority.title())}</span><small>{esc(r['intent'].replace('_', ' ').title())}</small></td>
        <td><span class="pill {esc(d)}">{esc(LABELS[d])}</span><small>{esc(r['team'].title())}</small></td>
        <td>{esc(r['ticket'])}<small>{esc(r['evidence'])}</small>{link}</td>
        <td>{esc(r['reason'])}</td><td>{draft}</td></tr>""")
    count_cards = "".join(f'<button class="filter" data-filter="{key}" aria-pressed="false"><span>{esc(label)}</span><b>{result["counts"].get(key, 0)}</b></button>' for key, label in LABELS.items())
    return """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Kelvin | Inbox review</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f4f6fa;color:#19243a;font:14px/1.5 system-ui,sans-serif}
main{max-width:1360px;margin:auto;padding:32px 24px}header{display:flex;align-items:center;justify-content:space-between;gap:16px}
.brand{font-weight:750;letter-spacing:-.5px;font-size:20px;color:#233b6e}.tag{font-size:12px;border:1px solid #b9c8e8;color:#233b6e;padding:5px 10px;border-radius:20px;background:#eaf0fb}
h1{font-size:32px;letter-spacing:-1px;line-height:1.1;margin:30px 0 8px}p{margin:8px 0}.muted,small{color:#58647a}small{display:block;margin-top:4px;font-size:12px;overflow-wrap:anywhere}
.notice{margin:20px 0;padding:14px 16px;background:#fff8e8;border:1px solid #ead7aa;border-radius:9px;color:#694701}
.cards{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:12px;margin:24px 0}button{font:inherit;cursor:pointer}.filter{text-align:left;border:1px solid #dce2eb;border-radius:12px;background:white;padding:16px;color:#233b6e;min-width:0}
.filter span{display:block;color:#536179;font-size:12px;font-weight:600}.filter b{font-size:28px}.filter[aria-pressed=true]{border:2px solid #305ac7;padding:15px;background:#edf3ff}
.toolbar{display:flex;justify-content:space-between;align-items:center;gap:12px;margin:20px 0 10px}.toolbar label{font-weight:600}
select{font:inherit;padding:8px 10px;background:#fff;border:1px solid #ccd5e4;border-radius:7px}
.table-wrap{overflow-x:auto;background:white;border:1px solid #dce2eb;border-radius:12px}table{border-collapse:collapse;width:100%;min-width:950px;text-align:left}
th{font-size:12px;color:#52617a;background:#f9fafc;padding:12px 14px;white-space:nowrap}td{vertical-align:top;padding:14px;border-top:1px solid #e8ecf3;overflow-wrap:anywhere}
td:nth-child(5){min-width:225px;max-width:340px}td:last-child{min-width:150px;max-width:300px}
.pill,.priority{display:inline-block;border-radius:6px;padding:3px 7px;font-size:12px;font-weight:650;white-space:nowrap}
.urgent{background:#ffe1e1;color:#992525}.high,.human_review{background:#fff0d5;color:#82520b}.normal,.route_only{background:#e9eef5;color:#40536b}.low,.linked_followup{background:#e9e7fb;color:#4b468b}.draft_ready{background:#dcf4e7;color:#13663b}
summary{cursor:pointer;color:#2457b3;font-weight:650}.draft{white-space:pre-wrap;line-height:1.55;background:#f5f8fc;padding:10px;border-radius:8px}footer{padding:18px 0;color:#58647a;font-size:12px}
@media(max-width:700px){main{padding:20px 12px}.cards{grid-template-columns:repeat(2,minmax(0,1fr))}h1{font-size:27px}.toolbar{flex-wrap:wrap}}
</style></head><body><main>
<header><div class="brand">Kelvin / Support operations</div><span class="tag">REVIEW ONLY</span></header>
<h1>Inbox review</h1><p class="muted">Historical batch · Review time: """ + esc(result["as_of"]) + """ · Ticket export: """ + esc(result["exported_at"]) + """</p>
<div class="notice"><strong>Nothing has been sent.</strong> Drafts require an agent to verify customer ownership, check the live ticket, and edit or approve the response in the support system.</div>
<div class="cards"><button class="filter" data-filter="all" aria-pressed="true"><span>All messages</span><b>""" + str(result["total"]) + """</b></button>""" + count_cards + """</div>
<div class="toolbar"><div id="shown" aria-live="polite">Showing """ + str(result["total"]) + """ messages</div><label>Priority <select id="priority"><option value="all">All priorities</option><option>urgent</option><option>high</option><option>normal</option><option>low</option></select></label></div>
<div class="table-wrap"><table><thead><tr><th>Message</th><th>Priority / intent</th><th>Decision / owner</th><th>Ticket evidence</th><th>Reason / next step</th><th>Draft reply</th></tr></thead><tbody>""" + "".join(rows) + """</tbody></table></div>
<footer>Read-only review report. Open the source inbox in an authorized system for customer context. The CSV and JSON contain the same decisions; raw message bodies and personal numbers are excluded.</footer>
</main><script>
let filter='all';const buttons=[...document.querySelectorAll('.filter')],priority=document.querySelector('#priority');
function update(){let count=0;for(const row of document.querySelectorAll('tbody tr')){row.hidden=!( (filter==='all'||row.dataset.decision===filter) && (priority.value==='all'||row.dataset.priority===priority.value));if(!row.hidden)count++;}document.querySelector('#shown').textContent='Showing '+count+' messages';}
for(const button of buttons)button.addEventListener('click',()=>{filter=button.dataset.filter;for(const b of buttons)b.setAttribute('aria-pressed',String(b===button));update();});priority.addEventListener('change',update);
</script></body></html>"""
