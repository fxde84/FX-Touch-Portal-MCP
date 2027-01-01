'use strict';
const fs=require('node:fs');
const path=require('node:path');
const {isDeepStrictEqual:same}=require('node:util');
const {createHash}=require('node:crypto');
const core=require('../../apps/touch-portal-plugin/fxtest/core.cjs');

const sha=file=>createHash('sha256').update(fs.readFileSync(file)).digest('hex');

function healthEventState(root,eventFile){
  if(!fs.lstatSync(root).isDirectory())throw Error('profile');
  let entry;
  try{
    entry=fs.lstatSync(eventFile);
  }catch(error){
    if(error.code!=='ENOENT')throw error;
    // Ein fehlender Profilordner ist kein gültiger leerer Ereignisbestand.
    if(!fs.lstatSync(root).isDirectory())throw Error('profile');
    return 'absent';
  }
  if(!entry.isFile())throw Error('events');
  return 'present:'+sha(eventFile);
}

function createClient(binding,healthOnly){
  if(healthOnly&&![process.env.APPDATA,process.env.LOCALAPPDATA].every(dir=>path.isAbsolute(dir??'')))throw Error('profile');
  const root=path.join(process.env.APPDATA,'TouchPortal');
  const files=path.join(root,'plugins','fxtest');
  const old=require('../../references/evidence/uebergang/quellabgleich.json');
  const reference=path.join(__dirname,'../../references/r002-entry.json');
  const eventFile=path.join(root,'events.dat');
  const readEvents=healthOnly?()=>healthEventState(root,eventFile):()=>sha(eventFile);
  const startEvents=readEvents();
  const dir=core.folder();
  const readSession=()=>JSON.parse(fs.readFileSync(core.session(dir)));
  const session=readSession();
  const allowed=healthOnly?['health']:['health','ping'];
  const matches=()=>['entry.tp','core.cjs','profiles.json'].every(f=>
    sha(path.join(files,f))===(f==='entry.tp'?sha(reference):old.find(x=>x.ziel==='fxtest/'+f).sha256));
  if(!matches())throw Error();
  // Zwischen Host-Messreihen nur einen Vergleichswert im Speicher behalten.
  if(binding){
    const fingerprint=createHash('sha256').update(startEvents).update(JSON.stringify(session)).digest('hex');
    if(binding.fingerprint && binding.fingerprint!==fingerprint)throw Error();
    binding.fingerprint=fingerprint;
  }
  const query=async(name,signal,beforeWrite)=>{
    if(!allowed.includes(name)||readEvents()!==startEvents||!matches()||
       (healthOnly&&!same(session,readSession())))throw Error();
    const response=await core.query(dir,name,false,signal,session,name==='ping'?beforeWrite:undefined);
    if(!same(session,readSession())||readEvents()!==startEvents||
       (healthOnly&&!matches()))throw Error();
    return response;
  };
  query.tracksWrite=true;
  return query;
}

function localClient(binding){return createClient(binding,false);}
function localHealthClient(binding){return createClient(binding,true);}

module.exports={localClient,localHealthClient};
