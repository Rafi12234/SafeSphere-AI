export type Selection={comment_id:string;content_version:number;result_id:string};
export function selectEvidence(current:Selection[],item:Selection,checked:boolean):Selection[]{
 const rest=current.filter(x=>x.comment_id!==item.comment_id);
 return checked&&rest.length<25?[...rest,item]:rest;
}
export function canOpenCase(role:string|undefined,state:string,title:string,items:Selection[]){
 return (role==="owner"||role==="admin")&&["under_review","confirmed","needs_context","reopened"].includes(state)
 &&title.trim().length>0&&items.length>0&&items.length<=25&&new Set(items.map(x=>x.comment_id)).size===items.length;
}
export function validReportCap(value:string){return /^(0|[1-9][0-9]{0,8})(\.[0-9]{1,12})?$/.test(value)&&Number(value)>0;}
export function canRequestReport(role:string|undefined,count:number,asOf:string,note:string,action:string,mode:string,cap:string){
 return (role==="owner"||role==="admin")&&count>=1&&count<=10&&/^\d{4}-\d{2}-\d{2}$/.test(asOf)&&!!note.trim()&&!!action.trim()&&(mode==="local"||(mode==="ai"&&validReportCap(cap)));
}
