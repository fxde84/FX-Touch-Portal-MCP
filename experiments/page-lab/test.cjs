'use strict';
const assert=require('node:assert/strict');
const path=require('node:path');
const {Client}=require('@modelcontextprotocol/client');
const {StdioClientTransport}=require('@modelcontextprotocol/client/stdio');
const {call}=require('./modell.cjs');
async function test(){
 const transport=new StdioClientTransport({command:process.execPath,args:[path.join(__dirname,'mcp.cjs'),'--simulation'],stderr:'pipe'});
 const client=new Client({name:'seitenlabor-test',version:'0.1.0'});
 await client.connect(transport,{timeout:5000});
 let n=0;
 try{
  const {tools}=await client.listTools();
  assert.deepEqual(tools.map(t=>t.name),['inspect_navigation','simulate_press','simulate_transition']);
  async function check(name,args){
    const res=await client.callTool({name,arguments:args});
    const result=res.structuredContent;
    assert.deepEqual(result,call(name,args));n++;
    return result;
  }
  assert.equal((await check('inspect_navigation',{})).valid,true);
  for(const [i,page] of ['duo','gruppe1','gruppe2'].entries()){
    for(const button of ['start','duo','gruppe1','gruppe2','auto','manuell']){
      const r=await check('simulate_press',{page,button});
      assert.equal(r.page,button==='start'?'main':['auto','manuell'].includes(button)?page:button);
      assert.equal(r.mode,button==='auto'?['Duo > 1','1 > Duo','2 > 1'][i]:'Manuell');
    }
    const before=[1,2,4][i],after=[2,1,3][i];
    for(const during of ['none','manual','disconnect','restore']){
      const r=await check('simulate_transition',{page,before,after,during});
      assert.equal(r.page,during==='none'?['gruppe1','duo','gruppe1'][i]:page);
      assert.equal(r.trace.filter(t=>t[1]==='goto').length,during==='none'?1:0);
      if(during==='none')assert.equal(r.trace.at(-1)[0],850);
      if(during!=='restore')assert.equal(r.mode,'Manuell');
    }
  }
  for(const [page,before,after] of [['gruppe1',2,0],['duo',1,1],['gruppe2',5,4]]){
    assert.equal((await check('simulate_transition',{page,before,after,during:'none'})).page,page);
  }
  for(const [name,args] of [['simulate_press',{page:'duo',button:'mute'}],['inspect_navigation',{file:'x'}],['trigger_action',{}]]){
    assert.equal((await check(name,args)).error,'invalid-request');
  }
  console.log(JSON.stringify({source:'simulation',tools:tools.length,calls:n,buttons:18,transitionCases:15,denied:3,live:false}));
 }finally{await client.close()}
}
test().catch(e=>{console.error(e.message);process.exitCode=1});
