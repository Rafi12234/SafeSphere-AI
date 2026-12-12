"use client";
import {useState,useRef} from "react";
import {useQuery,useMutation,useQueryClient} from "@tanstack/react-query";
import {apiClient} from "@/lib/api/client";
import {Button} from "@/components/ui/button";
import {canApprove,canExport,availableReceiptEvents,receiptLabel,type Package} from "./reportPackageState";
const field="w-full rounded border bg-background p-2";
function requestId(ref:{current:{key:string;id:string}|null},value:unknown){
 const key=JSON.stringify(value);
 if(ref.current?.key!==key)ref.current={key,id:crypto.randomUUID()};
 return ref.current.id;
}
function PackageView({p,root,latest,reviewed,refresh}:{p:Package;root:string;latest:boolean;reviewed:boolean;refresh:()=>void}){
 const [password,setPassword]=useState(""),[consent,setConsent]=useState(false),[event,setEvent]=useState("user_reported_submitted"),[reference,setReference]=useState(""),[note,setNote]=useState("");
 const [downloadError,setDownloadError]=useState(""),[downloading,setDownloading]=useState(false),[exported,setExported]=useState(false);
 const exportRequest=useRef<{key:string;id:string}|null>(null),receiptRequest=useRef<{key:string;id:string}|null>(null);
 const path=root+"/"+p.id;
 // Never retain a password in React Query mutation variables/cache.
 const [approving,setApproving]=useState(false),[approvalError,setApprovalError]=useState("");
 async function approve(){
  if(!canApprove(p,latest,reviewed,password,consent)||approving)return;
  setApproving(true);setApprovalError("");
  const secret=password;setPassword("");setConsent(false);
  try{await apiClient(path+"/approve",{method:"POST",body:JSON.stringify({expected_package_hash:p.package_hash,password:secret,consent:true})});refresh();}
  catch(e){setApprovalError(e instanceof Error?e.message:"Approval failed");}
  finally{setApproving(false);}
 }
 const revoke=useMutation({mutationFn:()=>apiClient(path+"/revoke",{method:"POST",body:JSON.stringify({expected_package_hash:p.package_hash,approval_id:p.approval?.id})}),onSuccess:refresh});
 const receipt=useMutation({mutationFn:()=>{
  const body={expected_package_hash:p.package_hash,event_type:event,external_reference:reference.trim()||null,note:note.trim()||null};
  return apiClient(path+"/receipts",{method:"POST",body:JSON.stringify({...body,request_id:requestId(receiptRequest,body)})});
 },onSuccess:()=>{receiptRequest.current=null;setReference("");setNote("");refresh();}});
 async function download(){
  if(!canExport(p,latest,reviewed)||downloading)return;
  setDownloading(true);setExported(false);setDownloadError("");
  const body={expected_package_hash:p.package_hash,approval_id:p.approval?.id};
  try{
   const response=await fetch("/api"+path+"/export",{method:"POST",credentials:"include",cache:"no-store",headers:{"Content-Type":"application/json"},body:JSON.stringify({...body,request_id:requestId(exportRequest,body)})});
   if(!response.ok||!response.headers.get("content-type")?.startsWith("application/pdf"))throw new Error("Export rejected ("+response.status+"); refresh and verify your approval.");
   const blob=await response.blob();
   if(blob.size!==p.manifest.document_bytes||blob.size>8388608)throw new Error("Export size does not match approved package.");
   const bytes=await blob.arrayBuffer();
   const digest=Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",bytes))).map(x=>x.toString(16).padStart(2,"0")).join("");
   if(digest!==p.manifest.document_sha256)throw new Error("Export hash does not match approved package.");
   const url=URL.createObjectURL(blob);const a=document.createElement("a");a.href=url;a.download="safesphere-package-"+p.id+".pdf";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
   exportRequest.current=null;setExported(true);refresh();
  }catch(e){setDownloadError(e instanceof Error?e.message:"Export failed");}
  finally{setDownloading(false);}
 }
 const m=p.manifest,events=availableReceiptEvents(p);
 return <article className="border rounded-lg p-3 space-y-3">
  <h5 className="font-semibold text-sm">Manual package · Version {m.version}</h5>
  <p className="text-sm break-words">Intended recipient: {m.recipient_label} (not independently verified)</p>
  <p className="text-xs">PDF only · {m.document_bytes} bytes · {m.attachments.length} separate attachments · expires {new Date(p.expires_at).toLocaleString()}</p>
  <details className="text-xs break-all"><summary>Exact package integrity</summary><p>Package SHA-256: {p.package_hash}</p><p>PDF SHA-256: {m.document_sha256}</p><p>Report manifest SHA-256: {m.report_manifest_hash}</p><p>Attachment manifest SHA-256: {m.attachment_manifest_hash}</p></details>
  <p className="text-sm">{p.approval?.revoked_at?"Approval revoked":p.approval?.active_in_session?"Approved in this session until "+new Date(p.approval.expires_at).toLocaleString():p.approval?"Approval expired or another session":"Awaiting final approval"}</p>
  {latest&&reviewed&&Date.parse(p.expires_at)>Date.now()&&<form className="space-y-2" onSubmit={e=>{e.preventDefault();void approve();}}>
   <label className="block text-sm">Confirm your SafeSphere password<input type="password" autoComplete="current-password" className={field} value={password} maxLength={256} onChange={e=>setPassword(e.target.value)} required/></label>
   <label className="flex items-start gap-2 text-sm"><input type="checkbox" checked={consent} onChange={e=>setConsent(e.target.checked)}/>I reviewed this exact PDF, recipient label and package. I authorize manual export only; I understand that submission is a separate action I must perform myself.</label>
   <Button size="sm" disabled={approving||!canApprove(p,latest,reviewed,password,consent)}>{approving?"Verifying…":"Approve exact package"}</Button>
  </form>}
  {approvalError&&<p role="alert" className="text-sm text-destructive">{approvalError}</p>}
  <div className="flex gap-2 flex-wrap">
   <Button size="sm" disabled={downloading||!canExport(p,latest,reviewed)} onClick={()=>void download()}>{downloading?"Verifying PDF…":"Export approved PDF"}</Button>
   {p.approval&&!p.approval.revoked_at&&<Button size="sm" variant="destructive" disabled={revoke.isPending} onClick={()=>revoke.mutate()}>Revoke approval</Button>}
  </div>
  {exported&&<p role="status" className="text-sm">Verified PDF prepared for download. No report was sent.</p>}
  {downloadError&&<p role="alert" className="text-sm text-destructive">{downloadError}</p>}
  <div className="space-y-1"><h6 className="font-medium text-sm">Export and submission history</h6>
   {!p.receipts.length&&<p className="text-xs">No receipts recorded.</p>}
   {p.receipts.map(r=><div key={r.id} className="text-xs border-t py-2"><p>{receiptLabel(r.event_type)} · {new Date(r.created_at).toLocaleString()}</p>{r.external_reference&&<p className="break-words">Reference: {r.external_reference}</p>}{r.note&&<p className="whitespace-pre-wrap break-words">{r.note}</p>}</div>)}
  </div>
  {!!events.length&&<form className="space-y-2" onSubmit={e=>{e.preventDefault();if(events.includes(event))receipt.mutate();}}>
   <p className="text-xs">After you manually submit the report, record the outcome. These entries are your statements, not verified official receipts.</p>
   <label className="block text-sm">Outcome<select className={field} value={event} onChange={e=>setEvent(e.target.value)}>{events.map(x=><option key={x} value={x}>{receiptLabel(x)}</option>)}</select></label>
   <label className="block text-sm">External reference (optional)<input className={field} maxLength={200} value={reference} onChange={e=>setReference(e.target.value)}/></label>
   <label className="block text-sm">Note (optional)<textarea className={field} maxLength={500} value={note} onChange={e=>setNote(e.target.value)}/></label>
   <Button size="sm" variant="outline" disabled={receipt.isPending||!events.includes(event)}>Record self-reported outcome</Button>
  </form>}
  {(revoke.error||receipt.error)&&<p role="alert" className="text-destructive text-sm">{(revoke.error||receipt.error)?.message}</p>}
 </article>;
}
export function ReportDeliveryPanel({caseId,reportId,sha256,manifestHash,revision,latest,reviewed}:{caseId:string;reportId:string;sha256:string;manifestHash:string;revision:number;latest:boolean;reviewed:boolean}){
 const qc=useQueryClient();const root="/evidence-cases/"+caseId+"/reports/"+reportId+"/packages";
 const [recipient,setRecipient]=useState(""),[expanded,setExpanded]=useState(false);
 const req=useRef<{key:string;id:string}|null>(null);
 const q=useQuery({queryKey:["delivery-packages",caseId,reportId],queryFn:()=>apiClient<{items:Package[];official_delivery_available:boolean}>(root),enabled:expanded,retry:false,gcTime:0,refetchInterval:expanded?15000:false});
 const refresh=()=>void qc.invalidateQueries({queryKey:["delivery-packages",caseId,reportId]});
 const prepare=useMutation({mutationFn:()=>{
  const body={expected_sha256:sha256,expected_manifest_hash:manifestHash,expected_case_revision:revision,recipient:recipient.trim()};
  return apiClient(root,{method:"POST",body:JSON.stringify({...body,request_id:requestId(req,body)})});
 },onSuccess:()=>{req.current=null;setRecipient("");refresh();}});
 return <details className="border rounded p-3 space-y-2" open={expanded} onToggle={e=>setExpanded(e.currentTarget.open)}>
  <summary className="font-semibold text-sm">Final approval and manual export</summary>
  <p className="text-xs text-muted-foreground">Final authorization requires your SafeSphere password. Telegram cannot approve or send a report. No automated official delivery channel is enabled.</p>
  {q.isLoading&&<p>Loading packages…</p>}{q.error&&<p role="alert" className="text-sm">{q.error.message}</p>}
  {latest&&reviewed&&q.data&&<form className="space-y-2" onSubmit={e=>{e.preventDefault();if(recipient.trim())prepare.mutate();}}>
   <label className="block text-sm">Intended recipient / authority (verify independently)<input className={field} value={recipient} maxLength={200} onChange={e=>setRecipient(e.target.value)} required/></label>
   <Button size="sm" disabled={!recipient.trim()||prepare.isPending}>Prepare exact manual package</Button>
  </form>}
  {(!latest||!reviewed)&&<p className="text-xs">New export approvals require the latest internally reviewed version. Historical receipts remain distinct.</p>}
  {prepare.error&&<p role="alert" className="text-sm text-destructive">{prepare.error.message}</p>}
  {q.data?.items.map(p=><PackageView key={p.id+":"+p.package_hash} p={p} root={root} latest={latest} reviewed={reviewed} refresh={refresh}/>)}
  <Button size="sm" variant="outline" disabled={!expanded||q.isFetching} onClick={()=>void q.refetch()}>Refresh packages</Button>
 </details>;
}
