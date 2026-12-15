"""Portable, static trial PDF and self-addressed Gmail delivery."""
from io import BytesIO
from hashlib import sha256
from html import escape
from email.message import EmailMessage
from email.utils import make_msgid
import re,smtplib,ssl
MAX_PDF=2_000_000
def recipient(settings):
    address=settings.demo_email_address.strip().lower()
    if not re.fullmatch(r"[a-z0-9][a-z0-9._+-]{0,63}@gmail\.com",address):raise ValueError("Set demo Gmail address")
    return address
def mail_ready(settings):
    try:recipient(settings)
    except ValueError:return False
    return bool(re.fullmatch(r"[A-Za-z0-9]{16}",settings.demo_email_app_password.replace(" ","")))

def render(row):
    from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    styles=getSampleStyleSheet();styles["Title"].textColor=colors.HexColor("#193B51")
    story=[];out=BytesIO()
    def add(value,style="BodyText"):
        # Built-in PDF font is portable; preserve unsupported characters as
        # visible Unicode codepoint escapes instead of silently losing text.
        text=str(value).encode("cp1252","backslashreplace").decode("cp1252")
        story.extend([Paragraph(escape(text).replace("\n","<br/>"),styles[style]),Spacer(1,7)])
    add("SafeSphere AI | Synthetic trial report","Title")
    add("HACKATHON DEMONSTRATION ONLY — NOT A REAL COMPLAINT","Heading2")
    add("Four generated fictional samples. No real Facebook identities or comments were submitted to Gemini. Machine findings are not legal conclusions.")
    add("Trial "+str(row["id"])+" | Revision "+str(row["revision"]))
    capture=row.get("capture_summary") or {}
    if capture:
        add("Separate real Page capture (counts only; not analyzed by Gemini)","Heading2")
        add(f"Saved comments: {capture.get('saved',0)} | Pages: {capture.get('pages',0)} | Retrieval coverage: {capture.get('coverage') or 'unknown'}")
        add("Media capture states: "+str(capture.get("media",{})))
    validated=sum(x.get("outcome")=="validated" for x in row["items"])
    add(f"Analysis coverage: {validated}/4 validated responses. Video uses sampled frames; no speech analysis. Human review is required.")
    for i,item in enumerate(row["items"],1):
        add(f"{i}. {item['stage'].upper()} — {item.get('outcome','pending')}","Heading2")
        add("Synthetic input: "+item["text"])
        if item.get("sha"):add("Original SHA-256: "+item["sha"]+" | "+str(item["size"])+" bytes")
        add("Model: "+item.get("model_version","unavailable")+" | API response: "+item.get("response_id","unavailable"))
        result=item.get("result") or {}
        add("Label: "+result.get("primary_label","not classified")+" | Severity: "+result.get("severity","unknown")+" | Coverage: "+result.get("coverage","unknown"))
        add("Assessment: "+result.get("explanation","No validated assessment; do not treat as safe."))
        if result.get("evidence_spans"):add("Text evidence: "+str(result["evidence_spans"]))
        for obs in result.get("observations",[]):add("Frame "+str(obs["frame_index"])+": "+obs["observation"]+" | Visible text: "+obs["visible_text"])
        add("Measured token usage: "+str(item.get("usage",{})))
    add("Human correction / review note","Heading2");add(row.get("review_note") or "No correction submitted.")
    add("Limitations","Heading2");add("Synthetic inputs only. No verified identity, legal finding, or official law-enforcement submission. Delivery, if approved, is to the configured personal test inbox only.")
    def footer(canvas,doc):
        canvas.setFont("Helvetica",8);canvas.drawString(42,28,"SYNTHETIC TRIAL ONLY");canvas.drawRightString(553,28,str(doc.page))
    SimpleDocTemplate(out,pagesize=A4,rightMargin=42,leftMargin=42,topMargin=42,bottomMargin=42).build(story,onFirstPage=footer,onLaterPages=footer)
    data=out.getvalue()
    if not data.startswith(b"%PDF-") or len(data)>MAX_PDF:raise ValueError("Report size")
    return data

def send(settings,address,pdf,sha,message_id,*,smtp_factory=smtplib.SMTP_SSL):
    if not mail_ready(settings) or address!=recipient(settings) or sha256(pdf).hexdigest()!=sha or not pdf.startswith(b"%PDF-") or len(pdf)>MAX_PDF:
        raise ValueError("Exact approved test email required")
    msg=EmailMessage();msg["From"]=address;msg["To"]=address
    msg["Subject"]="[SIMULATION ONLY] SafeSphere AI trial report";msg["Message-ID"]=message_id
    msg.set_content("This is an explicitly approved hackathon test sent to your own inbox. It is not an official cybercrime report.\nPDF SHA-256: "+sha)
    msg.add_attachment(pdf,maintype="application",subtype="pdf",filename="safesphere-synthetic-trial.pdf")
    with smtp_factory("smtp.gmail.com",465,timeout=25,context=ssl.create_default_context()) as client:
        client.login(address,settings.demo_email_app_password.replace(" ",""))
        refused=client.send_message(msg,from_addr=address,to_addrs=[address])
        if refused:raise ValueError("SMTP recipient refused")
