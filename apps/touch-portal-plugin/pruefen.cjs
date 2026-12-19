'use strict';
const {query,folder}=require('./fxtest/core.cjs');
async function check(){
 const dir=folder(),cards=await query(dir,'discord.cards'),audio=await query(dir,'discord.status');
 if(!cards.reply||!audio.reply)throw Error('Keine vollständige Rückmeldung');
 const {connected,voice,count,slots}=cards;
 const good=connected==='Connected'&&voice===audio.values.voice&&slots.every(s=>s.ok)&&(!count||voice==='Yes');
 console.log('Discord '+connected+' | Sprachkanal '+voice+' | Weitere Personen '+count+' | Mute '+audio.values.mic+' | Deafen '+audio.values.deaf);
 for(const s of slots)console.log('Platz '+s.slot+' · '+(s.occupied?'belegt':'leer')+' · '+(s.matches?'Liste stimmt':'abweichende ID')+' · Name '+(s.hasName?'ja':'nein')+' · Bild '+s.image+' · spricht '+(s.speaking?'ja':'nein')+' · '+(s.ok?'OK':'prüfen'));
 if(!good)process.exitCode=1;
}
check().catch(()=>{console.error('Keine vollständige Antwort. Brücke und Ereignisse prüfen.');process.exitCode=2})
