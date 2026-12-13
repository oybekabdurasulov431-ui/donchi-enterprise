
const TOKEN=(Bun.env.BOT_TOKEN||"").trim();
const SECRET=(Bun.env.WEBHOOK_SECRET||"").trim();
const PUBLIC=(Bun.env.PUBLIC_BASE_URL||"").trim().replace(/\/+$/,"");
const LANDING=(Bun.env.LANDING_URL||"").trim();
const PORT=Number(Bun.env.PORT||3000);
let webhook={ok:false,error:"not checked",username:""};
const states=new Map();
const ADMIN_IDS=(Bun.env.ADMIN_IDS||"").split(",").map(v=>v.trim()).filter(v=>/^\d{5,17}$/.test(v));
const isAdmin=id=>ADMIN_IDS.includes(String(id));
let dbPromise=null;
async function storage(){
 if(!Bun.env.DATABASE_URL)throw Error("DATABASE_URL unavailable");
 if(!dbPromise)dbPromise=(async()=>{
  const db=new Bun.SQL(Bun.env.DATABASE_URL);
  await db.unsafe("CREATE TABLE IF NOT EXISTS mezon_bot_leads_v2 (id BIGSERIAL PRIMARY KEY, telegram_user_id BIGINT NOT NULL, full_name TEXT NOT NULL, shop_name TEXT NOT NULL, shop_type TEXT NOT NULL, phone TEXT NOT NULL, location TEXT, created_at TIMESTAMPTZ NOT NULL DEFAULT NOW())");
  await db.unsafe("ALTER TABLE mezon_bot_leads_v2 ADD COLUMN IF NOT EXISTS status TEXT NOT NULL DEFAULT 'new'");
  await db.unsafe("ALTER TABLE mezon_bot_leads_v2 ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()");
  await db.unsafe("CREATE TABLE IF NOT EXISTS mezon_bot_users (telegram_user_id BIGINT PRIMARY KEY, username TEXT, first_name TEXT NOT NULL DEFAULT '', last_name TEXT NOT NULL DEFAULT '', phone TEXT, start_count INTEGER NOT NULL DEFAULT 0, first_started_at TIMESTAMPTZ, last_started_at TIMESTAMPTZ, updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW())");
  await db.unsafe("CREATE INDEX IF NOT EXISTS idx_mezon_bot_users_started ON mezon_bot_users (last_started_at DESC)");
  await db.unsafe("ALTER TABLE mezon_bot_leads_v2 ADD COLUMN IF NOT EXISTS pro_request_key TEXT");
  await db.unsafe("CREATE UNIQUE INDEX IF NOT EXISTS mezon_bot_pro_request_key ON mezon_bot_leads_v2(pro_request_key)");
  await db.unsafe("CREATE TABLE IF NOT EXISTS mezon_bot_pro_preferences (telegram_user_id BIGINT PRIMARY KEY, language TEXT NOT NULL DEFAULT 'uz')");
  await db.unsafe("CREATE TABLE IF NOT EXISTS mezon_bot_pro_drafts (telegram_user_id BIGINT PRIMARY KEY, data TEXT NOT NULL, updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW())");
  await db.unsafe("CREATE TABLE IF NOT EXISTS mezon_bot_pro_support (id BIGSERIAL PRIMARY KEY, telegram_user_id BIGINT NOT NULL, question TEXT NOT NULL, created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(), update_id BIGINT UNIQUE)");
  await db.unsafe("CREATE TABLE IF NOT EXISTS mezon_bot_pro_videos (topic TEXT NOT NULL, language TEXT NOT NULL, file_id TEXT NOT NULL, media_kind TEXT NOT NULL, uploaded_by BIGINT NOT NULL, updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(), PRIMARY KEY(topic,language))");
  return db;
 })().catch(e=>{dbPromise=null;throw e});
 return dbPromise;
}
async function recordStart(user){
 const db=await storage();
 await db.unsafe("INSERT INTO mezon_bot_users (telegram_user_id,username,first_name,last_name,start_count,first_started_at,last_started_at) VALUES ($1,$2,$3,$4,1,NOW(),NOW()) ON CONFLICT (telegram_user_id) DO UPDATE SET username=EXCLUDED.username,first_name=EXCLUDED.first_name,last_name=EXCLUDED.last_name,start_count=mezon_bot_users.start_count+1,last_started_at=NOW(),updated_at=NOW()",[user.id,(user.username||"").slice(0,64)||null,(user.first_name||"").slice(0,100),(user.last_name||"").slice(0,100)]);
}
async function recordPhone(user,phone){
 const digits=String(phone||"").replace(/[^+0-9]/g,"");
 if(digits.replace(/\D/g,"").length<9||digits.length>22)throw Error("Invalid phone");
 const db=await storage();
 await db.unsafe("INSERT INTO mezon_bot_users (telegram_user_id,username,first_name,last_name,phone) VALUES ($1,$2,$3,$4,$5) ON CONFLICT (telegram_user_id) DO UPDATE SET username=EXCLUDED.username,first_name=EXCLUDED.first_name,last_name=EXCLUDED.last_name,phone=EXCLUDED.phone,updated_at=NOW()",[user.id,(user.username||"").slice(0,64)||null,(user.first_name||"").slice(0,100),(user.last_name||"").slice(0,100),digits]);
}
async function saveLead(uid,d){
 const db=await storage();
 const result=await db.unsafe("INSERT INTO mezon_bot_leads_v2 (telegram_user_id,full_name,shop_name,shop_type,phone,location) VALUES ($1,$2,$3,$4,$5,$6) RETURNING id",[uid,d.full_name,d.shop_name,d.shop_type,d.phone,d.location||null]);
 return result[0].id;
}
async function notifyAdmins(id,d){
 for(const admin of ADMIN_IDS){
  try{await send(Number(admin),"🆕 <b>MEZON yangi ariza #"+id+"</b>\n\n👤 "+esc(d.full_name)+"\n🏬 "+esc(d.shop_name)+"\n📦 "+esc(d.shop_type)+"\n📱 "+esc(d.phone)+"\n📍 "+esc(d.location||"Ko‘rsatilmagan"),leadButtons(id));}
  catch(err){console.warn("Admin notify failed:",String(err).slice(0,100))}
 }
}
const esc=s=>String(s||"").replace(/[&<>"]/g,x=>({"&":"&amp;","<":"&lt;",">":"&gt;"}[x]));
const leadStatuses={new:"🆕 Yangi",contacted:"📞 Aloqa qilindi",demo:"🎬 Demo belgilandi",won:"✅ Mijoz bo‘ldi",closed:"🚫 Yopildi"};
const leadButtons=(id)=>({inline_keyboard:[
 [{text:"📞 Aloqa",callback_data:"lead:"+id+":contacted"},{text:"🎬 Demo",callback_data:"lead:"+id+":demo"}],
 [{text:"✅ Mijoz",callback_data:"lead:"+id+":won"},{text:"🚫 Yopish",callback_data:"lead:"+id+":closed"}],
 [{text:"📋 Arizalar ro‘yxati",callback_data:"admin:leads"}]
]});
const adminHome=()=>({inline_keyboard:[
 [{text:"📋 So‘nggi arizalar",callback_data:"admin:leads"},{text:"📊 Statistika",callback_data:"admin:stats"}]
]});
async function adminLeads(id,editId){
 const db=await storage();
 const rows=await db.unsafe("SELECT id,full_name,shop_name,phone,status FROM mezon_bot_leads_v2 ORDER BY created_at DESC LIMIT 8");
 const title="📋 <b>MEZON CRM — so‘nggi arizalar</b>\n\n";
 if(!rows.length)return editId?editText(id,editId,title+"Hozircha ariza yo‘q.",adminHome()):send(id,title+"Hozircha ariza yo‘q.",adminHome());
 const body=rows.map(x=>"<b>#"+x.id+"</b> "+esc(x.full_name)+" — "+esc(x.shop_name)+"\n"+esc(x.phone)+" · "+(leadStatuses[x.status]||x.status)).join("\n\n");
 const markup={inline_keyboard:[...rows.slice(0,8).map(x=>[{text:"#"+x.id+" · "+x.shop_name.slice(0,23),callback_data:"admin:view:"+x.id}]),[{text:"📊 Statistika",callback_data:"admin:stats"}]]};
 return editId?editText(id,editId,title+body,markup):send(id,title+body,markup);
}
async function adminStats(id,editId){
 const db=await storage();
 const r=await db.unsafe("SELECT COUNT(*)::int AS total, COUNT(*) FILTER(WHERE status='new')::int AS fresh, COUNT(*) FILTER(WHERE status='won')::int AS won, COUNT(*) FILTER(WHERE created_at::date=CURRENT_DATE)::int AS today FROM mezon_bot_leads_v2");
 const users=await db.unsafe("SELECT COUNT(*)::int AS total FROM mezon_bot_users");
 const x=r[0],txt="👥 Foydalanuvchilar: "+users[0].total+"\n\n📊 <b>MEZON CRM — statistika</b>\n\n📋 Jami arizalar: <b>"+x.total+"</b>\n🆕 Yangi: <b>"+x.fresh+"</b>\n✅ Mijoz bo‘lgan: <b>"+x.won+"</b>\n📅 Bugun: <b>"+x.today+"</b>";
 return editId?editText(id,editId,txt,adminHome()):send(id,txt,adminHome());
}
async function adminLead(id,leadId,messageId){
 const db=await storage();
 const rows=await db.unsafe("SELECT id,full_name,shop_name,shop_type,phone,location,status FROM mezon_bot_leads_v2 WHERE id=$1",[leadId]);
 if(!rows[0])return send(id,"⚠️ Ariza topilmadi.");
 const x=rows[0],txt="📋 <b>Ariza #"+x.id+"</b>\n"+(leadStatuses[x.status]||x.status)+"\n\n👤 "+esc(x.full_name)+"\n🏬 "+esc(x.shop_name)+"\n📦 "+esc(x.shop_type)+"\n📱 "+esc(x.phone)+"\n📍 "+esc(x.location||"Ko‘rsatilmagan");
 return messageId?editText(id,messageId,txt,leadButtons(x.id)):send(id,txt,leadButtons(x.id));
}
async function api(method,data={}){
 if(!TOKEN)throw new Error("BOT_TOKEN not set");
 const r=await fetch("https://api.telegram.org/bot"+TOKEN+"/"+method,{
  method:"POST",headers:{"content-type":"application/json"},body:JSON.stringify(data),
  signal:AbortSignal.timeout(10000)
 });
 const j=await r.json();
 if(!r.ok||!j.ok)throw new Error("Telegram "+method+": "+String(j.description||r.status).slice(0,160));
 return j.result;
}

const menu=()=>{
 const rows=[
  [{text:"📋 Bepul demo so‘rash",callback_data:"demo"}],
  [{text:"✨ Imkoniyatlar",callback_data:"features"},{text:"💬 Bog‘lanish",callback_data:"contact"}],
  [{text:"🎯 MEZON Product Tour",callback_data:"tour"}],
  [{text:"📱 Telefon raqamimni ulashish (ixtiyoriy)",callback_data:"share_phone"}]
 ];
 if(/^https:\/\/[a-z0-9.-]+(?:\/.*)?$/i.test(LANDING))rows.push([{text:"🌐 Open MEZON Platform",url:LANDING}]);
 return {inline_keyboard:rows};
};
const send=(id,text,markup)=>api("sendMessage",{chat_id:id,text,parse_mode:"HTML",link_preview_options:{is_disabled:true},...(markup?{reply_markup:markup}:{})});
async function editText(id,messageId,text,markup){
 try{return await api("editMessageText",{chat_id:id,message_id:messageId,text,parse_mode:"HTML",link_preview_options:{is_disabled:true},...(markup?{reply_markup:markup}:{})})}
 catch(e){if(String(e).includes("message is not modified"))return;return send(id,text,markup)}
}
const welcome="👋 <b>MEZON — biznesingizni ishonchli boshqaring!</b>\n\nSavdo, ombor, kassa, qarzdorlik va hisobotlar — barchasi yagona boshqaruv platformasida.\n\n👇 <b>Qanday yordam bera olamiz?</b>";
const features="✨ <b>MEZON imkoniyatlari</b>\n\n🛒 <b>POS va savdo</b> — tezkor hisob-kitob\n📦 <b>Ombor</b> — mahsulot va qoldiq nazorati\n📒 <b>Qarz daftari</b> — qarz va to‘lovlar tarixi\n📊 <b>Hisobotlar</b> — biznes ko‘rsatkichlari\n🚚 <b>Yetkazib beruvchilar</b> — kirim va hisob-kitob\n\n💎 <i>Biznesingiz nazorati — bir joyda.</i>";
const contact="💬 <b>MEZON bilan bog‘lanish</b>\n\nSavolingiz bormi yoki platforma bilan tanishmoqchimisiz?\n\n📋 <b>Demo so‘rash</b> tugmasi orqali telefon raqamingizni qoldiring.";
const tourText="🎯 <b>MEZON — interaktiv tanishuv</b>\n\n🛒 <b>1. POS va Kassa</b> — savdoni rasmiylashtirish\n📦 <b>2. Ombor</b> — mahsulot va qoldiqni nazorat qilish\n📒 <b>3. Qarzlar</b> — mijoz to‘lovlari va tarixini ko‘rish\n📊 <b>4. Hisobotlar</b> — faoliyat natijalarini kuzatish\n\n👇 Batafsil ma’lumot uchun platformaning landing sahifasini oching."; 
const tourButtons=()=>({inline_keyboard:[...(LANDING.startsWith("https://")?[[{text:"🌐 Open MEZON Platform",url:LANDING}]]:[]),[{text:"⬅️ Bosh menyu",callback_data:"home"}]]});
const consentText="📋 <b>MEZON — bepul demo</b>\n\nSizdan ism-familiya, do‘kon nomi, telefon va ixtiyoriy manzil so‘raladi. Bu ma’lumotlar siz bilan bog‘lanish uchun ishlatiladi.\n\n🔐 <b>Davom etishga rozimisiz?</b>";
const consentButtons=()=>({inline_keyboard:[[{text:"✅ Roziman",callback_data:"agree"},{text:"❌ Bekor qilish",callback_data:"cancel"}]]});
const back=()=>({inline_keyboard:[[{text:"⬅️ Bosh menyu",callback_data:"home"}]]});
const start=id=>send(id,welcome,menu());
const phoneRequestText="📱 <b>Telefon raqamingizni ixtiyoriy ulashing</b>\n\nRaqam faqat sizning ruxsatingiz bilan saqlanadi va MEZON jamoasi demo bo‘yicha bog‘lanish uchun ishlatishi mumkin. Raqamni bermasangiz ham botdan foydalanishingiz mumkin.\n\n👇 Rozilik bildirsangiz, pastdagi tugmani bosing.";
const phoneRequestKeyboard={keyboard:[[{text:"📲 Telefon raqamimni ulashish",request_contact:true}],[{text:"❌ Telefon bermayman"}]],resize_keyboard:true,one_time_keyboard:true};
const keyboardRemove={remove_keyboard:true};
const questions=[
 ["full_name","👤 <b>1/5 — Ism va familiya</b>\n\nIsm-familiyangizni to‘liq kiriting.\n<i>Masalan: Ali Valiyev</i>"],
 ["shop_name","🏬 <b>2/5 — Do‘kon nomi</b>\n\nDo‘koningiz qanday nomlanadi?"],
 ["shop_type","📦 <b>3/5 — Faoliyat yo‘nalishi</b>\n\nMasalan: yem, metall yoki qurilish mollari savdosi."],
 ["phone","📱 <b>4/5 — Telefon raqami</b>\n\nSiz bilan bog‘lanish uchun telefon raqamingizni kiriting.\n<i>Masalan: +998901234567</i>"],
 ["location","📍 <b>5/5 — Manzil</b>\n\nDo‘koningiz manzilini yozing. Bu qadam ixtiyoriy — <b>O‘tkazish</b> deb yozishingiz mumkin."]
];
const fields=questions.map(x=>x[0]);
const short={full_name:"Ism-familiya",shop_name:"Do‘kon",shop_type:"Yo‘nalish",phone:"Telefon",location:"Manzil"};
function review(data){
 return "✅ <b>MEZON — demo arizangiz</b>\n\n"+
 "👤 <b>Ism:</b> "+esc(data.full_name)+"\n"+
 "🏬 <b>Do‘kon:</b> "+esc(data.shop_name)+"\n"+
 "📦 <b>Yo‘nalish:</b> "+esc(data.shop_type)+"\n"+
 "📱 <b>Telefon:</b> "+esc(data.phone)+"\n"+
 "📍 <b>Manzil:</b> "+esc(data.location||"Ko‘rsatilmagan")+"\n\n"+
 "✏️ Ma’lumotlarni tahrirlashingiz yoki arizani tasdiqlashingiz mumkin.";
}
const reviewButtons=()=>({inline_keyboard:[
 [{text:"✅ Tasdiqlash",callback_data:"confirm"},{text:"❌ Bekor qilish",callback_data:"cancel"}],
 [{text:"✏️ Ism",callback_data:"edit:full_name"},{text:"✏️ Do‘kon",callback_data:"edit:shop_name"}],
 [{text:"✏️ Yo‘nalish",callback_data:"edit:shop_type"},{text:"✏️ Telefon",callback_data:"edit:phone"}],
 [{text:"✏️ Manzil",callback_data:"edit:location"}]
]});
async function ask(id,step,messageId=null){
 const st=states.get(id);
 const rows=[];
 if(step===4)rows.push([{text:"⏭ Manzilni o‘tkazish",callback_data:"skip_location"}]);
 if(step>0&&!st?.editing)rows.push([{text:"⬅️ Oldingi bosqich",callback_data:"previous"}]);
 rows.push([{text:"❌ Bekor qilish",callback_data:"cancel"}]);
 const markup={inline_keyboard:rows};
 const original=messageId||st?.promptMessageId;
 const r=original?await editText(id,original,questions[step][1],markup):await send(id,questions[step][1],markup);
 if(st)st.promptMessageId=r?.message_id||original||null;
 return r;
}
async function showReview(id,st){
 const original=st?.promptMessageId;
 const r=original?await editText(id,original,review(st.data),reviewButtons()):await send(id,review(st.data),reviewButtons());
 if(st)st.promptMessageId=r?.message_id||original||null;
 return r;
}
async function handleMessage(m){
 if(!m?.from||m.chat?.type!=="private")return;
 const id=m.from.id,text=String(m.text||"").trim();
 if(text.startsWith("/start")){
   states.delete(id);
   try{await recordStart(m.from)}catch(err){console.warn("Start counter unavailable",String(err).slice(0,100))}
   return start(id);
 }
 if(text==="/cancel"){states.delete(id);return start(id)}
 if(m.contact&&m.contact.user_id===id){
   try{
     await recordPhone(m.from,m.contact.phone_number);
     await api("sendMessage",{chat_id:id,text:"✅ <b>Telefon raqamingiz saqlandi.</b>\n\nMEZON xizmatiga xush kelibsiz!",parse_mode:"HTML",reply_markup:keyboardRemove});
     return start(id);
   }catch(err){console.warn("Phone save failed",String(err).slice(0,100));return send(id,"⚠️ Raqam saqlanmadi. Keyinroq qayta urinib ko‘ring.")}
 }
 if(text==="❌ Telefon bermayman"){
   await api("sendMessage",{chat_id:id,text:"✅ Tushunarli. Raqam ulashish majburiy emas.",reply_markup:keyboardRemove});
   return start(id);
 }
 if(text==="/myid")return send(id,"🆔 <b>Sizning Telegram ID:</b> <code>"+id+"</code>\n\nAdmin panel uchun ushbu ID Railway'dagi ADMIN_IDS o‘zgaruvchisiga kiritiladi.");
 if(["/admin","/leads","/stats"].includes(text)){
  if(!isAdmin(id))return send(id,"🔒 Bu bo‘lim faqat tasdiqlangan administratorlar uchun.");
  try{
   if(text==="/leads")return await adminLeads(id);
   if(text==="/stats")return await adminStats(id);
   return send(id,"🛡 <b>MEZON — Admin CRM 360°</b>\n\nArizalarni ko‘rish, mijozlar holatini yangilash va statistikani nazorat qilish.",adminHome());
  }catch(err){console.error("CRM read failed:",String(err).slice(0,120));return send(id,"⚠️ CRM ma'lumotlari hozir ochilmadi. Qayta urinib ko‘ring.")}
 }
 if(text==="/demo")return send(id,consentText,consentButtons())
 if(text==="/delete"){
   states.delete(id);
   try{const db=await storage();await db.unsafe("DELETE FROM mezon_bot_leads_v2 WHERE telegram_user_id=$1",[id]);await db.unsafe("DELETE FROM mezon_bot_users WHERE telegram_user_id=$1",[id]);return send(id,"✅ Arizalaringiz va bot foydalanuvchi profilingiz o‘chirildi.",menu())}
   catch(err){console.warn("Delete failed",String(err).slice(0,80));return send(id,"⚠️ Arizalarni o‘chirish hozircha bajarilmadi.",menu())}
 }
 if(text==="/privacy")return send(id,"🔐 <b>Maxfiylik</b>\n\n/start bosganingizda Telegram ID, ism va agar mavjud bo‘lsa @username, shuningdek boshlashlar soni saqlanadi. Telefon faqat ulashsangiz saqlanadi. Demo arizasidagi ma’lumotlar siz bilan bog‘lanish uchun ishlatiladi. /delete orqali bot profilingiz va arizalaringizni o‘chirishni so‘rashingiz mumkin.",back());
 if(text==="/features")return send(id,features,back());
 if(text==="/contact")return send(id,contact,back());
 if(text==="/platform")return send(id,LANDING.startsWith("https://")?"🌐 MEZON platformasi: "+esc(LANDING):"🌐 Landing sahifasi havolasi hali ulanmagan.",menu());
 const st=states.get(id);
 if(!st)return start(id);
 if(st.step===5)return showReview(id,st);
 const key=fields[st.step];let value=text;
 if(key==="phone"&&m.contact?.user_id===id)value=String(m.contact.phone_number);
 if(key==="location"&&m.location)value=m.location.latitude.toFixed(5)+", "+m.location.longitude.toFixed(5);
 if(key==="location"&&(value.toLowerCase()==="o‘tkazish"||value.toLowerCase()==="o'tkazish"))value="";
 if(key==="full_name"&&(value.length<5||value.split(/\s+/).length<2))return send(id,"⚠️ Ism va familiyangizni to‘liq yozing.\n<i>Masalan: Ali Valiyev</i>");
 if(key==="phone"&&(!/^\+?[0-9()\s-]{9,22}$/.test(value)||value.replace(/\D/g,"").length<9))return send(id,"⚠️ Telefon raqamini tekshirib qayta kiriting.\n<i>Masalan: +998901234567</i>");
 if(key!=="location"&&value.length<2)return send(id,"⚠️ Iltimos, to‘liq ma’lumot kiriting.");
 st.data[key]=value.slice(0,240);
 // First update the existing prompt; remove the submitted answer only after success.
 let result;
 if(st.editing){st.step=5;st.editing=null;result=await showReview(id,st)}
 else{
   st.step++;
   result=st.step<questions.length?await ask(id,st.step):await showReview(id,st);
 }
 if(result&&m.message_id)await api("deleteMessage",{chat_id:id,message_id:m.message_id}).catch(err=>console.warn("Could not delete wizard reply",String(err).slice(0,80)));
 return result;
}
async function legacyProcessUpdate(update){
 if(update.callback_query){
  const q=update.callback_query,id=q.from.id,key=q.data||"",messageId=q.message?.message_id;
  await api("answerCallbackQuery",{callback_query_id:q.id}).catch(()=>{});
  if(!messageId)return;
  if(key.startsWith("admin:")||key.startsWith("lead:")){
   if(!isAdmin(id))return editText(id,messageId,"🔒 Bu bo‘lim faqat administratorlar uchun.",menu());
   try{
    if(key==="admin:leads")return await adminLeads(id,messageId);
    if(key==="admin:stats")return await adminStats(id,messageId);
    if(key.startsWith("admin:view:")){
     const leadId=Number(key.slice(11));if(!Number.isSafeInteger(leadId)||leadId<1)return;
     return await adminLead(id,leadId,messageId);
    }
    if(key.startsWith("lead:")){
     const match=/^lead:(\d+):(new|contacted|demo|won|closed)$/.exec(key);
     if(!match)return;
     const db=await storage();
     await db.unsafe("UPDATE mezon_bot_leads_v2 SET status=$1,updated_at=NOW() WHERE id=$2",[match[2],Number(match[1])]);
    await proNotifyStatus(Number(match[1]),match[2]);
     return await adminLead(id,Number(match[1]),messageId);
    }
   }catch(err){console.error("CRM action failed:",String(err).slice(0,120));return send(id,"⚠️ CRM amali bajarilmadi.")}
  }
  if(key==="home"){states.delete(id);return editText(id,messageId,welcome,menu())}
  if(key==="features")return editText(id,messageId,features,back());
  if(key==="tour")return editText(id,messageId,tourText,tourButtons());
  if(key==="share_phone"){
   await editText(id,messageId,phoneRequestText,back());
   return api("sendMessage",{chat_id:id,text:"📲 Raqamingizni ulashish uchun pastdagi tugmani bosing. Istasangiz rad etishingiz mumkin.",reply_markup:phoneRequestKeyboard});
  }
  if(key==="contact")return editText(id,messageId,contact,back());
  if(key==="cancel"){states.delete(id);return editText(id,messageId,"❌ <b>Ariza bekor qilindi.</b>\n\nIstalgan payt yangi so‘rov yuborishingiz mumkin.",menu())}
  if(key==="demo")return editText(id,messageId,consentText,consentButtons());
  if(key==="agree"){
   states.set(id,{step:0,data:{},editing:null,promptMessageId:messageId});
   return ask(id,0,messageId);
  }
  const st=states.get(id);
  if(!st)return editText(id,messageId,"⚠️ Ariza sessiyasi tugagan.\n\nYangi so‘rov uchun quyidagi tugmani bosing.",menu());
  if(key==="skip_location"&&st.step===4){st.promptMessageId=messageId;st.data.location="";st.step=5;return showReview(id,st)}
  if(key==="previous"&&st.step>0&&st.step<5&&!st.editing){st.step--;st.promptMessageId=messageId;return ask(id,st.step,messageId)}
  if(key.startsWith("edit:")&&st.step===5){
   const field=key.slice(5),i=fields.indexOf(field);
   if(i===-1)return;
   st.step=i;st.editing=field;st.promptMessageId=messageId;
   return ask(id,i,messageId);
  }
  if(key==="confirm"&&st.step===5){
   st.promptMessageId=messageId;
   const data=st.data;
   try{
    const savedId=await saveLead(id,data);
    states.delete(id);
    await editText(id,messageId,"✅ <b>Arizangiz saqlandi!</b>\n\nAriza raqami: <b>#"+savedId+"</b>\n\nMEZON jamoasi siz bilan bog‘lanishi mumkin.\n\n<i>Ishonchingiz uchun rahmat!</i>",menu());
    await notifyAdmins(savedId,data);
   }catch(err){
    console.error("Demo save failed:",String(err).slice(0,150));
    return editText(id,messageId,"⚠️ <b>Ariza saqlanmadi.</b>\n\nIltimos, qaytadan urinib ko‘ring. Kiritilgan ma’lumotlaringiz hali shu sessiyada saqlanmoqda.",reviewButtons());
   }
   return;
  }
 }
 if(update.message)return handleMessage(update.message);
}

/* MEZON BOT PRO 2.0. Existing CRM API and data retained. */
const PRO_SITE="https://mezon.mexriddin.online/app/";
const PRO_TYPES=[["Oziq-ovqat","Продукты"],["Qurilish mollari","Стройматериалы"],["Yem va ozuqa","Корма"],["Kiyim-kechak","Одежда"],["Metall va temir","Металл"],["Boshqa","Другое"]];
const PRO_REGIONS=["Toshkent shahri","Toshkent viloyati","Andijon","Buxoro","Farg‘ona","Jizzax","Xorazm","Namangan","Navoiy","Qashqadaryo","Qoraqalpog‘iston","Samarqand","Sirdaryo","Surxondaryo","Boshqa"];
const PRO_STATUS={new:["Yangi ariza","Новая заявка"],contacted:["Aloqa qilindi","Связались с вами"],demo:["Demo belgilandi","Демо согласовано"],won:["Mijoz bo‘ldi","Клиент"],closed:["Yopildi","Закрыта"]};
const proT=(lang,uz,ru)=>lang==="ru"?ru:uz;
const proBtn=(text,key)=>({text,callback_data:"pro:"+key});
const proKeys=(rows)=>({inline_keyboard:rows});
const proBack=lang=>[proBtn(proT(lang,"🏠 Bosh menyu","🏠 Главное меню"),"home")];
const proCancel=lang=>[proBtn(proT(lang,"Bekor qilish","Отмена"),"cancel")];
async function proLang(id){const db=await storage();const rows=await db.unsafe("SELECT language FROM mezon_bot_pro_preferences WHERE telegram_user_id=$1",[id]);return rows[0]?.language==="ru"?"ru":"uz"}
async function proSetLang(id,lang){const db=await storage();await db.unsafe("INSERT INTO mezon_bot_pro_preferences(telegram_user_id,language) VALUES($1,$2) ON CONFLICT(telegram_user_id) DO UPDATE SET language=EXCLUDED.language",[id,lang])}
async function proDraft(id){const db=await storage();const rows=await db.unsafe("SELECT data FROM mezon_bot_pro_drafts WHERE telegram_user_id=$1 AND updated_at>NOW()-INTERVAL '24 hours'",[id]);return rows[0]?JSON.parse(rows[0].data):null}
async function proSave(id,d){const db=await storage();await db.unsafe("INSERT INTO mezon_bot_pro_drafts(telegram_user_id,data,updated_at) VALUES($1,$2,NOW()) ON CONFLICT(telegram_user_id) DO UPDATE SET data=EXCLUDED.data,updated_at=NOW()",[id,JSON.stringify(d)])}
async function proClear(id){const db=await storage();await db.unsafe("DELETE FROM mezon_bot_pro_drafts WHERE telegram_user_id=$1",[id])}
function proMenu(lang){return proKeys([
 [proBtn(proT(lang,"🚀 7 kunlik demo","🚀 Демо на 7 дней"),"demo")],
 [proBtn(proT(lang,"📋 Arizalarim","📋 Мои заявки"),"status"),proBtn(proT(lang,"📊 Imkoniyatlar","📊 Возможности"),"features")],
 [{text:proT(lang,"🌐 MEZON ilovasini ochish","🌐 Открыть MEZON"),web_app:{url:PRO_SITE}}],
 [proBtn(proT(lang,"🎬 Qo‘llanmalar","🎬 Инструкции"),"guides"),proBtn(proT(lang,"💬 Operator","💬 Оператор"),"support")],
 [proBtn("🇺🇿 O‘zbekcha / 🇷🇺 Русский","language"),proBtn(proT(lang,"🔒 Maxfiylik","🔒 Конфиденциальность"),"privacy")]
])}
async function proHome(id,lang,mid){const txt=proT(lang,"👋 <b>MEZON | Biznes boshqaruvi</b>\n\nSavdo, ombor, kassa, qarzlar va xodimlar — yagona platformada.\n\n🎁 7 kunlik demo uchun ariza qoldiring. Jamoamiz siz bilan bog‘lanadi.\n\nKerakli bo‘limni tanlang.","👋 <b>MEZON | Управление бизнесом</b>\n\nПродажи, склад, касса, долги и сотрудники — на одной платформе.\n\n🎁 Оставьте заявку на 7-дневное демо. Наша команда свяжется с вами.\n\nВыберите раздел.");return mid?editText(id,mid,txt,proMenu(lang)):send(id,txt,proMenu(lang))}
async function proAsk(id,lang,d){
 const fields=["full_name","shop_name","shop_type","phone","location"],field=fields[d.step];
 const texts={full_name:["1/5 · Ism-familiyangizni kiriting.","1/5 · Введите имя и фамилию."],shop_name:["2/5 · Do‘kon nomini kiriting.","2/5 · Введите название магазина."],shop_type:["3/5 · Biznes turini tanlang.","3/5 · Выберите вид бизнеса."],phone:["4/5 · Aloqa uchun telefon raqamingizni kiriting yoki o‘z kontaktingizni yuboring.","4/5 · Введите номер телефона или отправьте свой контакт."],location:["5/5 · Viloyat yoki hududni tanlang. Aniq uy manzili kerak emas.","5/5 · Выберите регион. Точный домашний адрес не нужен."]};
 if(d.step>=5){
  const v=d.data,txt=proT(lang,"<b>✅ Arizani tekshiring</b>","<b>✅ Проверьте заявку</b>")+"\n\n"+[v.full_name,v.shop_name,v.shop_type,v.phone,v.location].map(esc).join("\n")+"\n\n"+proT(lang,"Tasdiqlasangiz ariza MEZON administratoriga yuboriladi.","После подтверждения заявка будет передана администратору MEZON.");
  return send(id,txt,proKeys([[proBtn(proT(lang,"✅ Yuborish","✅ Отправить"),"confirm")],[proBtn(proT(lang,"✏️ Qayta to‘ldirish","✏️ Заполнить заново"),"agree")],proCancel(lang)]))
 }
 let rows=[];
 if(field==="shop_type")rows=PRO_TYPES.map((x,i)=>[proBtn(x[lang==="ru"?1:0],"type:"+i)]);
 if(field==="location")rows=PRO_REGIONS.map((x,i)=>[proBtn(x,"region:"+i)]);
 if(field==="phone"){
  return send(id,proT(lang,...texts[field]),{keyboard:[[{text:proT(lang,"📱 O‘z raqamimni ulashish","📱 Поделиться своим номером"),request_contact:true}],[{text:proT(lang,"/cancel","/cancel")}]],resize_keyboard:true,one_time_keyboard:true})
 }
 rows.push(proCancel(lang));return send(id,proT(lang,...texts[field]),proKeys(rows))
}
async function proAdvance(id,lang,d,value){const fields=["full_name","shop_name","shop_type","phone","location"];d.data[fields[d.step]]=value;d.step++;await proSave(id,d);if(d.step===4)await send(id,proT(lang,"✅ Telefon qabul qilindi.","✅ Номер принят."),{remove_keyboard:true});return proAsk(id,lang,d)}
async function proStatus(id,lang){const db=await storage();const rows=await db.unsafe("SELECT id,shop_name,status,created_at FROM mezon_bot_leads_v2 WHERE telegram_user_id=$1 ORDER BY id DESC LIMIT 10",[id]);const txt=proT(lang,"<b>📋 Arizalarim</b>","<b>📋 Мои заявки</b>")+"\n\n"+(rows.length?rows.map(x=>"#"+x.id+" · "+esc(x.shop_name)+"\n"+esc(PRO_STATUS[x.status]?.[lang==="ru"?1:0]||x.status)).join("\n\n"):proT(lang,"Hali ariza yo‘q.","Заявок пока нет."));return send(id,txt,proKeys([proBack(lang)]))}
async function proNotifyStatus(leadId,status){try{const db=await storage();const rows=await db.unsafe("SELECT telegram_user_id,shop_name FROM mezon_bot_leads_v2 WHERE id=$1",[leadId]);if(!rows[0])return;const id=Number(rows[0].telegram_user_id),lang=await proLang(id);await send(id,proT(lang,"🔔 <b>Ariza holati yangilandi</b>","🔔 <b>Статус заявки изменён</b>")+"\n#"+leadId+" · "+esc(rows[0].shop_name)+"\n"+esc(PRO_STATUS[status]?.[lang==="ru"?1:0]||status),proKeys([proBack(lang)]))}catch{console.warn("Lead status notification not delivered")}}
async function proAdminSupport(id){const db=await storage();const rows=await db.unsafe("SELECT id,telegram_user_id,question FROM mezon_bot_pro_support ORDER BY id DESC LIMIT 8");return send(id,"<b>💬 Operator — so‘nggi murojaatlar</b>\n\n"+(rows.length?rows.map(x=>"#"+x.id+" · ID "+x.telegram_user_id+"\n"+esc(x.question.slice(0,300))).join("\n\n"):"Murojaat yo‘q."))}

const PRO_VIDEO_TOPICS={pos:"Savdo va POS",stock:"Ombor",debts:"Qarzlar",staff:"Xodimlar"};
async function proVideoAdmin(id,m,cmd){
 if(!isAdmin(id))return false;
 const caption=String(m?.caption||"").trim();
 if(cmd==="/videos"){
  const db=await storage(),rows=await db.unsafe("SELECT topic,language FROM mezon_bot_pro_videos ORDER BY topic,language");
  await send(id,"<b>🎬 Video boshqaruvi</b>\n\n"+(rows.map(x=>esc(PRO_VIDEO_TOPICS[x.topic]||x.topic)+" · "+esc(x.language)).join("\n")||"Hali video yuklanmagan.")+"\n\nVideo izohiga yozing:\n<code>/video pos uz</code> — savdo\n<code>/video stock uz</code> — ombor\n<code>/video debts uz</code> — qarzlar\n<code>/video staff uz</code> — xodimlar\n\nRuscha video uchun uz o‘rniga ru yozing. Yangi video eski faylni almashtiradi. Faqat demo ma’lumotlarini ishlating.");return true
 }
 if(cmd==="/video"||caption.startsWith("/video")){
  const match=/^\/video(?:@\w+)?\s+(pos|stock|debts|staff)\s+(uz|ru)$/.exec(caption);
  const media=m?.video||(m?.document?.mime_type?.startsWith("video/")?m.document:null);
  if(!match||!media?.file_id){await send(id,"Video faylini yuboring va izohiga <code>/video pos uz</code> kabi mavzu va tilni yozing. /videos — qo‘llanma.");return true}
  const db=await storage(),kind=m.video?"video":"document";
  await db.unsafe("INSERT INTO mezon_bot_pro_videos(topic,language,file_id,media_kind,uploaded_by) VALUES($1,$2,$3,$4,$5) ON CONFLICT(topic,language) DO UPDATE SET file_id=EXCLUDED.file_id,media_kind=EXCLUDED.media_kind,uploaded_by=EXCLUDED.uploaded_by,updated_at=NOW()",[match[1],match[2],media.file_id,kind,id]);
  await send(id,"✅ Video saqlandi: "+esc(PRO_VIDEO_TOPICS[match[1]])+" · "+match[2]);return true
 }
 return false
}
async function proSendGuideVideo(id,lang,topic){
 const db=await storage(),rows=await db.unsafe("SELECT file_id,media_kind FROM mezon_bot_pro_videos WHERE topic=$1 AND language=$2",[topic,lang]);
 const row=rows[0];if(!row)return false;
 try{const kind=row.media_kind==="document"?"document":"video";await api(kind==="video"?"sendVideo":"sendDocument",{chat_id:id,[kind]:row.file_id,caption:proT(lang,"🎬 MEZON video qo‘llanma","🎬 Видеоинструкция MEZON"),...(kind==="video"?{supports_streaming:true}:{}),reply_markup:proKeys([proBack(lang)])});return true}catch{console.warn("Guide video delivery failed");return false}
}

async function processUpdate(update){
 const q=update.callback_query,m=update.message,u=q?.from||m?.from;
 if(!u||u.is_bot||((q?.message?.chat?.type||m?.chat?.type)!=="private"))return;
 const id=u.id,raw=String(m?.text||"").trim(),cmd=raw.split(/\s+/)[0].split("@")[0];
 if(m&&await proVideoAdmin(id,m,cmd))return;
 let key=q?.data||"";
 if(key.startsWith("admin:")||key.startsWith("lead:")||["/admin","/leads","/stats","/myid"].includes(cmd))return legacyProcessUpdate(update);
 if(cmd==="/support_admin"){if(isAdmin(id))return proAdminSupport(id);return}
 const lang=await proLang(id);
 if(q){await api("answerCallbackQuery",{callback_query_id:q.id}).catch(()=>{});if(!key.startsWith("pro:")){key=({home:"pro:home",demo:"pro:demo",agree:"pro:agree",features:"pro:features",contact:"pro:support",tour:"pro:guides",cancel:"pro:cancel"})[key]||"pro:home"}}
 else if(cmd==="/start"){await recordStart(u);await proClear(id);return proHome(id,lang)}
 else if(cmd==="/delete"){await proClear(id);const db=await storage();await db.unsafe("DELETE FROM mezon_bot_pro_support WHERE telegram_user_id=$1",[id]);await db.unsafe("DELETE FROM mezon_bot_pro_preferences WHERE telegram_user_id=$1",[id]);return legacyProcessUpdate(update)}
 else if(cmd.startsWith("/")){key=({"/demo":"pro:demo","/features":"pro:features","/contact":"pro:support","/status":"pro:status","/language":"pro:language","/guides":"pro:guides","/privacy":"pro:privacy","/cancel":"pro:cancel","/platform":"pro:home"})[cmd]||"pro:home"}
 if(key==="pro:home"||key==="pro:cancel"){await proClear(id);if(!q)await send(id,proT(lang,"Bosh menyu","Главное меню"),{remove_keyboard:true});return proHome(id,lang,q?.message?.message_id)}
 if(key==="pro:language")return send(id,"Tilni tanlang / Выберите язык",proKeys([[proBtn("🇺🇿 O‘zbekcha","lang:uz"),proBtn("🇷🇺 Русский","lang:ru")]]));
 if(key==="pro:lang:uz"||key==="pro:lang:ru"){const l=key.slice(-2);await proSetLang(id,l);return proHome(id,l)}
 if(key==="pro:demo"){await proClear(id);return send(id,proT(lang,"<b>🎁 7 kunlik demo</b>\n\nIsm, biznes nomi, turi, telefon va hudud arizani ko‘rib chiqish uchun MEZON administratoriga uzatiladi. Ariza ixtiyoriy. Demo faollashtirilishi administratorga bog‘liq. Rozimisiz?","<b>🎁 Демо на 7 дней</b>\n\nИмя, название и вид бизнеса, телефон и регион будут переданы администратору MEZON для рассмотрения заявки. Участие добровольное. Демо активирует администратор. Согласны?"),proKeys([[proBtn(proT(lang,"Roziman","Согласен"),"agree")],proCancel(lang)]))}
 if(key==="pro:agree"){const d={mode:"demo",step:0,key:crypto.randomUUID(),data:{}};await proSave(id,d);return proAsk(id,lang,d)}
 if(key==="pro:status")return proStatus(id,lang);
 if(key==="pro:features")return send(id,proT(lang,"<b>📊 MEZON imkoniyatlari</b>\n\n• POS va kassa\n• Ombor nazorati\n• Qarz va to‘lovlar\n• Xodimlar va davomat\n• Biznes hisobotlari","<b>📊 Возможности MEZON</b>\n\n• POS и касса\n• Контроль склада\n• Долги и платежи\n• Сотрудники и посещаемость\n• Бизнес-отчёты"),proKeys([proBack(lang)]));
 if(key==="pro:privacy")return send(id,proT(lang,"<b>🔒 Maxfiylik</b>\nBot Telegram ID va tilni saqlaydi. Demo ma’lumotlari va operator savollari MEZON jamoasiga uzatiladi. Parol, karta raqami yoki maxfiy ma’lumot yubormang. /delete bot bazasidagi ariza, profil va murojaatlarni o‘chiradi; Telegram chatidagi oldingi xabarlar qolishi mumkin.","<b>🔒 Конфиденциальность</b>\nБот хранит Telegram ID и язык. Заявки и вопросы передаются команде MEZON. Не отправляйте пароли, номера карт и секретные данные. /delete удаляет заявки, профиль и обращения из базы бота; прежние сообщения в Telegram могут остаться."),proKeys([proBack(lang)]));
 if(key==="pro:guides"){const rows=[["pos","Savdo va POS","Продажи и POS"],["stock","Ombor","Склад"],["debts","Qarzlar","Долги"],["staff","Xodimlar","Сотрудники"]].map(([k,uz,ru])=>[proBtn(proT(lang,uz,ru),"guide:"+k)]);return send(id,proT(lang,"<b>🎬 Qo‘llanmalar</b>","<b>🎬 Инструкции</b>"),proKeys([...rows,proBack(lang)]))}
 if(key.startsWith("pro:guide:")){const name=key.slice(10);const content={pos:["POS bo‘limida mahsulotni tanlang, miqdor va to‘lov usulini tekshiring, savdoni tasdiqlang.","В POS выберите товар, проверьте количество и способ оплаты, подтвердите продажу."],stock:["Omborda mahsulot kartasini oching, kirim va qoldiqni tekshiring.","На складе откройте карточку товара, проверьте приход и остаток."],debts:["Qarzlar bo‘limida mijozni tanlang, qarz qoldig‘i va to‘lov tarixini ko‘ring.","В разделе долгов выберите клиента и проверьте баланс и историю оплат."],staff:["Xodimlar bo‘limida ish jadvali, davomat va hisob-kitobni ko‘ring.","В разделе сотрудников проверьте график, посещаемость и расчёты."]};if(!content[name])return proHome(id,lang);if(await proSendGuideVideo(id,lang,name))return;const url=String(Bun.env["GUIDE_"+name.toUpperCase()+"_URL"]||"");const rows=[];if(/^https:\/\/[^\s]+$/.test(url))rows.push([{text:proT(lang,"▶️ Video","▶️ Видео"),url}]);else rows.push([{text:proT(lang,"MEZON’ni ochish","Открыть MEZON"),web_app:{url:PRO_SITE}}]);return send(id,proT(lang,...content[name])+(rows[0][0].url?"":"\n\n"+proT(lang,"Video hali joylanmagan.","Видео пока не добавлено.")),proKeys([...rows,proBack(lang)]))}
 if(key==="pro:support"){await proSave(id,{mode:"support"});return send(id,proT(lang,"Savolingizni yozing. U MEZON administratoriga yuboriladi. Parol yoki karta ma’lumotini yubormang.","Напишите вопрос. Он будет передан администратору MEZON. Не отправляйте пароли или данные карт."),proKeys([proCancel(lang)]))}
 const d=await proDraft(id);if(!d)return proHome(id,lang);
 if(d.mode==="support"&&m){if(raw.length<3||raw.length>1000)return send(id,proT(lang,"Savolni 3–1000 belgi orasida yozing.","Введите вопрос от 3 до 1000 символов."));const db=await storage();const rows=await db.unsafe("INSERT INTO mezon_bot_pro_support(telegram_user_id,question,update_id) VALUES($1,$2,$3) ON CONFLICT(update_id) DO NOTHING RETURNING id",[id,raw,update.update_id]);await proClear(id);if(rows[0])for(const admin of ADMIN_IDS){try{await send(Number(admin),"<b>💬 MEZON operator #"+rows[0].id+"</b>\nID: "+id+"\n"+esc(raw))}catch{console.warn("Support notify failed")}}return send(id,proT(lang,"✅ Murojaat saqlandi. Administrator ko‘rib chiqishi mumkin.","✅ Обращение сохранено. Администратор сможет его рассмотреть."),proKeys([proBack(lang)]))}
 if(d.mode!=="demo")return proHome(id,lang);
 if(key==="pro:confirm"&&d.step===5){const db=await storage(),v=d.data;const rows=await db.unsafe("INSERT INTO mezon_bot_leads_v2(telegram_user_id,full_name,shop_name,shop_type,phone,location,pro_request_key) VALUES($1,$2,$3,$4,$5,$6,$7) ON CONFLICT(pro_request_key) DO NOTHING RETURNING id",[id,v.full_name,v.shop_name,v.shop_type,v.phone,v.location,d.key]);const saved=rows[0]||(await db.unsafe("SELECT id FROM mezon_bot_leads_v2 WHERE pro_request_key=$1 AND telegram_user_id=$2",[d.key,id]))[0];if(!saved)throw Error("Lead not saved");await proClear(id);if(rows[0])await notifyAdmins(saved.id,v);return send(id,proT(lang,"✅ Arizangiz qabul qilindi. Raqami: #","✅ Заявка принята. Номер: #")+saved.id,proKeys([[proBtn(proT(lang,"Arizalarim","Мои заявки"),"status")],proBack(lang)]))}
 if(d.step===2&&key.startsWith("pro:type:")){const i=Number(key.slice(9));if(Number.isInteger(i)&&PRO_TYPES[i])return proAdvance(id,lang,d,PRO_TYPES[i][0])}
 if(d.step===4&&key.startsWith("pro:region:")){const i=Number(key.slice(11));if(Number.isInteger(i)&&PRO_REGIONS[i])return proAdvance(id,lang,d,PRO_REGIONS[i])}
 if(m&&d.step<5){let value=raw;if(d.step===3){if(m.contact){if(m.contact.user_id!==id)return send(id,proT(lang,"Faqat o‘z raqamingizni ulashing.","Отправьте только свой контакт."));value=String(m.contact.phone_number)}value=value.replace(/[\s()-]/g,"");if(!/^\+?\d{9,15}$/.test(value))return send(id,proT(lang,"Telefon raqamini tekshiring.","Проверьте номер телефона."));return proAdvance(id,lang,d,value)}if(d.step===0||d.step===1){if(value.length>=2&&value.length<=120)return proAdvance(id,lang,d,value)}}
 return proAsk(id,lang,d)
}

Bun.serve({port:PORT,hostname:"0.0.0.0",fetch:async req=>{
 const url=new URL(req.url);
 if(url.pathname==="/"||url.pathname==="/health")return Response.json({service:"MEZON BOT PRO",version:"2.0",status:"running",telegram:webhook,hasToken:Boolean(TOKEN),configured:Boolean(SECRET&&PUBLIC),landing:Boolean(LANDING)});

 // Server-to-server sync for MEZON Super Admin. Never expose this API key in browser code.
 if(url.pathname==="/internal/superadmin/requests" || url.pathname==="/internal/superadmin/users" || /^\/internal\/superadmin\/requests\/[0-9]+\/status$/.test(url.pathname)){
  const syncKey=(Bun.env.MEZON_SUPERADMIN_SYNC_KEY||"").trim();
  const bearer=(req.headers.get("authorization")||"").replace(/^Bearer /i,"");
  const equal=(a,b)=>{
   if(!a||!b)return false;
   let result=a.length^b.length;
   for(let i=0;i<Math.max(a.length,b.length);i++)result|=(a.charCodeAt(i)||0)^(b.charCodeAt(i)||0);
   return result===0;
  };
  if(syncKey.length<32||!equal(bearer,syncKey))return Response.json({error:"Forbidden"},{status:403});
  try{
   const db=await storage();
   if(req.method==="GET"&&url.pathname==="/internal/superadmin/users"){
     const q=(url.searchParams.get("q")||"").trim().slice(0,100);
     const page=Math.min(1000,Math.max(1,Number(url.searchParams.get("page")||1)||1)),limit=20,offset=(page-1)*limit;
     const param=q?["%"+q+"%"]:[];
     const where=q?"WHERE CAST(telegram_user_id AS TEXT) ILIKE $1 OR COALESCE(username,'') ILIKE $1 OR first_name ILIKE $1 OR last_name ILIKE $1 OR COALESCE(phone,'') ILIKE $1":"";
     const rows=await db.unsafe("SELECT telegram_user_id,username,first_name,last_name,phone,start_count,first_started_at,last_started_at FROM mezon_bot_users "+where+" ORDER BY last_started_at DESC NULLS LAST,updated_at DESC LIMIT "+limit+" OFFSET "+offset,param);
     const tally=await db.unsafe("SELECT COUNT(*)::int AS users,COALESCE(SUM(start_count),0)::bigint AS starts,COUNT(phone)::int AS phones FROM mezon_bot_users");
     return Response.json({items:rows,stats:{unique_users:Number(tally[0].users),total_starts:Number(tally[0].starts),phones:Number(tally[0].phones)},page,limit},{headers:{"cache-control":"no-store"}});
   }
   if(req.method==="GET"&&url.pathname==="/internal/superadmin/requests"){
    const status=url.searchParams.get("status")||"all";
    const search=(url.searchParams.get("q")||"").trim().slice(0,100);
    const page=Math.min(1000,Math.max(1,Number(url.searchParams.get("page")||1)||1));
    const limit=20,offset=(page-1)*limit;
    const allowed=["all","new","contacted","demo","won","closed"];
    if(!allowed.includes(status))return Response.json({error:"Invalid status"},{status:400});
    const where=(status==="all"?"":" AND status=$1")+(search?" AND (full_name ILIKE $"+(status==="all"?1:2)+" OR shop_name ILIKE $"+(status==="all"?1:2)+" OR phone ILIKE $"+(status==="all"?1:2)+")":"");
    const params=[...(status==="all"?[]:[status]),...(search?["%"+search+"%"]:[])];
    const r=await db.unsafe("SELECT id,full_name,shop_name,shop_type,phone,location,status,created_at,updated_at FROM mezon_bot_leads_v2 WHERE 1=1"+where+" ORDER BY created_at DESC,id DESC LIMIT "+limit+" OFFSET "+offset,params);
    const totals=await db.unsafe("SELECT status,COUNT(*)::int AS count FROM mezon_bot_leads_v2 GROUP BY status");
    const stats=Object.fromEntries(totals.map(x=>[x.status,Number(x.count)]));
    return Response.json({items:r,stats,total:Object.values(stats).reduce((a,b)=>a+b,0),page,limit},{headers:{"cache-control":"no-store"}});
   }
   if(req.method==="POST"){
    const id=Number(url.pathname.split("/")[4]);
    if(!Number.isSafeInteger(id)||id<1)return Response.json({error:"Invalid request"},{status:400});
    const data=await req.json();
    if(!["new","contacted","demo","won","closed"].includes(data?.status))return Response.json({error:"Invalid status"},{status:400});
    const rows=await db.unsafe("UPDATE mezon_bot_leads_v2 SET status=$1,updated_at=NOW() WHERE id=$2 RETURNING id,status",[data.status,id]);
    if(!rows.length)return Response.json({error:"Not found"},{status:404});
    await proNotifyStatus(id,data.status);
    return Response.json({ok:true,item:rows[0]},{headers:{"cache-control":"no-store"}});
   }
   return Response.json({error:"Method not allowed"},{status:405});
  }catch(err){
   console.error("Super Admin sync failed:",String(err).slice(0,140));
   return Response.json({error:"Service temporarily unavailable"},{status:503});
  }
 }
 if(url.pathname!=="/telegram-hook")return new Response("Not Found",{status:404});
 if(req.method!=="POST")return new Response("Method Not Allowed",{status:405});
 if(!SECRET||req.headers.get("x-telegram-bot-api-secret-token")!==SECRET)return new Response("Unauthorized",{status:401});
 try{await processUpdate(await req.json());return new Response("OK")}catch(err){console.error("Update failed:",String(err).slice(0,170));return new Response("Error",{status:500})}
}});
console.log("MEZON bot HTTP server listening on",PORT);
if(TOKEN&&SECRET&&PUBLIC.startsWith("https://")){
 void(async()=>{
  try{
   const bot=await api("getMe");
   webhook.username=bot.username||"";
   await api("setWebhook",{url:PUBLIC+"/telegram-hook",secret_token:SECRET,allowed_updates:["message","callback_query"],drop_pending_updates:false,max_connections:1});
   webhook.ok=true;webhook.error="";
   console.log("Telegram webhook connected",Boolean(bot.id));
   await api("setMyCommands",{commands:[{command:"start",description:"Bosh menyu"},{command:"demo",description:"Demo so‘rash"},{command:"features",description:"Imkoniyatlar"},{command:"platform",description:"MEZON platformasi"},{command:"contact",description:"Operator"},{command:"status",description:"Arizalarim"},{command:"language",description:"Til / Язык"},{command:"guides",description:"Qo‘llanmalar"},{command:"cancel",description:"Bekor qilish"},{command:"privacy",description:"Maxfiylik"},{command:"delete",description:"Arizalarni o‘chirish"},{command:"myid",description:"Telegram ID raqamim"}]}).catch(()=>{});
  }catch(e){webhook.error=String(e).replace(/bot\d+:[\w-]+/g,"bot[REDACTED]").slice(0,170);console.error("Telegram setup error",webhook.error)}
 })();
}
