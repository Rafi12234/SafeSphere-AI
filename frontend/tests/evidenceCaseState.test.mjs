import test from "node:test";
import assert from "node:assert/strict";
import {selectEvidence,canOpenCase,canRequestReport} from "../src/components/posts/evidenceCaseState.ts";
test("exact selection and management permission",()=>{
 const item={comment_id:"a",content_version:1,result_id:"r"};
 const first=selectEvidence([],item,true);
 assert.equal(selectEvidence(first,{...item,content_version:2},true).length,1);
 assert.equal(canOpenCase("owner","confirmed","Case",first),true);
 assert.equal(canOpenCase("viewer","confirmed","Case",first),false);
 assert.equal(canOpenCase("owner","candidate","Case",first),false);
});
test("paid reports require explicit positive cap",()=>{
 const args=["owner",1,"2026-12-12","review","request"];
 assert.equal(canRequestReport(...args,"local",""),true);
 assert.equal(canRequestReport(...args,"ai","0"),false);
 assert.equal(canRequestReport(...args,"ai","2.5"),true);
 assert.equal(canRequestReport("owner",11,"2026-12-12","a","b","local",""),false);
});
