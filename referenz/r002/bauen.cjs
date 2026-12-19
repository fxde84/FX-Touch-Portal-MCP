const fs=require('node:fs');
const {profiles,id,ids}=require('./fxtest/core.cjs');
const cat={id:id+'.category',name:'FX Testbrücke',events:[],actions:[],states:[],connectors:[]};
for(const [key,p] of Object.entries(profiles)){
  const ref=ids(key);
  cat.events.push({id:ref.event,name:p.name+' starten',format:p.name+' starten',
    type:'communicate',valueStateId:'',valueType:'choice',valueChoices:[],
    localstates:[{id:ref.ticket,name:'Testnummer'}]});
  const data=[],rows=[];
  function field(k,label,initial){
    const fid=ref.field(k);
    data.push({id:fid,type:'text',label,default:initial});
    rows.push({lineFormat:label+' {$'+fid+'$}'});
  }
  field('ticket','Testnummer','');
  for(const [k,[label,state]] of Object.entries(p.fields))field(k,label,'${value:'+state+'}');
  rows[0].lineFormat=p.name+' melden · '+rows[0].lineFormat;
  cat.actions.push({id:ref.action,name:p.name+' melden',type:'communicate',data,
    lines:{action:[{language:'default',data:rows}]}});
}
const manifest={api:10,version:2,id,name:'FX Testbrücke',
  plugin_start_cmd_windows:'"'+process.execPath+'" "%TP_PLUGIN_FOLDER%fxtest\\core.cjs"',categories:[cat]};
fs.writeFileSync('fxtest/entry.tp',JSON.stringify(manifest,null,2));

