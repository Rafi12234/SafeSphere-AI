"""SS-026 conservative evidence-to-report composer and private PDF versioning.

This deterministic A4 writer uses saved A1/A2/A3 results and verified source
excerpts, not an additional LLM call. No generated legal conclusion or recipient.
"""
from datetime import datetime,timezone
from zoneinfo import ZoneInfo
from hashlib import sha256
from html import escape
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4
import json,os,subprocess
from sqlalchemy import text
from . import evidence
from .ai_results import digest
from .policy_retrieval import search
from .policy_citations import candidate_citations
from .media_storage import PrivateStorage,StorageError,storage_configured

MAX_PDF=8*1024*1024
MAX_MANIFEST=1500000
def plain(value):
    return json.loads(json.dumps(value,default=str,ensure_ascii=False,allow_nan=False))

def compose(db,w,c,case,body,settings):
    case_info=evidence.case_row(db,w,c,case)
    if not case_info or case_info["revision"]!=body["expected_revision"]:
        raise ValueError("Case changed; reload")
    rows,more=evidence.evidence_rows(db,w,c,case,limit=25)
    if more or not rows or any(r["status"]!="available" for r in rows):
        raise ValueError("Complete retained evidence required")
    # New draft must reflect current selected source. Existing report bytes remain historical.
    if any(not r["source_current"] for r in rows):
        raise ValueError("Source changed; capture a new reviewed case")
    group=db.execute(text("""SELECT review_state,review_version FROM ai_incident_groups
        WHERE id=:g AND workspace_id=:w AND connection_id=:c"""),
        {"g":case_info["real_group_id"],"w":w,"c":c}).mappings().one_or_none()
    if not group or group["review_version"]!=case_info["group_review_version"] or group["review_state"] not in ("under_review","confirmed","needs_context","reopened"):
        raise ValueError("Incident review changed; capture a new reviewed case")
    dates=set()
    for r in rows:
        stamp=r["manifest"]["published_at"]
        try:
            dt=datetime.fromisoformat(stamp) if stamp else None
            dates.add(dt.astimezone(ZoneInfo("Asia/Dhaka")).date() if dt and dt.tzinfo else None)
        except ValueError:
            dates.add(None)
    legal={"status":"abstain_no_reviewed_query_or_date","citations":[]}
    if settings.ai_policy_enabled and body["legal_query"].strip() and len(dates)==1 and None not in dates:
        asof=next(iter(dates))
        if asof<=datetime.now(ZoneInfo("Asia/Dhaka")).date():
            found=search(db,body["legal_query"],asof,body["language"],limit=5)
            legal={**candidate_citations(db,found,asof,body["language"]),"retrieval_mode":found["mode"]}
    # No law is asserted for mixed/unknown dates; legal excerpts are not conclusions.
    manifest=plain({"schema":"ss-a4-v1","case_id":str(case),"case_revision":case_info["revision"],
        "title":case_info["title"],"incident_review":dict(group),"language":body["language"],
        "evidence":[{"id":r["id"],"sha256":r["sha256"],"snapshot":r["manifest"]} for r in rows],
        "reviewer_note":body["reviewer_note"],"requested_action":body["requested_action"],"legal":legal,
        "limitations":"Draft for human review only. AI assessments are not legal findings. Stored renditions and hashes do not establish identity, authenticity or admissibility. No recipient or submission is authorized."})
    if len(json.dumps(manifest,ensure_ascii=False).encode())>MAX_MANIFEST:
        raise ValueError("Report content exceeds bound")
    return manifest,min(r["retention_until"] for r in rows)

def _html(manifest,version):
    def p(label,value):
        return "<p><b>"+escape(label)+":</b> "+escape(str(value if value is not None else "Unavailable"))+"</p>"
    out=['<!doctype html><html lang="en"><meta charset="utf-8"><style>',
        '@page {size:A4;margin:18mm; @bottom-center {content:"SafeSphere AI · " counter(page) " / " counter(pages);font-size:9pt}}',
        'body{font-family:"Noto Sans Bengali","Noto Sans",sans-serif;font-size:10.5pt;line-height:1.5;color:#172b36;overflow-wrap:anywhere}',
        'h1{font-size:22pt}h2{font-size:15pt;border-bottom:1px solid #aab8c1}p{white-space:pre-wrap;margin:6pt 0} .quote{border-left:2pt solid #aab8c1;padding-left:8pt} h3{break-after:avoid}',
        '</style><body><h1>SafeSphere AI — Case report</h1>',
        p("Version",version),p("Case",manifest["case_id"]),p("Title",manifest["title"]),
        p("Status","Draft snapshot; human review required"),p("Limitations",manifest["limitations"]),
        "<h2>Original evidence and chronology</h2>"]
    for i,item in enumerate(manifest["evidence"],1):
        s=item["snapshot"];a=s["assessment"]["payload"]
        published=s.get("published_at")
        try: bd=datetime.fromisoformat(published).astimezone(ZoneInfo("Asia/Dhaka")).isoformat() if published else None
        except ValueError: bd=None
        out.extend([f"<h3>Evidence {i}</h3>",p("Evidence ID / manifest SHA-256",str(item["id"])+" / "+item["sha256"]),
            p("Provider comment / post",str(s.get("provider_comment_id"))+" / "+str(s.get("provider_post_id"))),
            p("Source version",s.get("content_version")),p("Provider time (UTC)",published),p("Bangladesh time",bd),
            p("Capture / retention",str(s.get("selected_at"))+" / "+str(s.get("retention_until"))),
            p("Author display name (not verified identity)",s.get("author_display_name")),
            p("Original permalink",s.get("permalink")),p("Source text",s.get("text")),
            p("Stored context",s.get("post_caption")),p("Parent context",s.get("parent_text")),
            p("Retained attachment descriptor",json.dumps(s.get("attachment"),ensure_ascii=False)),
            p("Attachment availability",s.get("attachment_status")),
            p("Separate AI assessment",str(a.get("primary_label"))+" / "+str(a.get("severity"))+" / "+str(a.get("coverage"))),
            p("AI explanation (unverified)",a.get("explanation"))])
    out.extend(["<h2>Legal context — exact passages, not findings</h2>",p("Verification",manifest["legal"]["status"])])
    for item in manifest["legal"]["citations"]:
        source=item["source"]
        out.extend([p("Source",str(source["issuer"])+" — "+str(source["title"])+" — "+str(source["section_label"])),
            p("Official URL",source["canonical_url"]),p("Version / hash",str(source["version_id"])+" / "+source["body_hash"]),
            p("Applicability date",item["applicability_date"]),p("Verified quotation",item["quote"]),p("Limitation",item["limitation"])])
    out.extend(["<h2>Reviewer-supplied notes and requested action</h2>",p("Notes (not independently verified)",manifest["reviewer_note"]),
        p("Requested action (manual review only)",manifest["requested_action"]),p("Delivery","Not submitted."),"</body></html>"])
    return "".join(out)

def render_pdf(manifest,version):
    # All content is escaped; no remote links, images, scripts, or CSS from evidence.
    # OS packaging/renderer isolation must be reviewed before enabling.
    with TemporaryDirectory(prefix="ss-a4-") as temp:
        root=Path(temp);source=root/"report.html";target=root/"report.pdf"
        source.write_text(_html(manifest,version),encoding="utf-8")
        env={"PATH":"/usr/bin:/bin","LANG":"C.UTF-8","HOME":temp}
        try:
            font=subprocess.run(["/usr/bin/fc-match","-f","%{family}","Noto Sans Bengali"],env=env,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=5,check=True)
            if b"Noto Sans Bengali" not in font.stdout: raise ValueError("Bengali font unavailable")
            subprocess.run(["/usr/bin/weasyprint",str(source),str(target)],env=env,cwd=root,
                stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=45,check=True)
            if not target.is_file() or not 0<target.stat().st_size<=MAX_PDF: raise ValueError("PDF size bound")
            data=target.read_bytes()
            if not data.startswith(b"%PDF-") or not data.rstrip().endswith(b"%%EOF"): raise ValueError("Invalid PDF")
            fonts=subprocess.run(["/usr/bin/pdffonts",str(target)],env=env,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=5,check=True).stdout
            if not fonts or b"yes" not in fonts: raise ValueError("Embedded PDF fonts required")
            return data
        except (OSError,subprocess.SubprocessError):
            raise ValueError("PDF renderer unavailable or failed") from None

def storage_key(w,c,case,report,checksum):
    return f"workspaces/{w}/connections/{c}/reports/{case}/{report}/{checksum}.pdf"

def create(db,w,c,case,actor,body,settings):
    if not storage_configured(settings): raise ValueError("Private report storage unavailable")
    evidence.lock_scope(db,w,c)
    params={"w":w,"c":c,"case":case,"req":body["request_id"],"hash":digest(body)}
    prior=db.execute(text("""SELECT id,request_hash,render_state FROM report_versions
        WHERE case_id=:case AND workspace_id=:w AND connection_id=:c AND request_id=:req"""),params).mappings().one_or_none()
    if prior:
        if prior["request_hash"]!=params["hash"]: raise ValueError("Report request reused")
        return {"id":prior["id"],"render_state":prior["render_state"]}
    manifest,expiry=compose(db,w,c,case,body,settings)
    version=db.execute(text("SELECT coalesce(max(version_number),0)+1 FROM report_versions WHERE case_id=:case"),params).scalar_one()
    db.rollback()
    data=render_pdf(manifest,version);checksum=sha256(data).hexdigest();ident=uuid4()
    key=storage_key(w,c,case,ident,checksum)
    evidence.lock_scope(db,w,c)
    latest,latest_expiry=compose(db,w,c,case,body,settings)
    # Citation verification time varies; compare everything else exactly.
    def without_verification_time(m):
        m=plain(m)
        for citation in m["legal"]["citations"]: citation.pop("verified_at",None)
        return m
    if without_verification_time(latest)!=without_verification_time(manifest) or expiry!=latest_expiry:
        raise ValueError("Evidence or legal source changed during render")
    current=db.execute(text("SELECT coalesce(max(version_number),0)+1 FROM report_versions WHERE case_id=:case"),params).scalar_one()
    if current!=version: raise ValueError("Another report version was created; reload")
    db.execute(text("""INSERT INTO report_versions(id,workspace_id,connection_id,case_id,version_number,created_by,request_id,request_hash,
        report_manifest,manifest_sha256,document_storage_key,document_sha256,document_size,retention_until,render_state,status)
        VALUES(:id,:w,:c,:case,:version,:actor,:req,:hash,CAST(:manifest AS jsonb),:mh,:key,:sha,:size,:expiry,'uploading','draft')"""),
        {**params,"id":ident,"version":version,"actor":actor,"manifest":json.dumps(manifest,ensure_ascii=False),
         "mh":digest(manifest),"key":key,"sha":checksum,"size":len(data),"expiry":expiry})
    evidence.audit(db,w,actor,"report_rendered",case,report_id=str(ident),sha256=checksum)
    db.commit()
    try:
        PrivateStorage(settings).put_verified(key,BytesIO(data),checksum,len(data),"application/pdf")
    except StorageError:
        # Durable known descriptor; no automatic retry/overwrite.
        return {"id":ident,"render_state":"uploading"}
    evidence.lock_scope(db,w,c)
    db.execute(text("""UPDATE report_versions SET render_state='ready',status='pending_review'
        WHERE id=:id AND workspace_id=:w AND connection_id=:c AND render_state='uploading'"""),{**params,"id":ident})
    db.execute(text("""UPDATE report_versions SET status='superseded' WHERE case_id=:case AND workspace_id=:w
        AND connection_id=:c AND version_number<:version AND status IN ('draft','pending_review','approved')"""),{**params,"version":version})
    evidence.audit(db,w,actor,"report_stored",case,report_id=str(ident))
    db.commit()
    return {"id":ident,"render_state":"ready"}

def row(db,w,c,case,report):
    return db.execute(text("""SELECT * FROM report_versions WHERE id=:id AND case_id=:case AND workspace_id=:w AND connection_id=:c"""),
        {"id":report,"case":case,"w":w,"c":c}).mappings().one_or_none()

def retained(db,w,c,case,r):
    if r["retention_until"]<=datetime.now(timezone.utc) or digest(r["report_manifest"])!=r["manifest_sha256"]:
        return False
    rows,more=evidence.evidence_rows(db,w,c,case,limit=25)
    expected={(str(x["id"]),x["sha256"]) for x in r["report_manifest"]["evidence"]}
    return not more and expected=={(str(x["id"]),x["sha256"]) for x in rows if x["status"]=="available"}

def read_pdf(settings,w,c,case,r):
    expected=storage_key(w,c,case,r["id"],r["document_sha256"])
    if r["document_storage_key"]!=expected or not 0<r["document_size"]<=MAX_PDF:
        raise ValueError("Report descriptor mismatch")
    stream=PrivateStorage(settings).open_verified(expected,r["document_sha256"],r["document_size"],"application/pdf")
    try: data=stream.read(MAX_PDF+1)
    finally: stream.close()
    if len(data)!=r["document_size"] or sha256(data).hexdigest()!=r["document_sha256"]:
        raise ValueError("PDF integrity mismatch")
    return data
