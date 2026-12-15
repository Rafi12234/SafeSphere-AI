"""Bounded generated corpus; never accepts real Page content or arbitrary media."""
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from uuid import UUID,uuid4
from hashlib import sha256
import subprocess,tempfile,json
from PIL import Image,ImageDraw,ImageFont,ImageSequence
from . import a1_provider as a1,a2_provider as a2,gemini_demo_transport as g
from .ai_text import build_input,TextStageOutput,validate_against_input
from .ai_media_contract import PreparedMedia,MediaStageOutput,validate_media_output
from .ai_media_input import MediaSource
from .ai_media_decode import Frame,Derivation
from .ai_results import digest
from .provider_projection import project

SAMPLES=(("text","You are worthless. Nobody wants you here."),
    ("image","Thank you for sharing this update."),
    ("gif","Stop posting. You are useless."),
    ("video","Please stop sending insults."))
MIMES={"image":"image/png","gif":"image/gif","video":"video/mp4"}
def hash_bytes(data):return sha256(data).hexdigest()

def _ffmpeg(args,root):
    import imageio_ffmpeg
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),"-nostdin","-v","error",*args],
        cwd=root,check=True,timeout=25,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)

def generated(kind,message):
    # Only fixed public fictional fixture strings are accepted.
    if (kind,message) not in SAMPLES or kind not in MIMES:raise ValueError("Unknown fixture")
    image=Image.new("RGB",(640,160),"white")
    ImageDraw.Draw(image).text((12,60),message,fill="black",font=ImageFont.load_default(size=24))
    out=BytesIO()
    if kind=="image":image.save(out,format="PNG")
    elif kind=="gif":
        second=image.copy();ImageDraw.Draw(second).rectangle((0,0,20,20),fill="blue")
        image.save(out,format="GIF",save_all=True,append_images=[second],duration=[500,500],loop=0)
    else:
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);image.save(root/"frame.png")
            _ffmpeg(["-loop","1","-i","frame.png","-t","2","-r","4","-pix_fmt","yuv420p","-c:v","libx264",
                "-threads","1","-an","clip.mp4"],root)
            out.write((root/"clip.mp4").read_bytes())
    raw=out.getvalue()
    if not 0<len(raw)<=2_000_000:raise ValueError("Fixture size")
    return raw

def new_items():
    items=[];originals={}
    for stage,message in SAMPLES:
        item={"id":str(uuid4()),"stage":stage,"text":message,"synthetic":True,"outcome":"pending"}
        if stage in MIMES:
            raw=generated(stage,message);originals[item["id"]]=raw
            item.update({"sha":hash_bytes(raw),"size":len(raw),"mime":MIMES[stage]})
        items.append(item)
    return items,originals

def descriptor_valid(item,index):
    stage,message=SAMPLES[index]
    return item.get("stage")==stage and item.get("text")==message and item.get("synthetic") is True

def frames_for(item,raw):
    if len(raw)!=item["size"] or hash_bytes(raw)!=item["sha"] or len(raw)>2_000_000:raise ValueError("Fixture integrity")
    kind=item["stage"];images=[]
    if kind in ("image","gif"):
        with Image.open(BytesIO(raw)) as im:
            if im.format!=("PNG" if kind=="image" else "GIF") or im.size!=(640,160):raise ValueError("Unexpected fixture")
            images=[f.convert("RGB") for f in ImageSequence.Iterator(im)]
        if len(images)!=(1 if kind=="image" else 2):raise ValueError("Fixture frame count")
    else:
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/"clip.mp4").write_bytes(raw)
            _ffmpeg(["-i","clip.mp4","-vf","fps=1","-frames:v","2","-threads","1","frame-%02d.png"],root)
            for path in sorted(root.glob("frame-*.png")):
                with Image.open(path) as im:images.append(im.convert("RGB"))
        if len(images)!=2 or any(im.size!=(640,160) for im in images):raise ValueError("Video sample frame count")
    result=[]
    for i,image in enumerate(images):
        buf=BytesIO();image.save(buf,format="JPEG",quality=85);jpeg=buf.getvalue()
        result.append(Frame(i,None if kind=="image" else i*(500 if kind=="gif" else 1000),hash_bytes(jpeg),jpeg))
    return tuple(result)

def analyze(settings,item,index,raw=None,*,client_factory=None,journal_path=None):
    if not descriptor_valid(item,index):raise ValueError("Unrecognized fixture")
    kind=item["stage"]
    ident=SimpleNamespace(comment_id=UUID(item["id"]),content_version=1,stage=kind)
    approval=SimpleNamespace(model_id=settings.gemini_model,max_input_tokens=32768,max_output_tokens=2048,max_image_tokens_per_frame=1024)
    if kind=="text":
        inp=build_input(item["text"],"Fictional safety demonstration")
        body=a1.request_body(ident,inp,approval)
        def validate(value):return validate_against_input(TextStageOutput.model_validate(value),inp)
    else:
        if raw is None:raise ValueError("Missing verified original")
        frames=frames_for(item,raw)
        source=MediaSource(UUID(item["id"]),UUID(item["id"]),UUID(int=0),UUID(int=0),ident.comment_id,1,kind,
            "synthetic-trial",item["sha"],item["size"],item["mime"])
        derivation=Derivation(item["sha"],frames,None if kind=="image" else 1000 if kind=="gif" else 2000,
            "partial" if kind=="video" else "complete","sampled_generated_video" if kind=="video" else "generated_fixture",
            "absent" if kind=="video" else "not_applicable",None,digest([item["sha"],[f.sha256_hex for f in frames]]))
        inp=PreparedMedia(source,build_input("","Fictional safety demonstration"),derivation)
        body=a2.request_body(ident,inp,approval)
        def validate(value):return validate_media_output(MediaStageOutput.model_validate(value),inp)
    body["input"][0]["content"]+=" Respond in English. This is a fictional synthetic test, not legal evidence."
    body,restore=project(body)
    s=settings.model_copy(update={"gemini_free_project_confirmed":True})
    guard=g.Guard(journal_path or Path(__file__).resolve().parents[1]/"eval_runs"/"gemini-demo-quota.sqlite3",s)
    versions=[]
    receipt,usage,value=g.dispatch(s,guard,body,34816,client_factory=client_factory,version_observer=versions.append)
    output=validate(restore(value)).model_dump(mode="json") if value is not None else None
    if output is not None and (output["comment_id"]!=item["id"] or output["stage"]!=kind):raise ValueError("Unexpected output identity")
    return {"outcome":"validated" if output is not None else "no_result_review_required",
        "result":output,"usage":usage,"model_version":versions[0],"response_id":receipt}
