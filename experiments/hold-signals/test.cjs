'use strict';
const assert=require('node:assert/strict');
const net=require('node:net');
const {once}=require('node:events');
const {setTimeout:wait}=require('node:timers/promises');
const {readFileSync}=require('node:fs');
const {receive,id,action,limits,extended,bound}=require('./empfang.cjs');
const info={type:'info',status:'paired',pluginVersion:2,settings:['PRIVATE_MARKER']};
const down={type:'down',pluginId:id,actionId:action,data:[]}, up={...down,type:'up'};
const error='invalid-packet';
const tests=[
  ['hold',[info,down,up],null],
  ['fragmented',[info,down,up],null],
  ['tap',[info,down,up],null],
  ['no-pair',[],'no-pair'],
  ['before-pair',[down],'no-pair'],
  ['refused',[{...info,status:'error'}],'pair-refused'],
  ['wrong-version',[{...info,pluginVersion:1}],'pair-refused'],
  ['empty',[info],'missing-down'],
  ['incomplete',[info,down],'missing-up'],
  ['reverse',[info,up,down],'up-without-down'],
  ['double-down',[info,down,down,up],'duplicate-down'],
  ['double-up',[info,down,up,up],'duplicate-up'],
  ['twice',[info,down,up,down],'second-cycle'],
  ['ordinary-action',[info,{...down,type:'action'}],'unexpected-type'],
  ['plugin',[info,{...down,pluginId:'PRIVATE_MARKER'}],'foreign-plugin'],
  ['action',[info,down,{...up,actionId:'PRIVATE_MARKER'}],'foreign-action'],
  ['payload',[info,{...down,data:['PRIVATE_MARKER']}],'invalid-data'],
  ['missing-data',[info,{...down,data:undefined}],'invalid-data'],
  ['restart',[info,down,info,up],'new-session'],
  ['page-change',[info,down,{type:'broadcast',event:'pageChange'},up],'context-change'],
  ['two-devices',[{...info,currentPagePathSecondaryDevices:[{}]}],'ambiguous-device'],
  ['closed',[info,down,{type:'closePlugin'}],'closed'],
  ['disconnect',[info,down],'disconnected'],
  ['cancel',[info,down],'cancelled'],
  ['broken',[info,'{"type":'],error],
  ['duplicate-key',[info,'{"type":"up","type":"down"}'],error],
  ['overflow',[info,...Array(16).fill({type:'settings'})],'overflow'],
  ['oversize',[info,'x'.repeat(limits.bytes+1)],'oversize'],
  ['partial',[info,down,up],'partial-frame']
];

const pageTests=[
  ['lab-windows',[{...info,currentPagePathMainDevice:'\\FX Halteprobe r001.tml'},down,up],null,'lab'],
  ['lab-slash',[{...info,currentPagePathMainDevice:'/FX Halteprobe r001.tml'},down,up],null,'lab'],
  ['lab-check',[{...info,currentPagePathMainDevice:'FX Halteprobe r001.tml'},down,up],'page-check','lab'],
  ['missing-page',[info],'page-check','unknown'],
  ['empty-page',[{...info,currentPagePathMainDevice:''}],'page-check','unknown'],
  ['wrong-page',[{...info,currentPagePathMainDevice:'PRIVATE_MARKER.tml'},down,up],'different-page','other'],
  ['wrong-folder',[{...info,currentPagePathMainDevice:'PRIVATE_MARKER/FX Halteprobe r001.tml'}],'different-page','other'],
  ['bad-page',[{...info,currentPagePathMainDevice:42}],'invalid-page','unknown'],
  ['bad-secondary',[{...info,currentPagePathSecondaryDevices:{}}],'ambiguous-device','unknown']
];

async function one([name,messages,expected,mainPage='unknown']) {
  const host=net.createServer();
  host.listen(0,'127.0.0.1');
  await once(host,'listening');
  let peer;
  try {
    const incoming=once(host,'connection');
    const controller=new AbortController();
    const client=net.connect(host.address().port,'127.0.0.1');
    const policy={...limits,pairMs:300,waitMs:300,holdMs:300,quietMs:35};
    let ready=0;
    const pageOnly=expected==='page-check';
    const pending=receive(client,{policy,pageOnly,ready:()=>ready++,signal:controller.signal});
    [peer]=await incoming;
    peer.on('error',()=>{});
    let sent='';
    peer.setEncoding('utf8');
    peer.on('data',s=>sent+=s);
    await once(peer,'data');
    const wire=messages.map(o=>(typeof o==='string'?o:JSON.stringify(o))+'\n');
    if (name==='fragmented') {
      const buf=wire.join('');
      for (let i=0;i<buf.length;i+=7) peer.write(buf.slice(i,i+7));
    } else if (name==='hold') {
      peer.write(wire[0]+wire[1]);
      await wait(60);
      peer.write(wire[2]);
    } else peer.write(wire.join('')+(name==='partial'?'{':''));
    if (name==='cancel') controller.abort();
    if (name==='disconnect') peer.end();
    const r=await pending;
    assert.equal(r.reason,expected,name);
    assert.equal(r.confirmed,expected===null);
    assert.equal(ready,r.paired && !pageOnly ? 1:0);
    assert.equal(r.mainPage,mainPage);
    if (pageOnly) assert.ok(r.paired && r.packets===1 && r.downMs===null && r.upMs===null);
    assert.equal(sent,JSON.stringify({type:'pair',id})+'\n');
    if (r.confirmed) {
      assert.equal(r.durationMs,r.upMs-r.downMs);
      assert.ok(r.durationMs>=(name==='hold'?35:0));
    } else assert.equal(r.durationMs,null);
    assert.doesNotMatch(JSON.stringify(r),/PRIVATE_MARKER|settings|deviceName/);
    return {name,confirmed:r.confirmed,reason:r.reason};
  } finally {peer?.destroy();host.close();}
}

function bindingTests() {
  const visual={KEY_TYPE:'CHANGE_BUTTON_VISUALS_ACTION',KEY_TITLE:'Gehalten',
    kIEn:true,KEY_IS_CHANGE_TITLE:true};
  const ha={KEY_TYPE:'PLUGIN_ACTION',kPID:id,kID:action,kIEn:true,kHHF:'true',
    kStatic:'false',kData:[],kVals:[]};
  const left={id:'fxlab01h01pulse',T:'Tippen',A:[visual,
    {KEY_TYPE:'TIMER_ACTION',KEY_TIMER_VALUE:'350'},visual],E:[],C:[],kIAs:[]};
  const right={id:'fxlab01h01hold',T:'Halten',A:[],E:[],C:[],kIAs:[],HCV:visual,HA:ha};
  const page={KEY_TITLE:'FX Halteprobe r001',KEY_ROWS:1,KEY_COLUMNS:3,
    BUTTONS:[[left,{},right]]};
  assert.ok(bound(page));
  const controls={
    wrongPage:p=>p.KEY_TITLE='fremd',
    onlyVisual:(_,l,r)=>delete r.HA,
    onlyTechnical:(_,l,r)=>delete r.HCV,
    press:(_,l,r)=>r.A.push(r.HA),
    otherButton:(_,l,r)=>l.HA=r.HA,
    foreign:(_,l,r)=>r.HA.kPID='fremd',
    disabled:(_,l,r)=>r.HA.kIEn=false,
    noHold:(_,l,r)=>r.HA.kHHF='false',
    extraField:(_,l,r)=>r.HA.kVals.push('x'),
    event:(_,l,r)=>r.E.push({}),
    wrongTimer:(_,l)=>l.A[1].KEY_TIMER_VALUE='20',
    additional:p=>p.BUTTONS[0][1]={T:'extra'}
  };
  for (const [name,mutate] of Object.entries(controls)) {
    const p=structuredClone(page);
    mutate(p,p.BUTTONS[0][0],p.BUTTONS[0][2]);
    assert.equal(bound(p),false,name);
  }
  return Object.keys(controls).length;
}

async function main(){
  assert.deepEqual(extended,{...limits,waitMs:300000});
  const rejected=bindingTests();
  const check=process.argv[2]==='--check';
  const pagesOnly=process.argv[2]==='--page-simulation';
  assert.ok(process.argv.length===3 && (check||pagesOnly||process.argv[2]==='--simulation'));
  const manifest=JSON.parse(readFileSync(__dirname+'/entry.tp'));
  assert.equal(manifest.id,id);
  assert.equal(manifest.version,info.pluginVersion);
  assert.equal(manifest.categories[0].actions[0].hasHoldFunctionality,true);
  assert.equal(manifest.categories[0].actions[0].id,action);
  const rows=[];
  for(const test of tests) rows.push(await one(test));
  const pages=[];
  for(const test of pageTests) pages.push({...await one(test),mainPage:test[3]});
  const context={source:'simulation',live:false,phone:null,pages};
  const result={source:'simulation',transport:'loopback',live:false,phone:null,
    limits,acceleratedTimeouts:true,tests:rows.length,rows};
  if(check) {
    assert.deepEqual(result,require('../../references/evidence/haltesignale-r001/simulation.json'));
    assert.deepEqual(context,require('../../references/evidence/haltesignale-r001/seitenabgleich.json'));
    console.log(rows.length+' Empfangsfälle bestätigt. Zuordnung geprüft, '+rejected+' Gegenfälle abgewiesen.');
    console.log(pages.length+' Fälle zum Seitenabgleich bestätigt.');
  } else console.log(JSON.stringify(pagesOnly?context:result,null,2));
}
const guard=setTimeout(()=>process.exit(2),15000);
main().catch(e=>{console.error('Prüffehler',e.message);process.exitCode=1;}).finally(()=>clearTimeout(guard));
