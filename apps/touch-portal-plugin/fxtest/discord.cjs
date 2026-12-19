'use strict';

// Nur dieser Decoder sieht die Rohfelder. Keine Personendaten im Ergebnis.
const special = {list:'@list'};
for (let i=0; i<6; i++) {
  special['id'+i] = '@id';
  special['nick'+i] = '@nick';
  special['avatar'+i] = '@png';
}
function cards(raw) {
  const invalid = field => ({error:'invalid-state',field});
  const list = ['', '<None>'].includes(raw.list) ? [] : raw.list.split('|');
  const valid = value => /^\d{1,22}$/.test(value);
  if (!list.every(valid) || new Set(list).size !== list.length) return invalid('list');
  const slots = [];
  for (let i=0; i<6; i++) {
    const id = raw['id'+i], nick = raw['nick'+i], pic = raw['avatar'+i];
    const speaking = raw['Speaking'+i] === 'On';
    if (id && !valid(id)) return invalid('id'+i);
    if (nick.length > 128) return invalid('nick'+i);
    let image = 'empty';
    if (pic) {
      const bytes = Buffer.from(pic,'base64');
      image = bytes.length >= 45 && bytes.toString('base64') === pic &&
        bytes.subarray(0,8).toString('hex') === '89504e470d0a1a0a' &&
        bytes.subarray(-12).toString('hex') === '0000000049454e44ae426082' ? 'png' : 'invalid';
    }
    const occupied = !!id, hasName = !!nick.trim(), matches = id === (list[i] || '');
    slots.push({slot:i+1,occupied,hasName,image,speaking,matches,
      ok:matches && (occupied ? hasName && image === 'png' : !hasName && !pic && !speaking)});
  }
  return {connected:raw.connected || 'unknown',voice:raw.voice,count:list.length,slots};
}
module.exports = {
  'discord.status': {},
  'discord.target': {change:true},
  'discord.return': {change:true},
  'discord.cards': {special,decode:cards}
};
