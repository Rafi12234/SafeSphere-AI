"use client";
import {useState} from "react";
import {useQuery,useMutation,useQueryClient} from "@tanstack/react-query";
import {apiClient} from "@/lib/api/client";
import {Button} from "@/components/ui/button";
import {canRequestReport} from "./evidenceCaseState";

type CaseRow={id:string;title:string;status:string;revision:number;created_at:string};
type Snapshot={id:string;sha256:string;status:string;source_current:boolean;retention_until:string;manifest?:{
 text:string|null;author_display_name:string|null;published_at:string|null;permalink:string|null;post_caption:string|null;
 parent_text:string|null;content_version:number;attachment_status:string;attachment?:{sha256:string;mime:string;bytes:number}|null;
 assessment?:{payload:{primary_label:string;severity:string;coverage:string;explanation:string}}}};
type CaseDetail={case:CaseRow;items:Snapshot[];next_after:string|null};
type Version={id:string;version_number:number;status:string;document_sha256:string;manifest_hash:string;created_at:string;retention_until:string};
type Job={id:string;status:string;mode:string;error_code:string|null;report_id:string};
type Versions={versions:Version[];jobs:Job[];next_before:number|null};
type Report={id:string;version_number:number;status:string;sha256:string;manifest_hash:string;manifest:{
 title:string;mode:string;as_of:string;policy_status:string;review_note:string;requested_action:string;focus:string[];
 evidence:Snapshot[];citations:{quote:string;source:{title:string;issuer:string;canonical_url:string;section_label:string;version_id:string}}[]}};
function SnapshotView({item}:{item:Snapshot}){
 const m=item.manifest;
 return <div className="space-y-1 text-sm">
 <p className="text-xs text-muted-foreground">{item.status.replaceAll("_"," ")} · {item.source_current?"Source version current at read":"Historical / changed source"} · Retained until {new Date(item.retention_until).toLocaleString()}</p>
 <p className="text-xs break-all">Snapshot SHA-256: {item.sha256}</p>
 {m&&<><p className="whitespace-pre-wrap break-words">{m.text}</p><p className="text-xs">Display name (not verified identity): {m.author_display_name??"Unavailable"} · Version {m.content_version}</p>
 <p className="text-xs">Published: {m.published_at?new Date(m.published_at).toLocaleString("en-BD",{timeZone:"Asia/Dhaka"}):"Unavailable"}</p>
 {m.permalink&&<a href={m.permalink} target="_blank" rel="noreferrer" className="text-xs underline">Original Facebook link</a>}
 {m.post_caption&&<p className="text-xs whitespace-pre-wrap">Post context: {m.post_caption}</p>}
 {m.parent_text&&<p className="text-xs whitespace-pre-wrap">Parent context: {m.parent_text}</p>}
 <p className="text-xs">Attachment: {m.attachment_status}</p>
 {m.attachment&&<p className="text-xs break-all">Retained rendition: {m.attachment.mime} · {m.attachment.bytes} bytes · {m.attachment.sha256}</p>}
 {m.assessment&&<p className="text-xs border-l pl-2">Separate AI assessment: {m.assessment.payload.primary_label} · {m.assessment.payload.severity} · {m.assessment.payload.coverage} — {m.assessment.payload.explanation}</p>}</>}
 </div>;
}
function ReportPreview({caseId,id}:{caseId:string;id:string}){
 const q=useQuery({queryKey:["evidence","report",caseId,id],queryFn:()=>apiClient<Report>("/evidence-cases/"+caseId+"/reports/"+id),gcTime:0,retry:false});
 if(q.isLoading)return <p className="text-sm">Loading report…</p>;
 if(q.error)return <p role="alert" className="text-sm text-destructive">{q.error.message}</p>;
 if(!q.data)return null;
 const r=q.data,m=r.manifest;
 return <section className="border rounded p-3 space-y-2 min-w-0">
 <h4 className="font-semibold">Version {r.version_number} · {r.status.replaceAll("_"," ")}</h4>
 <p className="text-xs break-all">PDF SHA-256: {r.sha256}</p><p className="text-xs break-all">Manifest: {r.manifest_hash}</p>
 <p className="text-xs">Draft for human review. No complaint submitted.</p>
 <a className="underline text-sm" href={"/api/evidence-cases/"+caseId+"/reports/"+id+"/pdf"}>Download exact PDF</a>
 <p className="text-sm whitespace-pre-wrap">Reviewer note: {m.review_note}</p><p className="text-sm whitespace-pre-wrap">Requested action: {m.requested_action}</p>
 <p className="text-xs">Preparation: {m.mode} · Review focus: {m.focus.join(", ")}</p>
 {m.evidence.map(i=><div key={i.id} className="border-t pt-2"><SnapshotView item={i}/></div>)}
 <h5 className="font-medium text-sm">Legal passages — not legal conclusions</h5>
 <p className="text-xs">{m.as_of} · {m.policy_status.replaceAll("_"," ")}</p>
 {m.citations.map((c,i)=><div key={i} className="text-xs border-l pl-2 space-y-1"><p>{c.source.issuer} · {c.source.title} · {c.source.section_label}</p><p className="whitespace-pre-wrap">{c.quote}</p><p className="break-all">{c.source.canonical_url}</p><p>Version: {c.source.version_id}</p></div>)}
 </section>;
}
function CaseDetailView({caseId,role}:{caseId:string;role?:string}){
 const qc=useQueryClient();const [ids,setIds]=useState<string[]>([]);
 const [asOf,setAsOf]=useState("");const [language,setLanguage]=useState("bn");const [query,setQuery]=useState("");
 const [note,setNote]=useState("");const [action,setAction]=useState("");const [mode,setMode]=useState("local");const [cap,setCap]=useState("");
 const [requestId,setRequestId]=useState(()=>crypto.randomUUID());
 const [before,setBefore]=useState<number|null>(null);const [previous,setPrevious]=useState<(number|null)[]>([]);
 const [selected,setSelected]=useState<string[]>([]);
 const detail=useQuery({queryKey:["evidence","case",caseId],queryFn:()=>apiClient<CaseDetail>("/evidence-cases/"+caseId),gcTime:0,retry:false});
 const versions=useQuery({queryKey:["evidence","versions",caseId,before],queryFn:()=>apiClient<Versions>("/evidence-cases/"+caseId+"/reports"+(before?"?before="+before:"")),gcTime:0,retry:false,
 refetchInterval:q=>q.state.data?.jobs.some(j=>["pending","submitted","rendering"].includes(j.status))?3000:false});
 const create=useMutation({mutationFn:()=>apiClient<{job_id:string}>("/evidence-cases/"+caseId+"/reports",{method:"POST",body:JSON.stringify({request_id:requestId,expected_revision:detail.data?.case.revision,evidence_ids:ids,as_of:asOf,language,query,review_note:note,requested_action:action,mode,max_charge_usd:mode==="ai"?cap:"0"})}),
 onSuccess:()=>{setRequestId(crypto.randomUUID());void qc.invalidateQueries({queryKey:["evidence","versions",caseId]});}});
 const active=versions.data?.jobs.some(j=>["pending","submitted","rendering","ambiguous"].includes(j.status));
 return <div className="space-y-4 border rounded p-3">
 {detail.isLoading&&<p>Loading retained evidence…</p>}{detail.error&&<p role="alert">{detail.error.message}</p>}
 {detail.data&&<><h3 className="font-semibold">{detail.data.case.title}</h3>
 <p className="text-xs">Select up to ten retained evidence snapshots for a report. Historical sources remain labeled.</p>
 {detail.data.items.map(i=><div key={i.id} className="border-t pt-2">
 <label className="flex gap-2 items-center text-xs"><input type="checkbox" checked={ids.includes(i.id)} disabled={i.status!=="available"||(!ids.includes(i.id)&&ids.length>=10)} onChange={e=>setIds(old=>e.target.checked?[...old,i.id]:old.filter(x=>x!==i.id))}/>Include in report</label>
 <SnapshotView item={i}/></div>)}
 {(role==="owner"||role==="admin")&&<form className="space-y-2 border-t pt-3" onSubmit={e=>{e.preventDefault();if(canRequestReport(role,ids.length,asOf,note,action,mode,cap)&&!active)create.mutate();}}>
 <h4 className="font-medium">Prepare report</h4>
 <label className="block text-sm">Legal applicability date <input type="date" value={asOf} onChange={e=>setAsOf(e.target.value)} required className="border rounded bg-background p-1"/></label>
 <label className="block text-sm">Source language <select value={language} onChange={e=>setLanguage(e.target.value)} className="border rounded bg-background p-1"><option value="bn">Bangla</option><option value="en">English</option></select></label>
 <label className="block text-sm">Legal search terms (optional; no private identifiers)<input value={query} maxLength={300} onChange={e=>setQuery(e.target.value)} className="w-full border rounded bg-background p-1"/></label>
 <label className="block text-sm">Reviewer note<textarea value={note} maxLength={2000} onChange={e=>setNote(e.target.value)} required className="w-full border rounded bg-background p-2"/></label>
 <label className="block text-sm">Requested action (manual review)<textarea value={action} maxLength={1000} onChange={e=>setAction(e.target.value)} required className="w-full border rounded bg-background p-2"/></label>
 <label className="block text-sm">Preparation <select value={mode} onChange={e=>setMode(e.target.value)} className="border rounded bg-background p-1"><option value="local">Local evidence-grounded draft</option><option value="ai">Approved AI-assisted draft</option></select></label>
 {mode==="ai"&&<label className="block text-sm">Maximum approved charge (USD)<input value={cap} inputMode="decimal" onChange={e=>setCap(e.target.value)} className="border rounded bg-background p-1" required/></label>}
 <p className="text-xs text-muted-foreground">No automatic legal determination or external delivery. AI mode requires reviewed model, transfer and budget approval.</p>
 <Button size="sm" disabled={!!active||create.isPending||!canRequestReport(role,ids.length,asOf,note,action,mode,cap)}>Prepare draft ({ids.length} selected)</Button>
 {create.error&&<p role="alert" className="text-sm text-destructive">{create.error.message}</p>}
 {create.isSuccess&&<p className="text-xs">Report job recorded. See status below.</p>}
 </form>}</>}
 <div className="flex justify-between items-center"><h4 className="font-semibold">Report jobs and versions</h4><Button size="sm" variant="outline" onClick={()=>void versions.refetch()}>Refresh</Button></div>
 {versions.error&&<p role="alert">{versions.error.message}</p>}
 {versions.data?.jobs.map(j=><p key={j.id} className="text-xs">{j.mode} · {j.status}{j.error_code?" · "+j.error_code.replaceAll("_"," "):""}</p>)}
 {versions.data?.versions.map(v=><label key={v.id} className="block text-sm"><input type="checkbox" checked={selected.includes(v.id)} disabled={!selected.includes(v.id)&&selected.length>=2} onChange={e=>setSelected(old=>e.target.checked?[...old,v.id]:old.filter(x=>x!==v.id))}/> Version {v.version_number} · {v.status.replaceAll("_"," ")} · {new Date(v.created_at).toLocaleString()}</label>)}
 <p className="text-xs">Select up to two report versions to compare their exact saved manifests.</p>
 <div className="grid gap-3 lg:grid-cols-2">{selected.map(id=><ReportPreview key={id} id={id} caseId={caseId}/>)}</div>
 <div className="flex gap-2"><Button size="sm" variant="outline" disabled={!previous.length} onClick={()=>{setBefore(previous[previous.length-1]??null);setPrevious(previous.slice(0,-1));setSelected([]);}}>Previous</Button><Button size="sm" variant="outline" disabled={!versions.data?.next_before} onClick={()=>{setPrevious([...previous,before]);setBefore(versions.data?.next_before??null);setSelected([]);}}>Next</Button></div>
 </div>;
}
export function EvidenceCasesPanel({pageId,role}:{pageId:string;role?:string}){
 const [after,setAfter]=useState<string|null>(null);const [previous,setPrevious]=useState<(string|null)[]>([]);const [selected,setSelected]=useState<string|null>(null);
 const q=useQuery({queryKey:["evidence","cases",pageId,after],queryFn:()=>apiClient<{cases:CaseRow[];next_after:string|null}>("/evidence-cases"+(after?"?after="+encodeURIComponent(after):"")),gcTime:0,retry:false});
 return <section className="border-t pt-4 space-y-3"><h2 className="font-semibold text-lg">Evidence cases and reports</h2>
 {q.isLoading&&<p>Loading cases…</p>}{q.error&&<p role="alert" className="text-sm">{q.error.message}</p>}
 {q.data&&!q.data.cases.length&&<p className="text-sm text-muted-foreground">Select reviewed incident evidence above to open a case.</p>}
 {q.data?.cases.map(c=><div key={c.id} className="border rounded p-3 space-y-2"><div className="flex justify-between gap-2"><p className="text-sm">{c.title} · {c.status}</p><Button size="sm" variant="outline" onClick={()=>setSelected(selected===c.id?null:c.id)}>{selected===c.id?"Close":"Open case"}</Button></div>{selected===c.id&&<CaseDetailView key={c.id} caseId={c.id} role={role}/>}</div>)}
 <div className="flex gap-2"><Button size="sm" variant="outline" disabled={!previous.length} onClick={()=>{setSelected(null);setAfter(previous[previous.length-1]??null);setPrevious(previous.slice(0,-1));}}>Previous cases</Button><Button size="sm" variant="outline" disabled={!q.data?.next_after} onClick={()=>{setSelected(null);setPrevious([...previous,after]);setAfter(q.data?.next_after??null);}}>Next cases</Button></div>
 </section>;
}
