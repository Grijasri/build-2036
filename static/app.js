const $=s=>document.querySelector(s),app=$('#app');
const CAT={Students:'#123C7C',Farmers:'#1F7A4D',Women:'#B23A6B',"Senior Citizens":'#6B5B2E',Business:'#E8821E',Health:'#0F7C86'};
function h(t,a={},...k){const e=document.createElement(t);for(const[x,v]of Object.entries(a)){if(x==='on')for(const[ev,f]of Object.entries(v))e.addEventListener(ev,f);else if(x==='style')e.style.cssText=v;else e.setAttribute(x,v)}
 k.flat().forEach(c=>e.append(c instanceof Node?c:document.createTextNode(c??'')));return e}
function chakra(sz){const s='http://www.w3.org/2000/svg',v=document.createElementNS(s,'svg');v.setAttribute('viewBox','-50 -50 100 100');v.setAttribute('width',sz);v.setAttribute('height',sz);v.setAttribute('aria-hidden','true');
 const add=(t,o)=>{const e=document.createElementNS(s,t);for(const k in o)e.setAttribute(k,o[k]);v.append(e)};
 add('circle',{r:46,fill:'none',stroke:'#123C7C','stroke-width':3});add('circle',{r:6,fill:'#123C7C'});
 for(let i=0;i<24;i++){const a=i*15*Math.PI/180;add('line',{x1:Math.sin(a)*8,y1:-Math.cos(a)*8,x2:Math.sin(a)*45,y2:-Math.cos(a)*45,stroke:'#123C7C','stroke-width':1.6})}return v}
$('#logo').append(chakra(30));
async function api(m,u,b){try{const r=await fetch('/api'+u,{method:m,headers:{'Content-Type':'application/json','X-Requested-With':'fetch'},body:b?JSON.stringify(b):undefined});const j=await r.json();return j}catch(e){return{ok:false,error:{message:'Cannot reach the server. Check that the app is running and try again.'}}}}
const loading=()=>h('p',{role:'status'},'Loading…'),fail=j=>h('p',{role:'alert',class:'card',style:'--accent:#8a2c1b'},j.error.message);
const ICON={Likely:'✓',Not:'✕',Need:'?'};
const badge=s=>{const k=s.split(' ')[0];return h('span',{class:'badge s-'+k},h('span',{'aria-hidden':'true'},ICON[k]),s)};
const UNV=h('p',{class:'note'},'Unverified: this record is a draft and has not been checked against the official portal. Confirm every detail on the official site.');

const routes={
async '/'(){app.append(h('div',{class:'wm'},chakra(320)),h('h1',{},'Find government schemes you may qualify for'),
 h('p',{},'Tell us a little about yourself. We check your answers against scheme rules, list the documents you need and show how to apply on the official portal.'),
 h('a',{class:'btn',href:'#/assistant'},'Find My Schemes'),h('h2',{style:'margin-top:28px'},'Browse by category'),
 h('div',{class:'grid'},Object.keys(CAT).map(c=>h('a',{class:'tile',href:'#/results?category='+encodeURIComponent(c),style:'--accent:'+CAT[c]},c))),
 h('h2',{style:'margin-top:28px'},'How it works'),
 h('ol',{},h('li',{},'Answer a few short questions. You can skip any of them.'),h('li',{},'See each scheme marked likely eligible, not eligible or needs more information, with reasons.'),h('li',{},'Save schemes, tick off documents and follow the steps on the official portal.')))},

async '/assistant'(){
 const [qs,pf]=await Promise.all([api('GET','/questions'),api('GET','/profile')]);if(!qs.ok)return app.append(fail(qs));
 const st=await api('GET','/status');if(st.ok&&st.data.ai&&pf.data.consent&&!window.forceGuided)return aiChat();
 let profile=pf.data.profile,consent=pf.data.consent,asked=new Set(Object.keys(profile)),idx=0;
 const chat=h('div',{class:'chat card',role:'log','aria-live':'polite'}),side=h('aside',{id:'side',class:'card','aria-label':'Your profile'});
 const next=()=>qs.data.find(q=>!asked.has(q.field)&&!(q.skipped));
 const renderSide=()=>{side.replaceChildren(h('h2',{},'Your profile'),...qs.data.map(q=>{const id='p_'+q.field;const inp=q.type==='choice'?h('select',{id},h('option',{value:''},'Not given'),...q.options.map(o=>h('option',{value:o},o))):h('input',{id,type:q.type==='number'?'number':'text',maxlength:60});
  inp.value=profile[q.field]??'';inp.addEventListener('change',async()=>{const v=inp.value===''?null:q.type==='number'?Number(inp.value):inp.value;const j=await api('PUT','/profile',{[q.field]:v});if(j.ok){profile=j.data;asked.add(q.field)}else alert(j.error.message);renderSide()});
  return h('div',{},h('label',{for:id},q.text.replace(/\?$/,'')),inp)}),h('p',{class:'note'},'Never type Aadhaar, PAN, OTP or bank details here.'))};
 const say=t=>chat.append(h('p',{},t));
 const answer=async(q,v)=>{if(v===null){q.skipped=true;asked.add(q.field);say('You: Prefer not to say');return ask()}
  const j=await api('PUT','/profile',{[q.field]:v});if(!j.ok){say(j.error.message);return}
  profile=j.data;asked.add(q.field);say('You: '+v);renderSide();ask()};
 const ask=async()=>{const q=next();if(!q){say('Checking rules…');await new Promise(r=>setTimeout(r,300));
   chat.append(h('p',{},'Your profile is ready. Review it in the panel, then see your matches.'),h('a',{class:'btn',href:'#/results'},'See matching schemes'));return}
  const box=h('div',{});say(q.text);
  if(q.type==='choice')box.append(h('div',{class:'row'},q.options.map(o=>h('button',{class:'btn alt',on:{click:()=>answer(q,o)}},o))));
  else{const i=h('input',{type:q.type==='number'?'number':'text','aria-label':q.text,maxlength:60,min:q.min,max:q.max}),f=()=>{if(i.value!=='')answer(q,q.type==='number'?Number(i.value):i.value)};
   i.addEventListener('keydown',e=>{if(e.key==='Enter')f()});box.append(h('div',{class:'row'},i,h('button',{class:'btn',on:{click:f}},'Send')))}
  box.append(h('div',{class:'row',style:'margin-top:8px'},h('button',{class:'btn alt',on:{click:()=>answer(q,null)}},'Prefer not to say')));
  chat.append(box)};
 const start=()=>{chat.replaceChildren();say('Hello. I will ask a few short questions to find schemes that may suit you.');ask()};
 const consentBox=h('label',{style:'font-weight:400'},h('input',{type:'checkbox',on:{change:async e=>{const j=await api('POST','/consent',{consent:e.target.checked});if(j.ok){consent=j.data.consent;route()}}}}),' I agree to save my profile and saved schemes on this server, and to send my chat messages to the AI service when one is set up. If unticked, answers are kept only for this visit, saving is off and guided mode is used.');
 consentBox.firstChild.checked=consent;
 app.append(h('h1',{},'Assistant'),h('p',{class:'mode'},'Guided mode: a question form that runs the same rule checks as the AI would.'),
  h('div',{class:'row noprint'},consentBox),
  h('div',{class:'row noprint'},h('button',{class:'btn alt',on:{click:async()=>{await api('PUT','/profile',Object.fromEntries(qs.data.map(q=>[q.field,null])));profile={};asked.clear();qs.data.forEach(q=>delete q.skipped);renderSide();start()}}},'Restart'),h('button',{id:'drawerBtn',class:'btn alt',on:{click:()=>side.classList.toggle('open')}},'Edit profile')),
  h('div',{class:'layout'},chat,side));renderSide();start()},

async '/results'(q){
 const wrap=h('div',{}),list=h('div',{});let cat=q.get('category')||'';
 const s=h('input',{type:'search','aria-label':'Search schemes',placeholder:'Search by name'}),c=h('select',{'aria-label':'Category'},h('option',{value:''},'All categories'),...Object.keys(CAT).map(k=>h('option',{value:k},k)));c.value=cat;
 const load=async()=>{list.replaceChildren(loading());const j=await api('GET','/schemes?q='+encodeURIComponent(s.value)+'&category='+encodeURIComponent(c.value));list.replaceChildren();
  if(!j.ok)return list.append(fail(j));if(!j.data.length)return list.append(h('p',{class:'card'},'No schemes match. Clear the search or choose another category.'));
  j.data.forEach(x=>{const e=x.eligibility;const reasons=[...e.passed.map(r=>'Met: '+r),...e.failed.map(r=>'Not met: '+r),...e.missing.map(r=>'Need your '+r)];if(e.unverified)reasons.push('Rule not yet verified against the official source');
   list.append(h('div',{class:'card',style:'--accent:'+(CAT[x.category]||'#123C7C')},h('h3',{},h('a',{href:'#/scheme/'+x.id},x.name)),h('div',{class:'row'},h('span',{},x.category),badge(e.status)),h('p',{},x.benefit),h('ul',{},reasons.map(r=>h('li',{},r)))))})};
 s.addEventListener('input',()=>{clearTimeout(s.t);s.t=setTimeout(load,250)});c.addEventListener('change',load);
 app.append(h('h1',{},'Matching schemes'),h('div',{class:'row'},s,c),wrap,list);load()},

async '/scheme'(q,id){app.append(loading());const j=await api('GET','/schemes/'+id);app.replaceChildren();if(!j.ok)return app.append(fail(j));const x=j.data;
 const save=h('button',{class:'btn'+(x.saved?' alt':''),on:{click:async()=>{const r=await api(x.saved?'DELETE':'POST','/saved/'+id);if(!r.ok)return alert(r.error.message);x.saved=!x.saved;save.textContent=x.saved?'Remove from my checklist':'Save to my checklist';save.className='btn'+(x.saved?' alt':'')}}},x.saved?'Remove from my checklist':'Save to my checklist');
 app.append(h('a',{href:'#/results'},'Back to results'),h('h1',{},x.name),h('div',{class:'row'},h('span',{},x.category),badge(x.eligibility.status)),UNV,
  h('h2',{},'Overview'),h('p',{},x.overview),h('h2',{},'Benefits'),h('p',{},x.benefit),
  h('h2',{},'Eligibility'),x.rules.length?h('ul',{},x.rules.map(r=>h('li',{},(r.exclusion?'Excluded if: ':'')+r.label+(r.verified?'':' (unverified)')))):h('p',{},'No rules are recorded for this scheme. Check the official portal.'),
  h('h2',{},'Documents'),h('ul',{},x.documents.map(d=>h('li',{},d.name))),
  h('h2',{},'How to apply'),h('ol',{},x.steps.map(s=>h('li',{},s.text))),
  h('p',{},'Source: ',h('a',{href:x.source_url,rel:'noopener noreferrer',target:'_blank'},x.source_url),'. Last checked: '+(x.last_checked||'not yet checked')+'.'),
  h('div',{class:'row'},h('a',{class:'btn',href:x.official_url,rel:'noopener noreferrer',target:'_blank'},'Go to official portal'),save))},

async '/checklist'(){app.append(loading());const j=await api('GET','/saved');app.replaceChildren(h('h1',{},'My checklist'));
 if(!j.ok)return app.append(fail(j),h('a',{class:'btn',href:'#/assistant'},'Allow saving'));
 if(!j.data.length)return app.append(h('p',{class:'card'},'You have not saved any schemes yet.'),h('a',{class:'btn',href:'#/results'},'Browse schemes'));
 app.append(h('button',{class:'btn alt noprint',on:{click:()=>print()}},'Print'));
 j.data.forEach(s=>{const bar=h('i'),txt=h('span',{}),upd=()=>{const n=s.documents.filter(d=>d.done).length;bar.style.width=(s.documents.length?100*n/s.documents.length:0)+'%';txt.textContent=n+' of '+s.documents.length+' documents ready'};
  app.append(h('div',{class:'card',style:'--accent:'+(CAT[s.category]||'#123C7C')},h('h3',{},h('a',{href:'#/scheme/'+s.id},s.name)),txt,h('div',{class:'progress',role:'progressbar'},bar),
   h('ul',{style:'list-style:none;padding:0'},s.documents.map(d=>{const cb=h('input',{type:'checkbox',id:'d'+d.id,on:{change:async()=>{const r=await api('POST','/checklist',{document_id:d.id,done:cb.checked});if(r.ok){d.done=cb.checked;upd()}else{cb.checked=!cb.checked;alert(r.error.message)}}}});cb.checked=!!d.done;return h('li',{},cb,h('label',{for:'d'+d.id,style:'display:inline;font-weight:400'},' '+d.name))})),
   h('button',{class:'btn alt noprint',on:{click:async()=>{await api('DELETE','/saved/'+s.id);route()}}},'Remove')));upd()})},

async '/privacy'(){app.append(h('h1',{},'Privacy'),
 h('h2',{},'What is stored'),h('p',{},'Only if you tick the consent box in the assistant: your profile answers, saved schemes and ticked documents, linked to a random ID in a browser cookie. Without consent, answers stay in your session only.'),
 h('h2',{},'What goes to an AI service'),h('p',{},'If the site owner has set up an AI service and you tick the consent box, the messages you type in the assistant, and the scheme records it looks up for you, are sent to the Gemini API to write replies. Eligibility is decided by the rule engine, not the AI. Without consent, or if no AI service is set up, nothing is sent and guided mode is used.'),
 h('h2',{},'What we never ask for'),h('p',{},'Aadhaar, PAN, OTP or bank details. Do not type them anywhere in this app.'),
 h('h2',{},'Delete my data'),h('button',{class:'btn warn',on:{click:async()=>{if(!confirm('Delete your profile, saved schemes and checklist?'))return;const j=await api('DELETE','/data');out.textContent=j.ok?'Your data has been deleted.':j.error.message}}},'Delete my data'),h('p',{role:'status',id:'out'}));const out=$('#out')},
async '/admin'(){const box=h('div',{});app.append(h('h1',{},'Admin'),box);
 const F=[['name','Name'],['category','Category'],['benefit','Benefit'],['overview','Overview'],['official_url','Official URL'],['source_url','Source URL'],['last_checked','Last checked (YYYY-MM-DD)']];
 const form=(row,onSave,onDel)=>{const f=h('div',{class:'card'}),ins={};F.forEach(([k,l])=>{const id='a'+k+(row.id||'new');ins[k]=h('input',{id,style:'width:100%'});ins[k].value=row[k]||'';f.append(h('label',{for:id},l),ins[k])});
  const v=h('input',{type:'checkbox',id:'v'+(row.id||'new')});v.checked=!!row.verified;const msg=h('p',{role:'status'});
  f.append(h('label',{for:v.id,style:'font-weight:400'},v,' Verified against the official source'),h('div',{class:'row',style:'margin-top:8px'},
   h('button',{class:'btn',on:{click:async()=>{const b={verified:v.checked?1:0};F.forEach(([k])=>b[k]=ins[k].value);const j=await onSave(b);msg.textContent=j.ok?'Saved.':j.error.message;if(j.ok&&!row.id)show()}}},row.id?'Save changes':'Add scheme'),
   onDel?h('button',{class:'btn warn',on:{click:async()=>{if(confirm('Delete this scheme and its rules, documents and steps?')){await onDel();show()}}}},'Delete'):''),msg);return f};
 const SPEC={rules:[['label','Label','text'],['field','Profile field','select',['age','state','gender','occupation','income']],['op','Operator','select',['min','max','equals','in_list','boolean']],['value','Value as JSON: 18, "Farmer", ["A","B"] or true','text'],['group_id','Group number','number'],['group_logic','Group logic','select',['AND','OR']],['is_exclusion','Exclusion: a match disqualifies','check'],['verified','Verified against the official source','check']],
  documents:[['name','Document','text'],['verified','Verified against the official source','check']],steps:[['step_no','Step number','number'],['text','Instruction','text'],['verified','Verified against the official source','check']]};
 const TITLE={rules:'Eligibility rules',documents:'Documents',steps:'Application steps'};
 const rowForm=(kind,sid,row,reload)=>{const f=h('div',{class:'card',style:'margin-left:8px'}),ins={},id=row.id||0,msg=h('p',{role:'status'});
  SPEC[kind].forEach(([k,l,t,o])=>{const iid=kind+k+id+'_'+sid;const i=t==='select'?h('select',{id:iid},...o.map(x=>h('option',{value:x},x))):h('input',{id:iid,type:t==='check'?'checkbox':t==='number'?'number':'text',style:t==='text'?'width:100%':''});
   if(t==='check')i.checked=!!row[k];else if(row[k]!==undefined)i.value=row[k];else if(t==='number')i.value=k==='group_id'?0:1;
   ins[k]=[i,t];f.append(h('label',{for:iid,style:t==='check'?'font-weight:400':''},l),i)});
  const body=()=>{const b={};if(!id)b.scheme_id=sid;for(const k in ins){const[i,t]=ins[k];let v=t==='check'?+i.checked:t==='number'?Number(i.value):i.value;if(kind==='rules'&&k==='value'){try{v=JSON.parse(v)}catch{}}b[k]=v}return b};
  f.append(h('div',{class:'row',style:'margin-top:8px'},h('button',{class:'btn',on:{click:async()=>{const j=await api(id?'PUT':'POST','/admin/'+kind+(id?'/'+id:''),body());if(j.ok&&!id)return reload();msg.textContent=j.ok?'Saved.':j.error.message}}},id?'Save':'Add'),
   id?h('button',{class:'btn warn',on:{click:async()=>{if(confirm('Delete this item?')){await api('DELETE','/admin/'+kind+'/'+id);reload()}}}},'Delete'):''),msg);return f};
 const subs=sid=>{const d=h('details',{style:'margin-bottom:16px'}),body=h('div',{});d.append(h('summary',{},'Rules, documents and steps'),body);
  const load=async()=>{body.replaceChildren(loading());const parts=[];for(const kind of['rules','documents','steps']){const j=await api('GET','/admin/'+kind+'?scheme_id='+sid);parts.push(h('h4',{},TITLE[kind]));if(!j.ok){parts.push(fail(j));continue}j.data.forEach(r=>parts.push(rowForm(kind,sid,r,load)));parts.push(h('p',{},'Add new'),rowForm(kind,sid,{},load))}body.replaceChildren(...parts)};
  d.addEventListener('toggle',()=>{if(d.open&&!body.childNodes.length)load()});return d};
 const show=async()=>{box.replaceChildren(loading());const j=await api('GET','/admin/schemes');box.replaceChildren();
  if(!j.ok){const u=h('input',{id:'au',autocomplete:'username'}),p=h('input',{id:'ap',type:'password',autocomplete:'current-password'}),m=h('p',{role:'alert'});
   return box.append(h('div',{class:'card'},h('label',{for:'au'},'Username'),u,h('label',{for:'ap'},'Password'),p,h('div',{style:'margin-top:8px'},h('button',{class:'btn',on:{click:async()=>{const r=await api('POST','/admin/login',{username:u.value,password:p.value});r.ok?show():m.textContent=r.error.message}}},'Log in')),m))}
  box.append(h('button',{class:'btn alt',on:{click:async()=>{await api('POST','/admin/logout');show()}}},'Log out'),h('h2',{},'Add scheme'),form({},b=>api('POST','/admin/schemes',b)),h('h2',{},'Schemes'));
  j.data.forEach(s=>box.append(h('h3',{},s.name),form(s,b=>api('PUT','/admin/schemes/'+s.id,b),()=>api('DELETE','/admin/schemes/'+s.id)),subs(s.id)))};show()}
};
function aiChat(){
 const log=h('div',{class:'chat card',role:'log','aria-live':'polite'}),inp=h('input',{type:'text',maxlength:500,'aria-label':'Message',style:'flex:1;min-width:0'}),st=h('p',{role:'status'}),quick=h('div',{class:'row noprint',style:'margin:8px 0'});
 const add=(who,t)=>log.append(h('p',{},h('strong',{},who+': '),t));
 const send=async()=>{const m=inp.value.trim();if(!m)return;inp.value='';quick.replaceChildren();add('You',m);st.textContent='Thinking…';const j=await api('POST','/chat',{message:m});
  if(!j.ok){st.textContent='';return add('Error',j.error.message)}
  if(j.data.mode==='guided'){window.forceGuided=true;alert(j.data.reason);return route()}
  st.textContent=j.data.steps.length?j.data.steps.join(' · '):'';add('Assistant',j.data.reply);(j.data.quick||[]).forEach(q=>quick.append(h('button',{class:'btn alt',on:{click:()=>{inp.value=q;send()}}},q)))};
 inp.addEventListener('keydown',e=>{if(e.key==='Enter')send()});
 add('Assistant','Hello. Tell me what you need help with, for example "I am a farmer looking for support".');
 ['I am a student','I am a farmer','I run a small business','I need health cover'].forEach(q=>quick.append(h('button',{class:'btn alt',on:{click:()=>{inp.value=q;send()}}},q)));
 app.append(h('h1',{},'Assistant'),h('p',{class:'mode'},'AI mode: answers come from the scheme database and the rule engine. Eligibility is never decided by the AI.'),
  h('p',{class:'note'},'Never type Aadhaar, PAN, OTP or bank details. Your messages are sent to the AI service.'),log,quick,
  h('div',{class:'row noprint'},inp,h('button',{class:'btn',on:{click:send}},'Send')),st,
  h('div',{class:'row noprint',style:'margin-top:10px'},h('button',{class:'btn alt',on:{click:async()=>{await api('POST','/chat/reset');route()}}},'Restart'),
   h('button',{class:'btn alt',on:{click:()=>{window.forceGuided=true;route()}}},'Use guided form instead'),h('a',{class:'btn alt',href:'#/results'},'See matching schemes')))}
async function route(){const[p,qs]=(location.hash.slice(1)||'/').split('?'),parts=p.split('/'),key='/'+parts[1],id=parts[2];
 app.replaceChildren();document.querySelectorAll('nav a').forEach(a=>a.removeAttribute('aria-current'));
 const nav=document.querySelector('nav a[href="#'+key+'"]');if(nav)nav.setAttribute('aria-current','page');
 const f=routes[key]||(()=>app.append(h('p',{},'Page not found.'),h('a',{href:'#/'},'Go home')));await f(new URLSearchParams(qs||''),id);app.focus();scrollTo(0,0)}
addEventListener('hashchange',route);route();
