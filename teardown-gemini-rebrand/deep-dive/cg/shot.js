// node shot.js <mode> <out prefix> <theta,camT> ...
const {chromium}=require('playwright'),fs=require('fs'),http=require('http'),path=require('path');
(async()=>{const s=http.createServer((q,r)=>{const f=path.join(__dirname,decodeURIComponent(q.url.split('?')[0]));fs.readFile(f,(e,d)=>{r.writeHead(e?404:200,{'Content-Type':f.endsWith('.js')?'text/javascript':'text/html'});r.end(d)})}).listen(0);
const [m,out,...P]=process.argv.slice(2),b=await chromium.launch({args:['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist']}),p=await b.newPage({viewport:{width:1920,height:1080}});
p.on('console',e=>e.type()=='error'&&console.log(e.text()));p.on('pageerror',e=>console.log(String(e)));
await p.goto(`http://127.0.0.1:${s.address().port}/cg.html?m=${m}`);await p.waitForFunction('window.ready',null,{timeout:60000});
for(let i=0;i<P.length;i++){const[a,k]=P[i].split(',').map(Number),t=Date.now();const u=await p.evaluate(([a,k])=>{window.pose(a,k);return document.querySelector('canvas').toDataURL('image/png')},[a,k]);fs.writeFileSync(`${out}_${i}.png`,Buffer.from(u.split(',')[1],'base64'));console.log(m,i,Date.now()-t,'ms')}
await b.close();s.close()})();
