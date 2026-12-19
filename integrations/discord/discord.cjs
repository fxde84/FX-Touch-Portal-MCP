'use strict';
const {crc32,deflateSync} = require('node:zlib');

// Ein grauer Pixel aus Testdaten. Es werden keine Bilder eingelesen.
function chunk(type,bytes) {
  const part = Buffer.concat([Buffer.from(type),bytes]);
  const out = Buffer.alloc(part.length+8);
  out.writeUInt32BE(bytes.length);
  part.copy(out,4);
  out.writeUInt32BE(crc32(part),part.length+4);
  return out;
}
const sample = Buffer.concat([Buffer.from('89504e470d0a1a0a','hex'),
  chunk('IHDR',Buffer.from('00000001000000010806000000','hex')),
  chunk('IDAT',deflateSync(Buffer.from([0,128,128,128,255]))),
  chunk('IEND',Buffer.alloc(0))]).toString('base64');

function cards(count=1) {
  const ids = Array.from({length:count},(_,i)=>String(9876543210+i));
  const values = {connected:'Connected',voice:'Yes',list:ids.join('|')};
  for (let i=0; i<6; i++) {
    values['id'+i] = ids[i] ?? '';
    values['nick'+i] = ids[i] ? 'PRIVATE_MARKER' : '';
    values['avatar'+i] = ids[i] ? sample : '';
    values['Speaking'+i] = i === 0 && ids[i] ? 'On' : 'Off';
  }
  return values;
}

const fixtures = {
  'discord.status': () => ({mic:'On',deaf:'Off',voice:'Yes'}),
  'discord.cards': () => cards()
};
const fields = {
  'discord.status': {mic:['On','Off'],deaf:['On','Off'],voice:['Yes','No']},
  'discord.cards': {connected:['Connected','Disconnected','unknown'],voice:['Yes','No'],
    count:'integer',slots:6,image:['empty','png','invalid']}
};
const cases = {
  D01: {
    profiles:Object.keys(fields),
    async run(read) {
      const cards = await read('discord.cards');
      const status = await read('discord.status');
      const checks = {
        connected:cards.connected === 'Connected',
        voice:cards.voice === 'Yes' && cards.voice === status.values.voice,
        audio:status.values.mic === 'On' && status.values.deaf === 'Off',
        slots:cards.count === 1 && cards.slots.every((s,i)=>s.ok && s.occupied === (i===0))
      };
      const firstDeviation = Object.keys(checks).find(key=>!checks[key]) ?? null;
      return {outcome:firstDeviation ? 'mismatch' : 'passed',checks,firstDeviation,
        observations:[cards,status],independent:false};
    }
  }
};
module.exports = {fixtures,cards,fields,cases,version:'r002'};
