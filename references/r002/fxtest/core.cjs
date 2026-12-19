'use strict';
const fs=require('node:fs'), path=require('node:path'), net=require('node:net');
const {randomBytes}=require('node:crypto');
const profiles=require('./profiles.json');
const id='de.fxde84.fxtest', key=()=>randomBytes(24).toString('hex');
const folder=()=>path.join(process.env.LOCALAPPDATA,'fx-tp-test');
const session=dir=>path.join(dir,'session.json');
function ids(name){
  const base=id+'.'+name;
  return {event:base+'.start',action:base+'.reply',ticket:base+'.ticket',field:k=>base+'.data.'+k};
}
function lines(socket,limit,handle){
  let buf='';
  socket.setEncoding('utf8');
  socket.on('data',chunk=>{
    buf+=chunk;
    if(buf.length>limit)return socket.destroy();
    let i;
    while((i=buf.indexOf('\n'))>=0){
      const line=buf.slice(0,i).trim();buf=buf.slice(i+1);
      if(!line)continue;
      let obj;
      try{obj=JSON.parse(line)}catch{return socket.destroy()}
      if(!obj||typeof obj!=='object')return socket.destroy();
      handle(obj);
    }
  });
}
function send(s,p){s.write(JSON.stringify(p)+'\n')}
function bridge(dir,port=12136,timeout=6000){
  fs.mkdirSync(dir,{recursive:true});
  const secret=key(),tp=net.connect(port,'127.0.0.1');
  let active=null,ready=false,closed=false;
  const clients=new Set();
  function finish(data){
    if(!active)return;
    const {socket,timer}=active;active=null;
    clearTimeout(timer);
    socket.end(JSON.stringify(data)+'\n');
  }
  const server=net.createServer(socket=>{
    clients.add(socket);
    socket.on('close',()=>clients.delete(socket)).on('error',()=>{}).setTimeout(timeout+1500,()=>socket.destroy());
    let used=false;
    lines(socket,1024,request=>{
      if(used||request.secret!==secret)return socket.destroy();
      used=true;
      const reject=error=>socket.end(JSON.stringify({error})+'\n');
      const name=request.name;
      if(name==='health')return socket.end('{"paired":true}\n');
      if(typeof name!=='string'||!Object.hasOwn(profiles,name))return reject('unknown');
      if(profiles[name].change&&request.confirm!==true)return reject('confirm-required');
      if(active)return reject('busy');
      const ref=ids(name),ticket=key();
      active={socket,name,ticket,ref,timer:setTimeout(()=>finish({error:'timeout'}),timeout)};
      send(tp,{type:'triggerEvent',eventId:ref.event,states:{[ref.ticket]:ticket}});
    });
  });
  server.maxConnections=8;
  function stop(){
    if(closed)return;
    closed=true;finish({error:'disconnected'});
    for(const c of clients)if(!c.writableEnded)c.destroy();
    server.close();tp.destroy();
    try{if(JSON.parse(fs.readFileSync(session(dir))).secret===secret)fs.unlinkSync(session(dir))}catch{}
  }
  server.on('error',stop);
  tp.on('error',stop).on('close',stop).setTimeout(5000,stop);
  tp.once('connect',()=>send(tp,{type:'pair',id}));
  lines(tp,8388608,msg=>{
    if(msg.type==='closePlugin')return stop();
    if(msg.type==='info'&&!ready){
      ready=true;tp.setTimeout(0);
      server.listen(0,'127.0.0.1',()=>{
        if(closed)return server.close();
        const tmp=session(dir)+'.'+key();
        fs.writeFileSync(tmp,JSON.stringify({port:server.address().port,secret}),{flag:'wx',mode:0o600});
        fs.renameSync(tmp,session(dir));
      });
      return;
    }
    if(!active||msg.type!=='action'||msg.actionId!==active.ref.action||!Array.isArray(msg.data))return;
    const {ref,name,ticket}=active,profile=profiles[name];
    const value=k=>msg.data.find(x=>x?.id===ref.field(k))?.value;
    if(value('ticket')!==ticket)return;
    if(name==='discord.cards'){
      const invalid=field=>finish({error:'invalid-state',field});
      const raw={};
      for(const [k,[label,state,...allowed]] of Object.entries(profile.fields)){
        const v=value(k);
        if(typeof v!=='string'||v.includes('${value:')||(!allowed[0].startsWith('@')&&!allowed.includes(v)))return invalid(k);
        raw[k]=v;
      }
      const list=['','<None>'].includes(raw.list)?[]:raw.list.split('|');
      const valid=id=>/^\d{1,22}$/.test(id);
      if(!list.every(valid))return invalid('list');
      const slots=[];
      for(let i=0;i<6;i++){
        const id=raw['id'+i],nick=raw['nick'+i],pic=raw['avatar'+i],speaking=raw['Speaking'+i]==='On';
        if(id&&!valid(id))return invalid('id'+i);
        if(nick.length>128)return invalid('nick'+i);
        let image='empty';
        if(pic){
          const bytes=Buffer.from(pic,'base64');
          image=bytes.length>=45&&bytes.toString('base64')===pic&&bytes.subarray(0,8).toString('hex')==='89504e470d0a1a0a'&&bytes.subarray(-12).toString('hex')==='0000000049454e44ae426082'?'png':'invalid';
        }
        const occupied=!!id,hasName=!!nick.trim(),matches=id===(list[i]||'');
        slots.push({slot:i+1,occupied,hasName,image,speaking,matches,ok:matches&&(occupied?hasName&&image==='png':!hasName&&!pic&&!speaking)});
      }
      return finish({name,reply:true,connected:raw.connected||'unknown',voice:raw.voice,count:list.length,slots});
    }
    const values={};
    for(const [k,[label,state,...allowed]] of Object.entries(profile.fields)){
      const v=value(k);
      if(!allowed.includes(v))return finish({error:'invalid-state',field:k});
      values[k]=v;
    }
    finish({name,reply:true,values,...(profile.change?{effect:'unverified'}:{})});
  });
  return stop;
}
function query(dir,name,confirm=false){
  return new Promise((resolve,reject)=>{
    const {secret,port}=JSON.parse(fs.readFileSync(session(dir)));
    if(!Number.isInteger(port)||port<1||port>65535)throw Error('session');
    const s=net.connect(port,'127.0.0.1',()=>send(s,{secret,name,confirm}));
    s.on('error',reject).on('close',()=>reject(Error('closed'))).setTimeout(8500,()=>s.destroy());
    lines(s,4096,result=>{resolve(result);s.destroy()});
  });
}
module.exports={bridge,query,profiles,ids,id,folder,session};
if(require.main===module)bridge(folder());
