import test from "node:test";
import assert from "node:assert/strict";
import { preparationAction, preparationLabel } from "../src/components/posts/preparationAction.ts";
const s=(post_id,status,last_success_at=null)=>({post_id,status,last_success_at});
test("prepares only unprepared or incomplete selected posts first",()=>{
 const states=[s("a","not_imported"),s("b","completed","y"),s("c","running"),s("d","failed"),s("outside","not_imported")];
 assert.deepEqual(preparationAction(["a","b","c","d"],states,true),{postIds:["a","d"],mode:"history",label:"Prepare comments"});
});
test("prepared posts get bounded updates, never an implicit full historical repeat",()=>{
 const states=[s("a","completed","y"),s("b","failed","y"),s("c","retry","y")];
 assert.deepEqual(preparationAction(["a","b","c"],states,true),{postIds:["a","b"],mode:"window",label:"Check for updates"});
 assert.equal(preparationAction(["a","b","c"],states,false),null);
});
test("no unverified or active post can enqueue by default",()=>{
 assert.equal(preparationAction(["a"],[s("a","pending")],true),null);
 assert.equal(preparationAction(["missing"],[],true),null);
 assert.equal(preparationLabel(s("a","completed","y")),"Comments prepared");
 assert.equal(preparationLabel(s("a","running")),"Retrieving comments");
});
