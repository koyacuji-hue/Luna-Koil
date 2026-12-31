import {DatabaseSync} from 'node:sqlite'
import {createServer} from 'node:http'
import {readFileSync,mkdirSync} from 'node:fs'
import {randomUUID} from 'node:crypto'
import {spawn} from 'node:child_process'
import {promisify} from 'node:util'
import {execFile} from 'node:child_process'
import {join} from 'node:path'
import assert from 'node:assert/strict'

const test=process.argv.includes('--test')
const dir=join(process.env.LOCALAPPDATA,'LunaKoil')
if(!test) mkdirSync(dir,{recursive:true})
if(!process.env.LUNA_SESSION)throw Error('Use Start-Luna.cmd')
const path=test?join(process.env.TEMP,'luna-'+randomUUID()+'.sqlite'):join(dir,'chat.sqlite')
let db=new DatabaseSync(path)
db.exec(`CREATE TABLE IF NOT EXISTS turns(id integer primary key, thread text, question text, answer text);
CREATE TABLE IF NOT EXISTS settings(id integer primary key,thread text,persona text,notes text)`)
db.prepare('INSERT OR IGNORE INTO settings VALUES(1,?,?,?)').run(randomUUID(),'You are Luna, a calm, precise and warm assistant. Address me as Sir. Help with coding and game development for Glitch Master Games.','')
function state(){
 const s=db.prepare('SELECT * FROM settings').get()
 s.history=db.prepare('SELECT question,answer FROM turns WHERE thread=? ORDER BY id DESC LIMIT 30').all(s.thread).reverse()
 return s
}
async function act({op,persona,notes,text}){
 const s=state()
 if(op==='new') db.prepare('UPDATE settings SET thread=?').run(randomUUID())
 else if(op==='save'){
  if([persona,notes].some(x=>typeof x!=='string'||x.length>600))throw Error()
  db.prepare('UPDATE settings SET persona=?, notes=?').run(persona,notes)
 }else if(op==='ask'){
  if(typeof text!=='string'||!text.trim()||text.length>1500)throw Error()
  const messages=[{role:'user',content:text}]
  let left=3500-text.length
  for(const t of s.history.reverse()){
   left-=t.question.length+t.answer.length
   if(left<0)break
   messages.unshift({role:'user',content:t.question},{role:'assistant',content:t.answer})
  }
  messages.unshift({role:'system',content:s.persona+'\nYou have text chat only. Never claim to have executed actions. Saved user notes:\n'+s.notes})
  const r=await fetch('http://127.0.0.1:18181/v1/chat/completions',{method:'POST',redirect:'error',signal:AbortSignal.timeout(120000),headers:{Authorization:'Bearer '+process.env.LUNA_SESSION,'Content-Type':'application/json'},body:JSON.stringify({model:'luna',messages,max_tokens:512,temperature:test?0:0.55,chat_template_kwargs:{enable_thinking:false}})})
  if(!r.ok)throw Error()
  const result=await r.json(), choice=result.choices[0]
  const answer=choice.message.content.trim()
  if(!answer)throw Error()
  if(test)console.log(result.timings?.predicted_n,result.timings?.predicted_per_second)
  db.prepare('INSERT INTO turns(thread,question,answer) VALUES(?,?,?)').run(s.thread,text,answer+(choice.finish_reason==='length'?' [response limit reached]':''))
 }else if(op!=='read')throw Error()
 return state()
}
const host='127.0.0.1', port=18182, origin='http://'+host+':'+port
const key=randomUUID()
let busy=false
const server=createServer(async(req,res)=>{
 res.setHeader('Cache-Control','no-store')
 res.setHeader('Content-Security-Policy',"default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'")
 if(req.headers.host!==host+':'+port)return res.writeHead(403).end()
 if(req.method==='GET'&&req.url==='/')return res.writeHead(200,{'Content-Type':'text/html; charset=utf-8'}).end(readFileSync(new URL('index.html',import.meta.url)))
 if(req.method!=='POST'||req.url!=='/api'||req.headers.origin!==origin||req.headers.authorization!==key)return res.writeHead(403).end()
 if(busy)return res.writeHead(409).end()
 busy=true
 try{
  let body=''
  req.setEncoding('utf8')
  for await(const chunk of req){body+=chunk;if(body.length>16000)throw Error()}
  const result=await act(JSON.parse(body));res.writeHead(200,{'Content-Type':'application/json'}).end(JSON.stringify(result))
 }catch{res.writeHead(400).end('null')}finally{busy=false}
})
server.listen(port,host,async()=>{
 if(!test){
  console.log('Luna running. Press Ctrl+C to stop.')
  spawn('rundll32.exe',['url.dll,FileProtocolHandler',origin+'/#'+key])
  return
 }
 try{
  assert.equal((await fetch('http://127.0.0.1:18181/v1/models')).status,401)
  const post=(obj,authorization=key)=>fetch(origin+'/api',{method:'POST',headers:{origin,authorization},body:JSON.stringify(obj)})
  assert.equal((await post({},'bad')).status,403)
  assert.match(await (await fetch(origin)).text(),/Luna/)
  const call=async obj=>(await post(obj)).json()
  assert.equal(await call({op:'ask',text:' '}),null)
  const profile=await call({op:'save',persona:'End each response with ZEN42.',notes:'The studio mascot is Maple.'})
  assert.equal(profile.notes,'The studio mascot is Maple.')
  const first=await call({op:'ask',text:'My project is called Aurora. Write a 100 word game pitch for it.'})
  assert.match(first.history[0].answer,/ZEN42/)
  const next=await call({op:'ask',text:'What is my project called?'})
  assert.match(next.history[1].answer,/Aurora/i)
  assert.equal((await call({op:'new'})).history.length,0)
  db.close()
  db=new DatabaseSync(path)
  assert.equal(state().notes,profile.notes)
  assert.equal(db.prepare('SELECT count(*) n FROM turns').get().n,2)
  const last=await call({op:'ask',text:'What is the studio mascot called?'})
  assert.match(last.history[0].answer,/Maple/i)
  if(process.argv.includes('--browser')){
   const edge=join(process.env['ProgramFiles(x86)'],'Microsoft/Edge/Application/msedge.exe')
   const {stdout}=await promisify(execFile)(edge,['--headless','--disable-gpu','--no-first-run','--disable-background-networking','--user-data-dir='+path+'-edge','--virtual-time-budget=3000','--dump-dom',origin+'/#'+key],{timeout:25000}).catch(()=>{throw Error('Headless Edge failed')})
   assert.ok(stdout.includes('<article class="user">What is the studio mascot called?</article>')&&stdout.includes('Maple'))
   console.log('Browser rendered saved chat')
  }
  console.log('PASS')
 }finally{server.close()}
})

