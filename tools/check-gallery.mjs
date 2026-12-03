// Local browser QA. No npm packages; Node's standard WebSocket/CDP APIs.
import {spawn} from 'node:child_process';
import {once} from 'node:events';
import fs from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..');
const pause=ms=>new Promise(r=>setTimeout(r,ms));
const server=spawn('/usr/bin/python3',[path.join(root,'gallery/server.py')],{stdio:['ignore','pipe','pipe']});
let chrome,ws;const errors=[],checks=[];
try {
  const chunk=await once(server.stdout,'data');
  const url=chunk[0].toString().match(/http:\/\/127\.0\.0\.1:\d+\/#token=[^\s]+/)[0];
  chrome=spawn('chromium',['--headless','--no-sandbox','--disable-gpu','--disable-dev-shm-usage','--hide-scrollbars','--no-first-run','--disable-background-networking','--remote-debugging-port=9237','--remote-allow-origins=*','--user-data-dir=/tmp/interstellar-gallery-qa-'+process.pid,'about:blank'],{stdio:'ignore'});
  let tabs;
  for(let i=0;i<60;i++) {try {tabs=await (await fetch('http://127.0.0.1:9237/json/list')).json();if(tabs.length)break;}catch{} await pause(200);}
  if(!tabs?.length)throw new Error('Headless browser did not start');
  ws=new WebSocket(tabs.find(t=>t.type==='page').webSocketDebuggerUrl);
  await once(ws,'open');
  let id=0;const pending=new Map();
  ws.onmessage=event=>{const m=JSON.parse(event.data);if(m.id&&pending.has(m.id)){const [resolve,reject]=pending.get(m.id);pending.delete(m.id);m.error?reject(new Error(m.error.message)):resolve(m.result);}if(m.method==='Runtime.exceptionThrown')errors.push(m.params.exceptionDetails.text);};
  const call=(method,params={})=>new Promise((resolve,reject)=>{const n=++id;pending.set(n,[resolve,reject]);ws.send(JSON.stringify({id:n,method,params}));});
  const evaluate=async expression=>(await call('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true})).result.value;
  const capture=async(name,full=true)=>{const {cssContentSize}=await call('Page.getLayoutMetrics');const result=await call('Page.captureScreenshot',{format:'png',captureBeyondViewport:true,...(full?{clip:{x:0,y:0,width:cssContentSize.width,height:cssContentSize.height,scale:1}}:{})});await fs.writeFile(path.join(root,'previews',name),Buffer.from(result.data,'base64'));};
  await call('Page.enable');await call('Runtime.enable');
  await call('Emulation.setDeviceMetricsOverride',{width:1440,height:1100,deviceScaleFactor:1,mobile:false});
  await call('Page.navigate',{url});
  for(let i=0;i<100;i++){if(await evaluate('document.querySelectorAll(".wallpaper").length===8'))break;await pause(100);}
  const assert=(value,label)=>{if(!value)throw new Error(label);checks.push(label);};
  assert(await evaluate('document.querySelectorAll(".wallpaper").length===8'),'Initial collection renders eight frames');
  for(const slug of ['gargantua','endurance','millers-planet','tesseract']){
    await evaluate(`selectEnvironment(${JSON.stringify(slug)})`);await pause(450);
    await evaluate('Promise.all([...document.images].map(i=>i.decode().catch(()=>{})))');
    assert(await evaluate('document.querySelectorAll(".wallpaper").length===8'),slug+' filter: eight frames');
    assert(await evaluate('document.documentElement.scrollWidth===innerWidth'),slug+' desktop: no horizontal overflow');
    await capture('gallery-'+slug+'.png');
  }
  await evaluate('selectEnvironment("gargantua")');await pause(300);await capture('gallery-desktop.png');
  await evaluate('document.getElementById("all").click()');
  assert(await evaluate('document.querySelectorAll(".wallpaper").length===32'),'All frames: 32 images');
  await evaluate('selectEnvironment("tesseract");document.querySelectorAll(".wallpaper")[4].click();document.getElementById("fullscreen").click()');
  assert(await evaluate('document.getElementById("preview").open'),'Full artwork preview opens');
  await evaluate('document.getElementById("close-preview").click()');
  assert(await evaluate('!document.getElementById("preview").open'),'Preview closes');
  await call('Emulation.setDeviceMetricsOverride',{width:390,height:844,deviceScaleFactor:2,mobile:true});
  for(const slug of ['gargantua','endurance','millers-planet','tesseract']){
    await evaluate(`selectEnvironment(${JSON.stringify(slug)})`);await pause(300);
    assert(await evaluate('document.documentElement.scrollWidth===innerWidth'),slug+' mobile: no horizontal overflow');
  }
  await evaluate('selectEnvironment("gargantua")');await pause(300);await capture('gallery-mobile.png');
  assert(errors.length===0,'No browser JavaScript exceptions');
  const report={checks,exceptions:errors,desktop:[1440,1100],mobile:[390,844],capturedAt:new Date().toISOString()};
  await fs.writeFile(path.join(root,'docs/gallery-validation.json'),JSON.stringify(report,null,2)+'\n');
  console.log(JSON.stringify(report,null,2));
}finally{ws?.close();chrome?.kill('SIGTERM');server.kill('SIGTERM');}
