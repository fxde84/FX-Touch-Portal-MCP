'use strict';
const fs=require('node:fs');
const path=require('node:path');
const {isDeepStrictEqual:same}=require('node:util');
const {createHash}=require('node:crypto');
const core=require('../../apps/touch-portal-plugin/fxtest/core.cjs');

const sha=file=>createHash('sha256').update(fs.readFileSync(file)).digest('hex');
function localClient(binding){
  const root=path.join(process.env.APPDATA,'TouchPortal');
  const files=path.join(root,'plugins','fxtest');
  const old=require('../../references/evidence/uebergang/quellabgleich.json');
  const reference=path.join(__dirname,'../../references/r002-entry.json');
  const eventFile=path.join(root,'events.dat'), startHash=sha(eventFile);
  const dir=core.folder(), session=JSON.parse(fs.readFileSync(core.session(dir)));
  const matches=()=>['entry.tp','core.cjs','profiles.json'].every(f=>
    sha(path.join(files,f))===(f==='entry.tp'?sha(reference):old.find(x=>x.ziel==='fxtest/'+f).sha256));
  if(!matches())throw Error();
  // Zwischen Host-Messreihen nur einen Vergleichswert im Speicher behalten.
  if(binding){
    const fingerprint=createHash('sha256').update(startHash).update(JSON.stringify(session)).digest('hex');
    if(binding.fingerprint && binding.fingerprint!==fingerprint)throw Error();
    binding.fingerprint=fingerprint;
  }
  return async(name,signal)=>{
    if(!['health','ping'].includes(name)||sha(eventFile)!==startHash||!matches())throw Error();
    const response=await core.query(dir,name,false,signal,session);
    if(!same(session,JSON.parse(fs.readFileSync(core.session(dir))))||sha(eventFile)!==startHash)throw Error();
    return response;
  };
}

module.exports={localClient};
