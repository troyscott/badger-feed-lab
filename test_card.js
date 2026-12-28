import test from "node:test";
import assert from "node:assert/strict";
import { freshSnapshot, screenState, previewMessage } from "./card.js";
const now = 10000;
const sample = {version:1, simulated:true, mode:"PAPER", state:"current", run_id:"DEMO-017", stream:"one", revision:1, observed_at:now};
test("unknown before a valid sample; stale at timeout",()=>{
 assert.equal(screenState(null, 0)[0],"unknown");
 assert.equal(screenState(sample, 5999)[0],"current");
 assert.equal(screenState(sample, 6000)[0],"stale");
});
test("fresh feed can report overdue or stopped",()=>{
 assert.equal(screenState({...sample,state:"overdue"}, 0)[0],"overdue");
 assert.equal(screenState({...sample,state:"stopped"}, 0)[0],"stopped");
});
test("reject repeats, out-of-order revisions, and old observation even after restart",()=>{
 assert.equal(freshSnapshot(sample,sample,now),null);
 assert.equal(freshSnapshot(sample,{...sample,revision:2},now),null);
 assert.equal(freshSnapshot({...sample,stream:"two",observed_at:now-1},sample,now),null);
 assert.equal(freshSnapshot(sample,null,now+6000),null);
});
test("recovery accepts a fresh revision without changing the fictional run",()=>{
 const latest = {...sample,revision:2,observed_at:now+10};
 assert.equal(freshSnapshot(latest,sample,now+10),latest);
});
test("never accepts live, malformed, or implausibly future data",()=>{
 for(const changes of [{mode:"LIVE"},{state:"magic"},{revision:0},{observed_at:now+2001},{simulated:false}])
   assert.equal(freshSnapshot({...sample,...changes},null,now),null);
});
test("preview shows the last accepted note only while the report is fresh",()=>{
 const report = {...sample, message:"Hello, Badger!"};
 assert.equal(previewMessage(null,0),"");
 assert.equal(previewMessage(sample,0),"");
 assert.equal(previewMessage(report,5999),report.message);
 assert.equal(previewMessage(report,6000),"");
 assert.equal(previewMessage({...report,message:""},0),"");
});
