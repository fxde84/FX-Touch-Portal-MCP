'use strict';
// Dasselbe native Bedienelement behält den Fokus. Kein Fokusaufruf und keine Eingabeinjektion.
const get=id=>document.getElementById(id);
const pad=get('pad'),left=get('left'),right=get('right'),cancel=get('stop');
const prompts=['Mit einem Klick beginnen','1 / 4 · Leertaste drücken','2 / 4 · Links klicken',
  '3 / 4 · Leertaste drücken','4 / 4 · Rechts klicken'];
const routes=['start','space1','left','space2','right','done'];
let step=0,running=false,waiting=false,closed=false,watch,deadline;
const focused=()=>document.hasFocus() && document.visibilityState==='visible' && document.activeElement===pad;
const post=route=>fetch('/'+route,{method:'POST',headers:{'X-FX-Lab':'BG-L01'},
  keepalive:true,credentials:'omit',redirect:'error',signal:AbortSignal.timeout(10000)});
function finish(reason){
  if(closed)return;
  closed=true;
  running=false;
  clearInterval(watch);
  clearTimeout(deadline);
  if(reason)post(reason==='lost'?'lost':'stop').catch(()=>{});
  pad.className=reason?'failed':'good';
  pad.setAttribute('aria-disabled','true');
  cancel.hidden=right.hidden=true;
  left.textContent=reason?'Messung beendet':'Fertig · 5 von 5';
  get('focus').textContent=reason==='lost'?'Fokus verloren':reason?'Abgebrochen':'Fokus gehalten';
  get('prompt').textContent=reason==='lost'?'Das Prüffeld hat den Fokus verloren.':
    reason?'Keine vollständige Bestätigung. Bitte prüfen.':'Geschafft. Messung beendet.';
}
function check(){if(running && !focused())finish('lost');}
window.addEventListener('blur',()=>{if(running)finish('lost');});
window.addEventListener('pagehide',()=>{if(running)finish('lost');});
document.addEventListener('visibilitychange',check);
pad.addEventListener('blur',()=>{if(running)finish('lost');});
cancel.addEventListener('pointerdown',()=>finish('stop'));
cancel.addEventListener('click',()=>finish('stop'));
pad.addEventListener('click',async event=>{
  if(closed || waiting || !event.isTrusted)return;
  if(!focused())return finish('lost');
  const keyboard=event.detail===0 && !event.pointerType;
  const mouse=event.detail>0 && event.pointerType==='mouse';
  if(step===0){
    if(!mouse)return;
    running=true;
    watch=setInterval(check,50);
    deadline=setTimeout(()=>finish('stop'),119000);
    cancel.hidden=false;
  }else if(step===1 || step===3){
    if(!keyboard)return;
  }else if(!mouse || event.target!==(step===2?left:right))return;
  waiting=true;
  get('prompt').textContent='Rundlauf wird geprüft …';
  try{
    if((await post(routes[step])).status!==204)throw Error();
    check();
    if(closed)return;
    step++;
    get('bar').value=step;
    get('score').textContent=step+' von 5 Antworten';
    get('focus').textContent='Fokus im Prüffeld';
    if(step===5){
      await new Promise(resolve=>setTimeout(resolve,750));
      check();
      if(closed)return;
      if((await post('done')).status!==204)throw Error();
      return finish(null);
    }
    const split=step===2 || step===4;
    pad.className=split?'split':'';
    right.hidden=!split;
    left.className=step===2?'active':'';
    right.className=step===4?'active':'';
    left.textContent=split?'Links':'Leertaste';
    get('prompt').textContent=prompts[step];
    waiting=false;
  }catch{finish('error');}
});
