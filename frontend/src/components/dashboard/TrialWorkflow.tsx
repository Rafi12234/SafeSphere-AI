"use client";
import {useEffect,useState} from "react";
import {apiClient} from "@/lib/api/client";
import {usePosts} from "@/lib/api/queries";
import {Button} from "@/components/ui/button";
import {Card,CardContent,CardHeader,CardTitle,CardDescription} from "@/components/ui/card";
type Item={id:string;stage:string;text:string;outcome:string;result?:{primary_label:string;severity:string;explanation:string}|null};
type Trial={capture_summary?:{status?:string;coverage?:string|null;pages?:number;observations?:number;saved?:number;media?:Record<string,number>};id:string;state:string;step:number;revision:number;items:Item[];report:{sha:string;revision:number}|null;error:string|null;approved_recipient:string|null;available_at:string};
type Status={trial:Trial|null;mail_ready:boolean;recipient:string|null};
export function TrialWorkflow(){
 const [post,setPost]=useState("");
 const [data,setData]=useState<Status|null>(null),[error,setError]=useState(""),[busy,setBusy]=useState(false),[confirm,setConfirm]=useState(false),[note,setNote]=useState(""),[sendConfirm,setSendConfirm]=useState(false);
 useEffect(()=>{let active=true;async function refresh(){try{const v=await apiClient<Status>("/trial");if(active)setData(v)}catch{}}
 refresh();const timer=setInterval(refresh,3000);return()=>{active=false;clearInterval(timer)}},[]);
 const posts=usePosts();
 if(!data)return null;
 const t=data.trial;
 async function action(path:string,body:object){setBusy(true);setError("");try{await apiClient(path,{method:"POST",body:JSON.stringify(body)});setData(await apiClient<Status>("/trial"));setSendConfirm(false)}catch(e){setError(e instanceof Error?e.message:"Trial action unavailable")}finally{setBusy(false)}}
 async function start(){
   setBusy(true);setError("");
   try{
     let capture:string|undefined;
     if(post){
       const job=await apiClient<{jobs:{id:string}[]}>("/ingestion/jobs",{method:"POST",body:JSON.stringify({post_ids:[post],mode:"history"})});
       if(job.jobs.length!==1)throw new Error("History capture not available");capture=job.jobs[0].id;
     }
     await apiClient("/trial",{method:"POST",body:JSON.stringify({confirm_unbilled_project:true,confirm_synthetic_storage:true,capture_job_id:capture})});
     setData(await apiClient<Status>("/trial"));
   }catch(e){setError(e instanceof Error?e.message:"Trial unavailable")}
   finally{setBusy(false)}
 }
 const terminal=!t||["sent","rejected","failed"].includes(t.state);
 return <Card><CardHeader><CardTitle>End-to-end hackathon trial</CardTitle><CardDescription>Fictional text, image, GIF and video → real private storage → actual Gemini → PDF → human review → personal test inbox. Real Page retrieval remains in Posts. No real Facebook content is sent to unpaid Gemini.</CardDescription></CardHeader>
 <CardContent className="space-y-4">
 {terminal&&<><label className="block text-sm">Optional real Page capture first<select aria-label="Post to fetch" className="block w-full rounded border bg-background p-2 mt-1" value={post} disabled={busy} onChange={e=>setPost(e.target.value)}><option value="">Synthetic trial only</option>{!posts.data?.page?.isDemo&&posts.data?.posts.map(p=><option key={p.id} value={p.id}>{(p.caption||"Post "+p.id.slice(0,8)).slice(0,100)}</option>)}</select></label><p className="text-xs text-muted-foreground">Choose an authorized test post to fetch its accessible comments and wait for media capture before the separate synthetic analysis. Approve Page retention first in Settings.</p><label className="flex gap-2 items-start text-sm"><input type="checkbox" checked={confirm} onChange={e=>setConfirm(e.target.checked)}/> I confirm one unbilled Gemini project and approved private storage for fictional samples.</label><Button disabled={busy||!confirm} onClick={start}>Start complete trial</Button></>}
 {t&&<div className="space-y-3"><p className="font-medium">Status: {t.state.replaceAll("_"," ")} · {t.items.filter(x=>x.outcome!=="pending").length}/4 sample responses</p>
 {["queued","working"].includes(t.state)&&<p className="text-sm text-muted-foreground">Saving and analyzing in order. Local quota pacing may pause between calls. Keep the backend worker running.</p>}
 {t.capture_summary?.status&&<div className="rounded border p-3 text-sm"><p className="font-medium">Real Page capture (not sent to Gemini)</p><p>{t.capture_summary.status} · {t.capture_summary.saved??0} saved comments · {t.capture_summary.pages??0} pages · coverage {t.capture_summary.coverage??"pending"}</p><p>Media: {Object.entries(t.capture_summary.media||{}).map(([k,v])=>k+" "+v).join(" · ")||"none"}</p></div>}
 {t.items.map(x=><div className="rounded border p-3" key={x.id}><p className="font-medium capitalize">{x.stage} — {x.outcome}</p><p className="text-sm">{x.text}</p>{x.result&&<p className="text-sm">{x.result.primary_label} · {x.result.severity} · {x.result.explanation}</p>}</div>)}
 {t.error&&<p role="alert" className="text-sm text-destructive">{t.error}</p>}
 {["blocked","failed"].includes(t.state)&&<Button disabled={busy} variant="outline" onClick={()=>action("/trial/"+t.id+"/abandon",{})}>Abandon trial</Button>}
 {t.report&&<><a className="underline text-sm" target="_blank" rel="noreferrer" href={"/api/trial/"+t.id+"/pdf"}>Open PDF · revision {t.report.revision}</a><iframe title="Current synthetic trial PDF" className="w-full h-[560px] border rounded" key={t.report.sha} src={"/api/trial/"+t.id+"/pdf"}/></>}
 {t.report&&["review","approved"].includes(t.state)&&<><p className="text-sm">Review the exact PDF before approval. Corrections generate a new version.</p><textarea aria-label="Correction note" className="w-full rounded border p-2 bg-background" value={note} onChange={e=>setNote(e.target.value)} placeholder="Human correction / review note" maxLength={4000}/><div className="flex flex-wrap gap-2">
 <Button disabled={busy||!data.mail_ready} onClick={()=>action("/trial/"+t.id+"/review",{action:"approve",sha:t.report!.sha})}>Approve</Button>
 <Button disabled={busy||!note.trim()} variant="outline" onClick={()=>action("/trial/"+t.id+"/review",{action:"correct",sha:t.report!.sha,note})}>Correct</Button>
 <Button disabled={busy} variant="destructive" onClick={()=>action("/trial/"+t.id+"/review",{action:"reject",sha:t.report!.sha})}>Reject</Button></div>
 {!data.mail_ready&&<p className="text-sm text-muted-foreground">Configure demo Gmail address and app password to approve for email.</p>}</>}
 {t.state==="approved"&&t.report&&<><label className="flex gap-2 items-start text-sm"><input type="checkbox" checked={sendConfirm} onChange={e=>setSendConfirm(e.target.checked)}/> Send this exact approved simulation PDF to {t.approved_recipient} (personal test inbox only).</label><Button disabled={busy||!sendConfirm||!data.mail_ready} onClick={()=>action("/trial/"+t.id+"/send",{sha:t.report!.sha,recipient:t.approved_recipient,confirm:true})}>Confirm and send test email</Button></>}
 {t.state==="sent"&&<p className="text-sm font-medium">SMTP accepted the test message. Check your inbox for actual delivery.</p>}
 {t.state==="send_uncertain"&&<p className="text-sm">Email acceptance unknown. Inspect inbox; automatic resend is disabled.</p>}
 </div>}
 {error&&<p role="alert" className="text-sm text-destructive">{error}</p>}
 </CardContent></Card>;
}
