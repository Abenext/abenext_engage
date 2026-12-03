const assert=require("node:assert/strict"),fs=require("node:fs"),vm=require("node:vm");
class Element{
 constructor(){this.handlers={};this.dataset={};this.attributes={};this.disabled=false;this.checked=false;this.hidden=true;this.value="agent-test";this.options=[1,2];this.currentTime=0;this.paused=true;}
 addEventListener(k,fn){this.handlers[k]=fn;}
 fire(k){return this.handlers[k]?.();}
 pause(){this.paused=true;}
 play(){this.paused=false;return Promise.resolve();}
 setAttribute(k,v){this.attributes[k]=String(v);}
 removeAttribute(k){delete this[k];delete this.attributes[k];}
 load(){}
}
(async()=>{
 const nodes={};for(const k of ["studio-agent","common-voice-run","common-voice-stop","common-voice-replay","common-voice-consent","common-voice-audio","common-voice-status"])nodes[k]=new Element();
 const agent=nodes["studio-agent"],run=nodes["common-voice-run"],stop=nodes["common-voice-stop"],replay=nodes["common-voice-replay"],consent=nodes["common-voice-consent"],audio=nodes["common-voice-audio"];
 let posts=0,revoked=[],serial=0,fail=false;
 const sandbox={document:{getElementById:k=>nodes[k],querySelector:()=>({content:"fictional-csrf"})},window:{addEventListener(){}},URL:{createObjectURL:()=>("blob:test-"+(++serial)),revokeObjectURL:x=>revoked.push(x)},URLSearchParams,Blob,Uint8Array,atob,fetch:async(path,opts)=>({ok:true,json:async()=>({message:opts.method==="POST"?(posts++,fail?{verified:false,reason:"Fictional failure"}:{verified:true,audio:"AA=="}):{ready:true,reason:"Ready"}})})};
 vm.runInNewContext(fs.readFileSync("abenext_engage/public/common_voice.js","utf8"),sandbox);
 await agent.fire("change");consent.checked=true;await consent.fire("change");await new Promise(setImmediate);assert.equal(run.disabled,false);
 await run.fire("click");assert.equal(posts,1);assert.equal(audio.hidden,false);assert.equal(audio.src,"blob:test-1");assert.equal(run.dataset.testState,"success");assert.equal(run.attributes["aria-busy"],"false");
 await replay.fire("click");assert.equal(audio.paused,false);audio.currentTime=3;stop.fire("click");assert.equal(audio.paused,true);assert.equal(audio.currentTime,0);assert.equal(audio.hidden,false);assert.equal(audio.src,"blob:test-1");assert.deepEqual(revoked,[]);
 await replay.fire("click");assert.equal(audio.paused,false);assert.equal(posts,1);
 fail=true;consent.checked=true;await consent.fire("change");await new Promise(setImmediate);await run.fire("click");assert.equal(posts,2);assert.equal(audio.src,"blob:test-1");
 fail=false;consent.checked=true;await consent.fire("change");await new Promise(setImmediate);await run.fire("click");assert.equal(audio.src,"blob:test-2");assert.deepEqual(revoked,["blob:test-1"]);
 await agent.fire("change");assert.equal(audio.hidden,true);assert.deepEqual(revoked,["blob:test-1","blob:test-2"]);assert.equal(replay.disabled,true);
})().catch(e=>{console.error(e);process.exitCode=1;});
