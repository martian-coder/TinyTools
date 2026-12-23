// stills: node shot.js <mode[:camera]> <out prefix> <theta,camT> ...
// a moving shot: node shot.js <mode[:camera]> <out.mp4> seq <seconds> <first theta> <degrees per second> [first frame] [last frame]
const {chromium}=require('playwright'),fs=require('fs'),http=require('http'),path=require('path');
(async()=>{const s=http.createServer((q,r)=>{const f=path.join(__dirname,decodeURIComponent(q.url.split('?')[0]));fs.readFile(f,(e,d)=>{r.writeHead(e?404:200,{'Content-Type':f.endsWith('.js')?'text/javascript':'text/html'});r.end(d)})}).listen(0);
const [mc,out,...P]=process.argv.slice(2),[m,cam]=mc.split(':'),b=await chromium.launch({args:['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist']}),p=await b.newPage({viewport:{width:1920,height:1080}});
p.on('console',e=>e.type()=='error'&&console.log(e.text()));p.on('pageerror',e=>console.log(String(e)));
await p.goto(`http://127.0.0.1:${s.address().port}/${m==='lap'?'lap.html':'cg.html'}?m=${m}${cam?'&cam='+cam:''}`);await p.waitForFunction('window.ready',null,{timeout:60000});
if(P[0]==='seq'){const[sec,a0,w,f0,f1]=P.slice(1).map(Number),n=Math.round(sec*24),A=f0||0,Z=isNaN(f1)?n:f1,ff=require('child_process').spawn('ffmpeg',['-y','-v','error','-f','mjpeg','-r','24','-i','-','-c:v','libx264','-preset','veryfast','-crf','8','-pix_fmt','yuv420p','-vf','scale=out_color_matrix=bt709:out_range=tv','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709',out],{stdio:['pipe','inherit','inherit']});
 const t0=Date.now();for(let i=A;i<Z;i++){const u=await p.evaluate(([a,k])=>{window.pose(a,k);return document.querySelector('canvas').toDataURL('image/jpeg',.97)},[a0+w*i/24,i/(n-1)]);if(!ff.stdin.write(Buffer.from(u.split(',')[1],'base64')))await new Promise(r=>ff.stdin.once('drain',r));if(i%48==0)console.log(m,i,Math.round((Date.now()-t0)/1000)+'s')}
 ff.stdin.end();await new Promise(r=>ff.on('close',r));console.log(out,'done')}
else for(let i=0;i<P.length;i++){const[a,k]=P[i].split(',').map(Number),t=Date.now();const u=await p.evaluate(([a,k])=>{window.pose(a,k);return document.querySelector('canvas').toDataURL('image/png')},[a,k]);fs.writeFileSync(`${out}_${i}.png`,Buffer.from(u.split(',')[1],'base64'));console.log(m,i,Date.now()-t,'ms')}
await b.close();s.close()})();
