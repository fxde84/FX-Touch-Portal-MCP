const {query,folder,profiles}=require('./fxtest/core.cjs');
const [name,flag]=process.argv.slice(2);
if(!name||!(name==='health'||Object.hasOwn(profiles,name))){
  console.log('node test.cjs health | '+Object.keys(profiles).join(' | '));process.exitCode=2;
}else if(profiles[name]?.change&&flag!=='--ausloesen'){
  console.error('Textkanalwechsel braucht --ausloesen');process.exitCode=2;
}else query(folder(),name,flag==='--ausloesen').then(result=>{
  console.log(JSON.stringify(result));if(result.error)process.exitCode=1;
}).catch(()=>{console.error('Keine aktive lokale Brücke erreichbar. Plugin-Start in Touch Portal prüfen.');process.exitCode=1});
