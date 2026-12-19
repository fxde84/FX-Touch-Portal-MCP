'use strict';
// Reines Modell: kein Zugriff auf eine laufende Anwendung, keine echten Eingaben.
const model=require('./navigation.json');
const names=['duo','gruppe1','gruppe2'];
const buttons=['start',...names,'auto','manuell'];
const mode='_fxdc10_mode';
const isPage=v=>names.includes(v);
const common={
  page:{type:'string',enum:names},button:{type:'string',enum:buttons},
  before:{type:'integer',minimum:0,maximum:6},after:{type:'integer',minimum:0,maximum:6},
  during:{type:'string',enum:['none','manual','disconnect','restore']}
};
const tools=[
  ['inspect_navigation','Prüft die Navigationsziele im registrierten Modell Discord 10.',[]],
  ['simulate_press','Simuliert eine Navigationstaste auf einer der drei Testseiten.', ['page','button']],
  ['simulate_transition','Aktiviert Auto einmal und simuliert Belegungswechsel. before und after zählen weitere Personen.', ['page','before','after','during']]
].map(([name,description,keys])=>({name,description,inputSchema:{type:'object',properties:Object.fromEntries(keys.map(k=>[k,common[k]])),required:keys,additionalProperties:false},annotations:{readOnlyHint:true,openWorldHint:false}}));
function validate(name,args){
  const spec=tools.find(t=>t.name===name)?.inputSchema;
  return !!spec && args && typeof args==='object' && !Array.isArray(args) &&
    Object.keys(args).length===spec.required.length && spec.required.every(k=>{
      const d=spec.properties[k],v=args[k];
      return Object.hasOwn(args,k)&&(d.enum?d.enum.includes(v):Number.isInteger(v)&&v>=0&&v<=6);
    });
}
function run(page,button,before=0,after=0,during='none'){
  let index=names.indexOf(page),time=0;
  const state={[mode]:'Manuell',discord_voice_channel_connected:'Yes'},tasks=[],trace=[];
  function fill(n){for(let i=0;i<6;i++)state['user_'+i+'_id']=i<n?'test'+i:''}
  fill(before);
  const match=([,key,val,ne])=>(state[key]===val)!==Boolean(ne);
  function exec(seq){
    const stack=[true];
    for(const [j,row] of seq.entries()){
      const [op,v]=row;
      if(op==='if')stack.push(stack.at(-1)&&match(row));
      else if(op==='end')stack.pop();
      else if(stack.at(-1)){
        if(op==='wait'){tasks.push({at:time+v,seq:seq.slice(j+1)});return}
        if(op==='mode')state[mode]=v;
        else if(op==='goto'){if(v!==-1&&!names[v])throw Error('target'); index=v}
        else throw Error('unsupported');
        trace.push([time,op,v]);
      }
    }
  }
  function change(update){
    const prev={...state};
    update();
    const rows=model.pages[index].buttons.auto.events;
    for(const [j,row] of rows.entries()){
      if(row[0]!=='on'||prev[row[1]]===state[row[1]]||!match(row))continue;
      let end=j+1;
      while(end<rows.length&&rows[end][0]!=='on')end++;
      exec(rows.slice(j+1,end));
    }
  }
  exec(model.pages[index].buttons[button].press);
  if(button==='auto'){
    change(()=>fill(after));
    time=400;
    if(during==='manual')exec(model.pages[index].buttons.manuell.press);
    if(during==='disconnect')change(()=>{state.discord_voice_channel_connected='No'});
    if(during==='restore')change(()=>fill(before));
    while(tasks.length){const job=tasks.shift();time=job.at;exec(job.seq)}
  }
  return {page:index===-1?'main':names[index],mode:state[mode],trace};
}
function call(name,args){
  const source='offline-discord-10';
  if(!validate(name,args))return {source,error:'invalid-request'};
  if(name==='inspect_navigation'){
    const targets=names.flatMap(p=>buttons.slice(0,4).map(b=>run(p,b).page));
    const valid=targets.every((target,i)=>target===['main',...names][i%4]);
    return {source,sha256:model.sha256,pages:names,buttons,targets,valid};
  }
  return {source,...run(args.page,args.button||'auto',args.before,args.after,args.during)};
}
module.exports={tools,call};
if(require.main===module){
  try{
    const r=call(process.argv[2],JSON.parse(process.argv[3]||'{}'));
    console.log(JSON.stringify(r));if(r.error||r.valid===false)process.exitCode=1;
  }catch{console.error('Ungültiger Modellaufruf');process.exitCode=2}
}
