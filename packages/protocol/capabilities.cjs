'use strict';
const {name,version} = require('../../package.json');
const {z} = require('zod');
const schema = z.strictObject({});
const capability = {
  name:'get_capabilities', description:'Werkzeuge und Version dieses Servermodus ohne Gerätezugriff lesen.',
  inputSchema:z.toJSONSchema(schema),annotations:{readOnlyHint:true,openWorldHint:false}
};

function catalog(mode,source,definitions) {
  const tools = [...definitions,capability];
  function inspect(args) {
    const receivedAt = new Date().toISOString();
    if (!schema.safeParse(args).success) return {source,receivedAt,valid:false,error:'invalid-input'};
    return {source,receivedAt,valid:true,server:name,version,mode,connection:'untested',
      tools:tools.map(t=>({name:t.name,readOnly:t.annotations?.readOnlyHint===true}))};
  }
  return {tools,inspect};
}
module.exports = {catalog};
