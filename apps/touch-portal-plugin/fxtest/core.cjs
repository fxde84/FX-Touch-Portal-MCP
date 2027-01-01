'use strict';
const fs=require('node:fs'), path=require('node:path'), net=require('node:net');
const {randomBytes}=require('node:crypto');
const {base}=require('./catalog.cjs');
const orientation=require('./orientation.cjs');
const {profiles}=base;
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
    let i;
    while((i=buf.indexOf('\n'))>=0){
      if(Buffer.byteLength(buf.slice(0,i))>limit)return socket.destroy();
      const line=buf.slice(0,i).trim();buf=buf.slice(i+1);
      if(!line)continue;
      let obj;
      try{obj=JSON.parse(line)}catch{return socket.destroy()}
      if(!obj||typeof obj!=='object')return socket.destroy();
      handle(obj);
    }
    if(Buffer.byteLength(buf)>limit)return socket.destroy();
  });
}
function send(s,p,beforeWrite){
  const line=JSON.stringify(p)+'\n';
  beforeWrite?.();
  s.write(line);
}
function bridge(dir,port=12136,timeout=6000,{catalog=base,diagnostics=false,readOnly=false}={}){
  const {profiles,evaluate}=catalog;
  fs.mkdirSync(dir,{recursive:true});
  const secret=key(),tp=net.connect(port,'127.0.0.1');
  let active=null,ready=false,closed=false;
  const clients=new Set();
  const observer=orientation.createObserver();
  function finish(data){
    if(!active)return;
    const {socket,timer}=active;active=null;
    clearTimeout(timer);
    socket.end(JSON.stringify(data)+'\n');
  }
  const server=net.createServer(socket=>{
    clients.add(socket);
    socket.on('close',()=>{
      clients.delete(socket);
      if(active?.socket===socket){
        clearTimeout(active.timer);
        active=null;
      }
    }).on('error',()=>{}).setTimeout(timeout+1500,()=>socket.destroy());
    let used=false;
    lines(socket,1024,request=>{
      if(used||request.secret!==secret)return socket.destroy();
      used=true;
      const reject=error=>socket.end(JSON.stringify({error})+'\n');
      if(request.name===orientation.profile){
        if(Object.keys(request).length!==3 || !['phone','tablet'].includes(request.device)){
          return reject('invalid-input');
        }
        return socket.end(JSON.stringify(observer.read(request.device))+'\n');
      }
      if(request.name==='orientation.assign'){
        if(readOnly)return reject('permission-denied');
        if(Object.keys(request).length!==4 || !observer.assign(request.phone,request.tablet)){
          return reject('invalid-input');
        }
        return socket.end('{"assigned":true}\n');
      }
      if(Object.keys(request).some(k=>!['name','secret','confirm'].includes(k)))return reject('unknown');
      const name=request.name;
      if(name==='health')return socket.end('{"paired":true}\n');
      if(typeof name!=='string'||!Object.hasOwn(profiles,name))return reject('unknown');
      if(readOnly&&profiles[name].change)return reject('permission-denied');
      if(profiles[name].change&&request.confirm!==true)return reject('confirm-required');
      if(active)return reject('busy');
      const ref=ids(name),ticket=key();
      active={socket,name,ticket,ref,timer:setTimeout(()=>{
        finish({error:diagnostics&&active?.stale?'stale-ticket':'timeout'});
      },timeout)};
      send(tp,{type:'triggerEvent',eventId:ref.event,states:{[ref.ticket]:ticket}});
    });
  });
  server.maxConnections=8;
  function stop(){
    if(closed)return;
    closed=true;observer.reset();finish({error:'disconnected'});
    for(const c of clients)if(!c.writableEnded)c.destroy();
    server.close();tp.destroy();
    try{if(JSON.parse(fs.readFileSync(session(dir))).secret===secret)fs.unlinkSync(session(dir))}catch{}
  }
  server.on('error',stop);
  tp.on('error',stop).on('close',stop).setTimeout(5000,stop);
  tp.once('connect',()=>send(tp,{type:'pair',id}));
  lines(tp,8388608,msg=>{
    if(closed)return;
    if(msg.type==='closePlugin')return stop();
    if(msg.type==='info'){
      observer.reset();
      if((msg.status!==undefined && msg.status!=='paired') ||
         (msg.pluginId!==undefined && msg.pluginId!==id))return stop();
      if(ready)return;
      ready=true;tp.setTimeout(0);
      server.listen(0,'127.0.0.1',()=>{
        if(closed)return server.close();
        const tmp=session(dir)+'.'+key();
        fs.writeFileSync(tmp,JSON.stringify({port:server.address().port,secret}),{flag:'wx',mode:0o600});
        fs.renameSync(tmp,session(dir));
      });
      return;
    }
    if(!ready)return;
    if(msg.type==='action' && msg.actionId===orientation.actionId){
      observer.observe(msg);
      return;
    }
    if(!active||msg.type!=='action'||msg.actionId!==active.ref.action||!Array.isArray(msg.data))return;
    const {ref,name,ticket}=active;
    const ticketField=ref.field('ticket');
    if(!msg.data.some(entry=>entry?.id===ticketField&&entry.value===ticket)){
      active.stale=true;
      return;
    }
    const keys=Object.keys(profiles[name].fields);
    if(msg.data.length>keys.length+1)return finish({error:'invalid-state'});
    const values=new Map();
    for(const entry of msg.data){
      if(!entry||typeof entry.id!=='string'||values.has(entry.id)){
        return finish({error:'invalid-state'});
      }
      values.set(entry.id,entry.value);
    }
    const value=k=>values.get(ref.field(k));
    if([...values.keys()].some(field=>field!==ref.field('ticket')&&!keys.some(k=>ref.field(k)===field))){
      return finish({error:'invalid-state'});
    }
    finish(evaluate(name,value));
  });
  return stop;
}
function query(dir,name,confirm=false,signal,expected,beforeWrite){
  return requestLocal(dir,{name,confirm},signal,expected,beforeWrite);
}
function readOrientation(dir,device,signal){
  return requestLocal(dir,{name:orientation.profile,device},signal);
}
function assignOrientation(dir,phone,tablet,expected){
  return requestLocal(dir,{name:'orientation.assign',phone,tablet},undefined,expected);
}
function requestLocal(dir,request,signal,expected,beforeWrite){
  return new Promise((resolve,reject)=>{
    signal?.throwIfAborted();
    const {secret,port}=JSON.parse(fs.readFileSync(session(dir)));
    if(expected&&(expected.secret!==secret||expected.port!==port))throw Error('session');
    if(typeof secret!=='string'||!/^[a-f0-9]{48}$/.test(secret)||!Number.isInteger(port)||port<1||port>65535)throw Error('session');
    const s=net.connect(port,'127.0.0.1',()=>{
      if(s.destroyed||signal?.aborted)return;
      try{
        send(s,{secret,...request},beforeWrite);
      }catch(error){
        s.destroy(error);
      }
    });
    const cancel=()=>s.destroy(Error('cancelled'));
    signal?.addEventListener('abort',cancel,{once:true});
    s.once('close',()=>signal?.removeEventListener('abort',cancel));
    s.on('error',reject).on('close',()=>reject(Error('closed'))).setTimeout(8500,()=>s.destroy());
    lines(s,4096,result=>{resolve(result);s.destroy()});
  });
}
module.exports={bridge,query,profiles,ids,id,folder,session,readOrientation,assignOrientation};
if(require.main===module)bridge(folder());
