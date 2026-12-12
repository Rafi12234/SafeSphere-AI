"""Explicitly budgeted synthetic-only A1 provider evaluation.

Default is a no-network plan. No production data, DB writes, run creation or
model promotion. --execute requires an environment key, a reviewed current
price snapshot and a finite direct-cost cap. No retries or resume after
ambiguous submission: the durable journal is the reconciliation artifact.
"""
import argparse
from datetime import date,datetime,timezone
from decimal import Decimal,localcontext
import json
import os
from pathlib import Path
import re
from types import SimpleNamespace
from uuid import uuid4,UUID
from app.a1_provider import (ApprovedConfig,PROMPT_KEY,POLICY_KEY,EXTRACTOR_KEY,
    key_configured,request_body,send_request,decode_usage,decode_output)
from app.ai_costs import amount,quantities,calculate,canonical
from app.ai_text import build_input
from .a1_evaluation import corpus_hash,evaluate,validate_corpus
from .a1_seed_corpus import corpus

ADAPTER_VERSION="ss016-responses-online-v1"

def reviewed_config(document):
    required={"model_id","revision","price_source","price_verified_on","rates",
              "max_input_tokens","max_output_tokens","max_direct_usd"}
    if not isinstance(document,dict) or set(document)!=required:
        raise ValueError("Complete evaluation configuration required")
    for name in ("model_id","revision"):
        value=document[name]
        if not isinstance(value,str) or not re.fullmatch(r"[A-Za-z0-9._:-]{1,200}",value) or value.upper().startswith(("YOUR","REPLACE","PLACEHOLDER")):
            raise ValueError("Explicit reviewed model ID and revision required")
    source=document["price_source"]
    if not isinstance(source,str) or not source.startswith("https://") or len(source)>512:
        raise ValueError("Verified HTTPS price source required")
    verified=date.fromisoformat(document["price_verified_on"])
    if not 0<=(datetime.now(timezone.utc).date()-verified).days<=30:
        raise ValueError("Price must be reviewed within the last 30 days")
    rates=quantities(document["rates"])
    if set(rates)!={"input_tokens","cached_input_tokens","output_tokens"} or rates["cached_input_tokens"]>rates["input_tokens"]:
        raise ValueError("Non-overlapping standard token rates required")
    if not rates["input_tokens"] or not rates["output_tokens"]:
        raise ValueError("Explicit positive paid model rates required")
    inp,out=document["max_input_tokens"],document["max_output_tokens"]
    if type(inp) is not int or type(out) is not int or not 4096<=inp<=131072 or not 256<=out<=4096:
        raise ValueError("Reviewed token bounds required")
    cap=amount(document["max_direct_usd"])
    if not 0<cap<=Decimal("100"):
        raise ValueError("Evaluation direct spend cap must be positive and <= 100 USD")
    approval=ApprovedConfig(document["model_id"],None,inp,out,None,None)
    max_units={"input_tokens":inp,"cached_input_tokens":0,"output_tokens":out}
    worst,_,_=calculate(canonical(rates),max_units,False)
    return approval,canonical(rates),cap,worst

def _sum(a,b):
    with localcontext() as ctx:
        ctx.prec=80
        return a+b

def plan(document,rows,split):
    validate_corpus(rows)
    if split not in ("dev","test"):
        raise ValueError("Invalid split")
    approval,rates,cap,worst=reviewed_config(document)
    selected=[r for r in rows if r["split"]==split]
    if not selected:
        raise ValueError("Empty split")
    # No input truncation, silent omissions or calls for another split.
    for row in selected:
        identity=SimpleNamespace(comment_id=UUID(row["id"]),content_version=1)
        prepared=build_input(row["text"],row.get("caption"),parent_expected="missing_context" in row["tags"])
        request_body(identity,prepared,approval)
    with localcontext() as ctx:
        ctx.prec=80
        maximum=worst*len(selected)
    return {"model_id":approval.model_id,"split":split,"count":len(selected),
        "corpus_hash":corpus_hash(rows),"max_direct_usd_per_request":str(worst),
        "maximum_direct_usd":str(maximum),"approved_cap_usd":str(cap),"all_items_within_cap":maximum<=cap,
        "network_used":False,"promotion_eligible":False}

def _append(file,record):
    file.write(json.dumps(record,ensure_ascii=False,allow_nan=False,separators=(",",":"))+"\n")
    file.flush()
    os.fsync(file.fileno())

def _write_new(path,data):
    with path.open("x",encoding="utf-8") as file:
        file.write(json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False)+"\n")
        file.flush();os.fsync(file.fileno())

def execute(document,settings,directory,*,split="dev",client_factory=None,review_bundle=None):
    # Corpus is the fixed authored seed only. Never read arbitrary comment
    # files, provider data, or a database in this paid diagnostic.
    from .reviewed_evaluation import load_bundle
    rows=corpus() if review_bundle is None else load_bundle(review_bundle)
    preview=plan(document,rows,split)
    approval,rates,cap,worst=reviewed_config(document)
    if not key_configured(settings):
        raise ValueError("Server-side OpenAI API key is missing or invalid")
    if not preview["all_items_within_cap"]:
        raise ValueError("Worst-case cost for the complete split exceeds explicit cap")
    directory=Path(directory)
    # Never resume or overwrite a run, including an interrupted one.
    directory.mkdir(mode=0o700,parents=False,exist_ok=False)
    _write_new(directory/"plan.json",{"plan":preview,"reviewed_configuration":document,
        "prompt_key":PROMPT_KEY,"policy_key":POLICY_KEY,"extractor_key":EXTRACTOR_KEY})
    predictions=[]
    spent=Decimal(0)
    status="completed"
    ambiguous_reserved=Decimal(0)
    seen=set()
    with (directory/"journal.jsonl").open("x",encoding="utf-8") as journal:
        for row in rows:
            if row["split"]!=split:
                continue
            if _sum(spent,worst)>cap:
                status="budget_blocked"
                break
            ident=SimpleNamespace(comment_id=UUID(row["id"]),content_version=1)
            prepared=build_input(row["text"],row.get("caption"),parent_expected="missing_context" in row["tags"])
            body=request_body(ident,prepared,approval)
            call=uuid4()
            _append(journal,{"event":"dispatch","call":str(call),"id":row["id"],"reserved_direct_usd":str(worst)})
            try:
                import time
                started=time.monotonic()
                response=send_request(settings,body,call,client_factory=client_factory)
                latency=(time.monotonic()-started)*1000
                request_id,units=decode_usage(response,approval)
                if request_id in seen:
                    raise ValueError("Duplicate provider request")
                seen.add(request_id)
                direct,_,_=calculate(rates,units,False)
            except Exception:
                ambiguous_reserved=worst
                status="ambiguous"
                _append(journal,{"event":"ambiguous","call":str(call),"id":row["id"],"reserved_direct_usd":str(worst)})
                break
            spent=_sum(spent,direct)
            _append(journal,{"event":"usage","call":str(call),"id":row["id"],
                "provider_request_id":request_id,"units":units,"direct_usd":str(direct)})
            try:
                output=decode_output(response,ident,prepared)
            except (ValueError,TypeError,KeyError,AttributeError):
                _append(journal,{"event":"invalid_output","call":str(call),"id":row["id"]})
            else:
                item={"id":row["id"],"output":output,"latency_ms":latency}
                _append(journal,{"event":"prediction","call":str(call),"prediction":item})
                predictions.append(item)
            if spent>cap or direct>worst:
                status="usage_exceeded_estimate"
                break
    document_out={"corpus_hash":preview["corpus_hash"],"provenance":{
        "kind":"approved_provider_eval","candidate":approval.model_id,"revision":document["revision"],
        "prompt_key":PROMPT_KEY,"policy_key":POLICY_KEY,"adapter_version":ADAPTER_VERSION},
        "predictions":predictions}
    report=evaluate(rows,document_out,split=split)
    report["execution"]={"status":status,"direct_usd":str(spent),
        "ambiguous_reserved_direct_usd":str(ambiguous_reserved),"cap_usd":str(cap),
        "journal":"journal.jsonl"}
    _write_new(directory/"predictions.json",document_out)
    _write_new(directory/"report.json",report)
    return report

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config",type=Path,required=True)
    parser.add_argument("--split",choices=("dev","test"),default="dev")
    parser.add_argument("--execute",action="store_true",help="Explicitly authorize paid synthetic evaluation")
    parser.add_argument("--run-name",help="New unique run name under ignored eval_runs/")
    parser.add_argument("--review-bundle",type=Path)
    args=parser.parse_args()
    try:
        document=json.loads(args.config.read_text(encoding="utf-8"))
        from .reviewed_evaluation import load_bundle
        bundle=json.loads(args.review_bundle.read_text(encoding="utf-8")) if args.review_bundle else None
        preview=plan(document,corpus() if bundle is None else load_bundle(bundle),args.split)
        if not args.execute:
            print(json.dumps(preview,indent=2));return
        if not args.run_name or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}",args.run_name):
            raise ValueError("Unique --run-name required")
        from app.config import get_settings
        root=Path(__file__).resolve().parent.parent/"eval_runs"
        root.mkdir(mode=0o700,exist_ok=True)
        if root.is_symlink():
            raise ValueError("Invalid run directory")
        result=execute(document,get_settings(),root/args.run_name,split=args.split,review_bundle=bundle)
        print(json.dumps(result["execution"],indent=2))
        if result["execution"]["status"]!="completed":
            raise SystemExit(2)
    except (ValueError,OSError,RuntimeError):
        raise SystemExit("Evaluation configuration/run unavailable. Verify reviewed config, key, cap and new run name; inspect any existing journal.") from None

if __name__=="__main__":
    main()
