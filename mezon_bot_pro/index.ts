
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
  await db.unsafe("CREATE TABLE IF NOT EXISTS mezon_bot_business_settings (key TEXT PRIMARY KEY, value TEXT NOT NULL)");
  await db.unsafe("CREATE TABLE IF NOT EXISTS mezon_bot_business_group_messages (lead_id BIGINT PRIMARY KEY, chat_id BIGINT NOT NULL, message_id BIGINT NOT NULL)");
  await db.unsafe("CREATE TABLE IF NOT EXISTS mezon_bot_business_profiles (telegram_user_id BIGINT PRIMARY KEY, full_name TEXT NOT NULL, region TEXT NOT NULL, phone TEXT NOT NULL, created_at TIMESTAMPTZ NOT NULL DEFAULT NOW())");
  await db.unsafe("ALTER TABLE mezon_bot_business_profiles ADD COLUMN IF NOT EXISTS source TEXT NOT NULL DEFAULT 'direct'");
  await db.unsafe("ALTER TABLE mezon_bot_business_profiles ADD COLUMN IF NOT EXISTS marketing_opt_in BOOLEAN NOT NULL DEFAULT FALSE");
  await db.unsafe("CREATE TABLE IF NOT EXISTS mezon_bot_v4_sources (telegram_user_id BIGINT PRIMARY KEY, source TEXT NOT NULL)");
  await db.unsafe("CREATE TABLE IF NOT EXISTS mezon_bot_v4_reports (day DATE PRIMARY KEY)");
  await db.unsafe("CREATE TABLE IF NOT EXISTS mezon_bot_v4_campaigns (id TEXT PRIMARY KEY, body TEXT NOT NULL, created_by BIGINT NOT NULL, status TEXT NOT NULL DEFAULT 'draft', created_at TIMESTAMPTZ DEFAULT NOW())");
  await db.unsafe("CREATE TABLE IF NOT EXISTS mezon_bot_v4_deliveries (campaign_id TEXT NOT NULL, telegram_user_id BIGINT NOT NULL, status TEXT NOT NULL DEFAULT 'claimed', PRIMARY KEY(campaign_id,telegram_user_id))");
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
 const users=await db.unsafe("SELECT COUNT(*)::int AS total FROM mezon_bot_business_profiles");
 const x=r[0],txt="Ro‘yxatdan o‘tganlar: "+users[0].total+"\n\n📊 <b>MEZON CRM — statistika</b>\n\n📋 Jami arizalar: <b>"+x.total+"</b>\n🆕 Yangi: <b>"+x.fresh+"</b>\n✅ Mijoz bo‘lgan: <b>"+x.won+"</b>\n📅 Bugun: <b>"+x.today+"</b>";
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
    await businessNotify(Number(match[1]));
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
const PRO_SITE="https://mezon.mexriddin.online/";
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
 [proBtn(proT(lang,"🚀 Demo olish","🚀 Получить демо"),"v4:demo")],
 [proBtn(proT(lang,"🏢 MEZON haqida","🏢 О MEZON"),"v4:about")],
 [proBtn(proT(lang,"🎬 Video qo‘llanma","🎬 Видеоинструкции"),"guides"),proBtn(proT(lang,"💬 Bog‘lanish","💬 Связаться"),"v4:contact")]
])}
async function proHome(id,lang,mid){const txt=proT(lang,"<b>MEZON | Biznes boshqaruv tizimi</b>\n\n📊 Savdo, ombor, kassa va moliya — yagona tizimda.\n\n🎁 7 kunlik bepul demo uchun ariza qoldiring.","<b>MEZON | Управление бизнесом</b>\n\n📊 Продажи, склад, касса и финансы — в одной системе.\n\n🎁 Оставьте заявку на бесплатное демо на 7 дней.");const custom=await v4Get("home_"+lang),keyboard=proMenu(lang);for(const row of keyboard.inline_keyboard)for(const b of row){const k=Object.keys(V4_LABELS).find(k=>V4_LABELS[k]===b.callback_data);if(k)b.text=(await v4Get("label_"+k+"_"+lang))||b.text}return mid?editText(id,mid,custom?esc(custom):txt,keyboard):send(id,custom?esc(custom):txt,keyboard)}

async function proAsk(id,lang,d){
 const prompts=[["🏪 1/3 · Do‘kon nomi","🏪 1/3 · Название магазина"],["📦 2/3 · Faoliyat turi","📦 2/3 · Вид бизнеса"],["📍 3/3 · Do‘kon hududi","📍 3/3 · Регион магазина"]];
 if(d.step===3){const v=d.data;return send(id,proT(lang,"📋 <b>Demo arizasi</b>","📋 <b>Заявка на демо</b>")+"\n\n"+[["👤",v.full_name],["📱",v.phone],["🏪",v.shop_name],["📦",v.shop_type],["📍",v.location]].map(([icon,value])=>icon+" "+esc(value)).join("\n"),proKeys([[proBtn(proT(lang,"✅ Arizani yuborish","✅ Отправить заявку"),"confirm")],[proBtn(proT(lang,"✏️ Qayta to‘ldirish","✏️ Заполнить заново"),"agree")],proCancel(lang)]))}
 const rows=d.step===1?PRO_TYPES.map((x,i)=>[proBtn(x[lang==="ru"?1:0],"type:"+i)]):[];rows.push(proCancel(lang));return send(id,proT(lang,...prompts[d.step]),proKeys(rows))
}
async function proAdvance(id,lang,d,value){const fields=["shop_name","shop_type","location"];d.data[fields[d.step]]=value;d.step++;await proSave(id,d);return proAsk(id,lang,d)}

async function proStatus(id,lang){const db=await storage();const rows=await db.unsafe("SELECT id,shop_name,status,created_at FROM mezon_bot_leads_v2 WHERE telegram_user_id=$1 ORDER BY id DESC LIMIT 10",[id]);const txt=proT(lang,"<b>📋 Arizalarim</b>","<b>📋 Мои заявки</b>")+"\n\n"+(rows.length?rows.map(x=>"#"+x.id+" · "+esc(x.shop_name)+"\n"+esc(PRO_STATUS[x.status]?.[lang==="ru"?1:0]||x.status)).join("\n\n"):proT(lang,"Hali ariza yo‘q.","Заявок пока нет."));return send(id,txt,proKeys([proBack(lang)]))}
async function proNotifyStatus(leadId,status){try{const db=await storage();const rows=await db.unsafe("SELECT telegram_user_id,shop_name FROM mezon_bot_leads_v2 WHERE id=$1",[leadId]);if(!rows[0])return;const id=Number(rows[0].telegram_user_id),lang=await proLang(id);await send(id,proT(lang,"🔔 <b>Ariza holati yangilandi</b>","🔔 <b>Статус заявки изменён</b>")+"\n#"+leadId+" · "+esc(rows[0].shop_name)+"\n"+esc(PRO_STATUS[status]?.[lang==="ru"?1:0]||status),proKeys([proBack(lang)]))}catch{console.warn("Lead status notification not delivered")}}
async function proAdminSupport(id){const db=await storage();const rows=await db.unsafe("SELECT id,telegram_user_id,question FROM mezon_bot_pro_support ORDER BY id DESC LIMIT 8");return send(id,"<b>💬 Operator — so‘nggi murojaatlar</b>\n\n"+(rows.length?rows.map(x=>"#"+x.id+" · ID "+x.telegram_user_id+"\n"+esc(x.question.slice(0,300))).join("\n\n"):"Murojaat yo‘q."))}

const PRO_VIDEO_TOPICS={intro:"Tizim bilan tanishish",pos:"Savdo va POS",stock:"Ombor",debts:"Qarzlar",staff:"Xodimlar"};
async function proVideoAdmin(id,m,cmd){
 if(!isAdmin(id))return false;
 const caption=String(m?.caption||"").trim();
 if(cmd==="/videos"){
  const db=await storage(),rows=await db.unsafe("SELECT topic,language FROM mezon_bot_pro_videos ORDER BY topic,language");
  await send(id,"<b>🎬 Video boshqaruvi</b>\n\n"+(rows.map(x=>esc(PRO_VIDEO_TOPICS[x.topic]||x.topic)+" · "+esc(x.language)).join("\n")||"Hali video yuklanmagan.")+"\n\nVideo izohiga yozing:\n<code>/video intro uz</code> — tanishuv\n<code>/video pos uz</code> — savdo\n<code>/video stock uz</code> — ombor\n<code>/video debts uz</code> — qarzlar\n<code>/video staff uz</code> — xodimlar\n\nRuscha video uchun uz o‘rniga ru yozing. Yangi video eski faylni almashtiradi. Faqat demo ma’lumotlarini ishlating.");return true
 }
 if(cmd==="/video"||caption.startsWith("/video")){
  const match=/^\/video(?:@\w+)?\s+(intro|pos|stock|debts|staff)\s+(uz|ru)$/.exec(caption);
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


async function businessGroup(){const db=await storage();const r=await db.unsafe("SELECT value FROM mezon_bot_business_settings WHERE key='crm_group'");const id=String(r[0]?.value||Bun.env.CRM_GROUP_ID||"");return /^-\d{5,17}$/.test(id)?id:null}
async function businessGroupAllowed(id){
 try{
  if(!ADMIN_IDS.length)return false;
  const chat=await api("getChat",{chat_id:id});if(!["group","supergroup"].includes(chat.type)||chat.username||chat.active_usernames?.length)return false;
  const me=await api("getMe"),bot=await api("getChatMember",{chat_id:id,user_id:me.id});
  if(!["administrator","creator"].includes(bot.status))return false;
  const count=await api("getChatMemberCount",{chat_id:id});
  if(count>ADMIN_IDS.length+1)return false;
  let known=1;
  for(const admin of new Set(ADMIN_IDS)){const m=await api("getChatMember",{chat_id:id,user_id:Number(admin)});if(["administrator","creator","member"].includes(m.status)||(m.status==="restricted"&&m.is_member))known++}
  return known===count;
 }catch{return false}
}
const BUSINESS_STATUSES={new:"Yangi ariza",contacted:"Aloqa qilindi",demo:"Demo belgilandi",won:"Mijoz bo‘ldi",closed:"Yopildi"};
function businessButtons(id){return proKeys([[{text:"📞 Aloqa qilindi",callback_data:"bizlead:"+id+":contacted"}],[{text:"📅 Demo belgilandi",callback_data:"bizlead:"+id+":demo"},{text:"✅ Mijoz bo‘ldi",callback_data:"bizlead:"+id+":won"}],[{text:"✖️ Arizani yopish",callback_data:"bizlead:"+id+":closed"}]])}
function businessLeadText(x){const day=new Intl.DateTimeFormat("uz-Latn-UZ",{timeZone:"Asia/Tashkent",dateStyle:"medium",timeStyle:"short"}).format(new Date(x.created_at));return "📋 <b>MEZON | DEMO ARIZASI #"+x.id+"</b>\n\n👤 <b>Mijoz:</b> "+esc(x.full_name)+"\n🏪 <b>Do‘kon:</b> "+esc(x.shop_name)+"\n📱 <b>Telefon:</b> "+esc(x.phone)+"\n📦 <b>Faoliyat:</b> "+esc(x.shop_type)+"\n📍 <b>Hudud:</b> "+esc(x.location)+"\n\n📊 <b>Jami demo arizalari:</b> "+x.total+"\n<b>Manba:</b> Telegram bot\n📅 <b>Sana:</b> "+esc(day)+"\n🔖 <b>Holati:</b> "+esc(BUSINESS_STATUSES[x.status]||x.status)}
async function businessNotify(id){
 try{const chat=await businessGroup();if(!chat)return false;if(!await businessGroupAllowed(chat)){await businessCountNotice("Yangi demo arizasi",id);return false}
  const db=await storage(),x=(await db.unsafe("SELECT id,full_name,shop_name,shop_type,location,phone,status,created_at,(SELECT COUNT(*)::int FROM mezon_bot_leads_v2) AS total FROM mezon_bot_leads_v2 WHERE id=$1",[id]))[0];if(!x)return false;
  const old=(await db.unsafe("SELECT chat_id,message_id FROM mezon_bot_business_group_messages WHERE lead_id=$1",[id]))[0];
  if(old){if(String(old.chat_id)!==chat)return false;try{await api("editMessageText",{chat_id:chat,message_id:Number(old.message_id),text:businessLeadText(x),parse_mode:"HTML",reply_markup:businessButtons(id)});return true}catch(e){return String(e).includes("message is not modified")}}
  const msg=await api("sendMessage",{chat_id:chat,text:businessLeadText(x),parse_mode:"HTML",reply_markup:businessButtons(id),protect_content:true});
  await db.unsafe("INSERT INTO mezon_bot_business_group_messages(lead_id,chat_id,message_id) VALUES($1,$2,$3) ON CONFLICT(lead_id) DO NOTHING",[id,chat,msg.message_id]);return true
 }catch{console.warn("CRM group notification failed");return false}
}
async function businessGroupUpdate(update){
 const q=update.callback_query,m=update.message,u=q?.from||m?.from,chat=q?.message?.chat||m?.chat;
 if(!u||!chat||!["group","supergroup"].includes(chat.type))return false;
 if(q){if(!String(q.data||"").startsWith("bizlead:"))return true;const deny=()=>api("answerCallbackQuery",{callback_query_id:q.id,text:"Ruxsat yo‘q",show_alert:true}).catch(()=>{});if(!isAdmin(u.id)||String(chat.id)!==await businessGroup()||!await businessGroupAllowed(String(chat.id)))return await deny(),true;
  const match=/^bizlead:(\d+):(contacted|demo|won|closed)$/.exec(q.data);if(!match)return await deny(),true;
  const db=await storage(),leadId=Number(match[1]);if(!Number.isSafeInteger(leadId))return await deny(),true;
  const row=(await db.unsafe("SELECT chat_id,message_id FROM mezon_bot_business_group_messages WHERE lead_id=$1",[leadId]))[0];
  if(!row||String(row.chat_id)!==String(chat.id)||Number(row.message_id)!==q.message.message_id)return await deny(),true;
  const changed=await db.unsafe("UPDATE mezon_bot_leads_v2 SET status=$1,updated_at=NOW() WHERE id=$2 AND status<>$1 RETURNING id",[match[2],leadId]);
  await api("answerCallbackQuery",{callback_query_id:q.id,text:"Holat saqlandi"}).catch(()=>{});
  if(changed.length)await proNotifyStatus(leadId,match[2]);await businessNotify(leadId);return true
 }
 const cmd=String(m?.text||"").trim().split(/\s+/)[0].split("@")[0];
 if(!isAdmin(u.id))return true;
 if(cmd==="/crm_connect"){
  if(!await businessGroupAllowed(String(chat.id))){await send(chat.id,"Guruh yopiq, bot administrator va barcha a’zolar ADMIN_IDS ro‘yxatida bo‘lishi kerak.");return true}
  const db=await storage();await db.unsafe("INSERT INTO mezon_bot_business_settings(key,value) VALUES('crm_group',$1) ON CONFLICT(key) DO UPDATE SET value=EXCLUDED.value",[String(chat.id)]);await send(chat.id,"MEZON CRM ulandi. Yangi tasdiqlangan demo arizalari shu guruhga yuboriladi.");return true
 }
 if(cmd==="/crm_disconnect"&&String(chat.id)===await businessGroup()){const db=await storage();await db.unsafe("DELETE FROM mezon_bot_business_settings WHERE key='crm_group'");await send(chat.id,"MEZON CRM uzildi.");return true}
 return true
}


async function businessProfile(id){const db=await storage();return (await db.unsafe("SELECT full_name,region,phone FROM mezon_bot_business_profiles WHERE telegram_user_id=$1",[id]))[0]}
async function businessCountNotice(kind,leadId=null){
 try{const chat=await businessGroup();if(!chat)return;const info=await api("getChat",{chat_id:chat});if(!["group","supergroup"].includes(info.type)||info.username||info.active_usernames?.length)return;
 const db=await storage(),count=(await db.unsafe("SELECT (SELECT COUNT(*)::int FROM mezon_bot_business_profiles) AS registered,(SELECT COUNT(*)::int FROM mezon_bot_leads_v2) AS demos"))[0];
 await api("sendMessage",{chat_id:chat,text:"📢 MEZON | "+kind+(leadId?" #"+leadId:"")+"\n\n👥 Jami ro‘yxatdan o‘tganlar: "+count.registered+"\n📊 Jami demo arizalari: "+count.demos+"\n\nShaxsiy ma’lumotlar Super Admin panelida.",protect_content:true});
 }catch{console.warn("Group count notification unavailable")}
}
async function businessRegistrationNotice(v){
 try{const chat=await businessGroup();if(!chat)return;if(!await businessGroupAllowed(chat))return businessCountNotice("Yangi foydalanuvchi");
 const db=await storage(),count=(await db.unsafe("SELECT COUNT(*)::int AS total FROM mezon_bot_business_profiles"))[0].total;
 await api("sendMessage",{chat_id:chat,text:"👤 <b>MEZON | YANGI FOYDALANUVCHI</b>\n\n👤 <b>Ism:</b> "+esc(v.full_name)+"\n📍 <b>Hudud:</b> "+esc(v.region)+"\n📱 <b>Telefon:</b> "+esc(v.phone)+"\n\n📊 <b>Jami ro‘yxatdan o‘tganlar:</b> "+count,parse_mode:"HTML",protect_content:true});
 }catch{console.warn("Registration notice unavailable")}
}
async function registerAsk(id,lang,d){
 const prompts=[["👤 1/3 · Ism-familiyangiz","👤 1/3 · Имя и фамилия"],["📍 2/3 · Viloyat, tuman yoki shahar (uy manzili shart emas)","📍 2/3 · Регион, район или город (без домашнего адреса)"],["📱 3/3 · Telefon raqamingiz","📱 3/3 · Номер телефона"]];
 if(d.step===3){const v=d.data;return send(id,proT(lang,"📋 <b>Ma’lumotlaringizni tekshiring</b>","📋 <b>Проверьте данные</b>")+"\n\n"+[["👤",v.full_name],["📍",v.region],["📱",v.phone]].map(([icon,value])=>icon+" "+esc(value)).join("\n"),proKeys([[proBtn(proT(lang,"✅ Tasdiqlash","✅ Подтвердить"),"reg:confirm")],[proBtn(proT(lang,"✏️ Qayta to‘ldirish","✏️ Заполнить заново"),"reg:agree")],proCancel(lang)]))}
 if(d.step===2)return send(id,proT(lang,...prompts[2]),{keyboard:[[{text:proT(lang,"📱 Telefon raqamimni ulashish","📱 Поделиться номером"),request_contact:true}],[{text:"/cancel"}]],resize_keyboard:true,one_time_keyboard:true});
 return send(id,proT(lang,...prompts[d.step]),proKeys([proCancel(lang)]))
}
async function registrationGate(id,u,lang,key,m,raw){
 if(await businessProfile(id))return false;
 if(key==="pro:reg:agree"){const d={mode:"register",step:0,data:{}};await proSave(id,d);await registerAsk(id,lang,d);return true}
 if(key==="pro:cancel"||key==="pro:home"){await proClear(id);await send(id,proT(lang,"Ro‘yxatdan o‘tish bekor qilindi.","Регистрация отменена."),{remove_keyboard:true})}
 const d=await proDraft(id);
 if(d?.mode==="register"){
  if(key==="pro:reg:confirm"&&d.step===3){
   const db=await storage(),v=d.data;const rows=await db.unsafe("INSERT INTO mezon_bot_business_profiles(telegram_user_id,full_name,region,phone,source) VALUES($1,$2,$3,$4,COALESCE((SELECT source FROM mezon_bot_v4_sources WHERE telegram_user_id=$1),'direct')) ON CONFLICT(telegram_user_id) DO NOTHING RETURNING telegram_user_id",[id,v.full_name,v.region,v.phone]);
   await recordPhone(u,v.phone);await proClear(id);if(rows.length)await businessRegistrationNotice(v);await proHome(id,lang);return true
  }
  if(m&&d.step<3&&!raw.startsWith("/")){
   let value=raw;if(d.step===2){if(m.contact){if(m.contact.user_id!==id){await send(id,"Faqat o‘z raqamingizni ulashing.");return true}value=String(m.contact.phone_number)}value=value.replace(/[\s()-]/g,"");if(!/^\+?\d{9,15}$/.test(value)){await registerAsk(id,lang,d);return true}}
   else if(value.length<2||value.length>120){await registerAsk(id,lang,d);return true}
   d.data[["full_name","region","phone"][d.step]]=value;d.step++;await proSave(id,d);if(d.step===3)await send(id,proT(lang,"Telefon qabul qilindi.","Номер принят."),{remove_keyboard:true});await registerAsk(id,lang,d);return true
  }
  await registerAsk(id,lang,d);return true
 }
 await send(id,proT(lang,"<b>MEZON</b>\n\nRo‘yxatdan o‘tish ixtiyoriy. Ism, hudud va telefon MEZON jamoasiga, ruxsatli yopiq CRM guruhiga yuborilishi mumkin. Uy manzili, parol yoki karta raqamini yozmang. /privacy va /delete mavjud.","<b>MEZON</b>\n\nРегистрация добровольна. Имя, регион и телефон могут передаваться команде MEZON и закрытой группе CRM. Не указывайте домашний адрес, пароль или данные карты. /privacy и /delete."),proKeys([[proBtn(proT(lang,"✅ Ro‘yxatdan o‘tish","✅ Зарегистрироваться"),"reg:agree")],[{text:proT(lang,"🌐 MEZON haqida","🌐 О MEZON"),url:PRO_SITE}],proCancel(lang)]));return true
}


const V4_BOT="https://t.me/mezonplatformbot",V4_INSTAGRAM="https://www.instagram.com/mezonplatform/",V4_CONTACT="https://t.me/oybek_coders";
const V4_LABELS={demo:"pro:v4:demo",about:"pro:v4:about",video:"pro:guides",contact:"pro:v4:contact"};
async function v4Get(key){const db=await storage();return (await db.unsafe("SELECT value FROM mezon_bot_business_settings WHERE key=$1",["v4_"+key]))[0]?.value||""}
async function v4Set(key,value){const db=await storage();await db.unsafe("INSERT INTO mezon_bot_business_settings(key,value) VALUES($1,$2) ON CONFLICT(key) DO UPDATE SET value=EXCLUDED.value",["v4_"+key,value])}
async function v4Source(id,raw){const db=await storage(),tag=String(raw.split(/\s+/)[1]||"").toLowerCase();const source=["card","instagram","website"].includes(tag)?tag:"direct";await db.unsafe("INSERT INTO mezon_bot_v4_sources(telegram_user_id,source) VALUES($1,$2) ON CONFLICT(telegram_user_id) DO NOTHING",[id,source])}
async function v4Stats(){const db=await storage();return (await db.unsafe("SELECT (SELECT COUNT(*)::int FROM mezon_bot_business_profiles) AS registered,(SELECT COUNT(*)::int FROM mezon_bot_business_profiles WHERE (created_at AT TIME ZONE 'Asia/Tashkent')::date=(NOW() AT TIME ZONE 'Asia/Tashkent')::date) AS today,(SELECT COUNT(*)::int FROM mezon_bot_leads_v2) AS demos,(SELECT COUNT(*)::int FROM mezon_bot_leads_v2 WHERE (created_at AT TIME ZONE 'Asia/Tashkent')::date=(NOW() AT TIME ZONE 'Asia/Tashkent')::date) AS demos_today,(SELECT COUNT(*)::int FROM mezon_bot_leads_v2 WHERE status='won') AS won,(SELECT COUNT(*)::int FROM mezon_bot_business_profiles WHERE source='card') AS card,(SELECT COUNT(*)::int FROM mezon_bot_business_profiles WHERE source='instagram') AS instagram,(SELECT COUNT(*)::int FROM mezon_bot_business_profiles WHERE source='website') AS website,(SELECT COUNT(*)::int FROM mezon_bot_business_profiles WHERE source='direct') AS direct"))[0]}
function v4StatsText(s){return "👥 Ro‘yxatdan o‘tganlar: "+s.registered+" (bugun "+s.today+")\n📋 Demo arizalari: "+s.demos+" (bugun "+s.demos_today+")\n✅ Mijoz bo‘lgan arizalar: "+s.won+"\n\n📣 Manbalar\nVizitka: "+s.card+"\nInstagram: "+s.instagram+"\nSayt: "+s.website+"\nBevosita: "+s.direct}
async function v4Daily(){
 try{const p=Object.fromEntries(new Intl.DateTimeFormat("en-CA",{timeZone:"Asia/Tashkent",year:"numeric",month:"2-digit",day:"2-digit",hour:"2-digit",hourCycle:"h23"}).formatToParts(new Date()).map(x=>[x.type,x.value]));if(Number(p.hour)<20)return;
 const group=await businessGroup();if(!group)return;const info=await api("getChat",{chat_id:group});if(!["group","supergroup"].includes(info.type)||info.username||info.active_usernames?.length)return;
 const db=await storage(),day=p.year+"-"+p.month+"-"+p.day,rows=await db.unsafe("INSERT INTO mezon_bot_v4_reports(day) VALUES($1) ON CONFLICT(day) DO NOTHING RETURNING day",[day]);if(!rows.length)return;
 try{await send(group,"📊 <b>MEZON | Kunlik hisobot</b>\n"+day+"\n\n"+v4StatsText(await v4Stats()))}catch{await db.unsafe("DELETE FROM mezon_bot_v4_reports WHERE day=$1",[day]);console.warn("Daily report delivery failed")}
 }catch{console.warn("Daily report check failed")}
}
const v4Rows=(lang,rows)=>proKeys([...rows,proBack(lang)]);
const v4Btn=(lang,uz,ru,k)=>proBtn(proT(lang,uz,ru),k);
async function v4Admin(id,cmd,raw,key){
 if(!isAdmin(id))return false;
 if(cmd==="/admin4"||key==="pro:v4:admin"){await send(id,"<b>MEZON | Admin 360°</b>\n\n/videos — video yuklash\n/video_delete pos uz — video o‘chirish\n/set4 home_uz Matn\n/set4 tariff_uz Tarif matni\n/set4 faq_uz Savol-javob\n/set4 label_demo_uz Tugma nomi\nDemo/about/video/contact; uz/ru. /reset4 kalit — standartga qaytarish.\n/broadcast Matn — xabar namunasi",v4Rows("uz",[[proBtn("📋 CRM","v4:admincrm"),proBtn("📊 Statistika","v4:adminstats")],[proBtn("🔗 Marketing havolalari","v4:marketing")]]));return true}
 if(key==="pro:v4:admincrm"){await adminLeads(id);return true}
 if(key==="pro:v4:adminstats"||cmd==="/marketing"){await send(id,"<b>📊 MEZON | Statistika</b>\n\n"+v4StatsText(await v4Stats()),v4Rows("uz",[[proBtn("Admin 360°","v4:admin")]]));return true}
 if(key==="pro:v4:marketing"){await send(id,"<b>Marketing havolalari</b>\n\nVizitka: "+V4_BOT+"?start=card\nInstagram: "+V4_BOT+"?start=instagram\nSayt: "+V4_BOT+"?start=website\n\nFaqat maxsus havola orqali birinchi kirish manbasi hisoblanadi.",v4Rows("uz",[[proBtn("Admin 360°","v4:admin")]]));return true}
 if(cmd==="/set4"||cmd==="/reset4"){const match=/^\/(?:set4|reset4)(?:@\w+)?\s+((?:home|tariff|faq)_(?:uz|ru)|label_(?:demo|about|video|contact)_(?:uz|ru))(?:\s+([\s\S]+))?$/.exec(raw);if(!match){await send(id,"/set4 home_uz Matn");return true}const val=cmd==="/reset4"?"":String(match[2]||"").trim(),limit=match[1].startsWith("label_")?50:1800;if(val.length>limit||(!val&&cmd==="/set4")){await send(id,"Matn uzunligini tekshiring.");return true}await v4Set(match[1],val);await send(id,"✅ Sozlama saqlandi.");return true}
 if(cmd==="/video_delete"){const m=/^\/video_delete(?:@\w+)?\s+(pos|stock|debts|staff|intro)\s+(uz|ru)$/.exec(raw);if(!m){await send(id,"/video_delete pos uz");return true}const db=await storage();await db.unsafe("DELETE FROM mezon_bot_pro_videos WHERE topic=$1 AND language=$2",[m[1],m[2]]);await send(id,"Video havolasi olib tashlandi.");return true}
 if(cmd==="/broadcast"){const body=raw.replace(/^\/broadcast(?:@\w+)?\s*/,"").trim();if(!body||body.length>1200){await send(id,"/broadcast Matn (1–1200 belgi)");return true}const db=await storage(),cid=crypto.randomUUID();await db.unsafe("INSERT INTO mezon_bot_v4_campaigns(id,body,created_by) VALUES($1,$2,$3)",[cid,body,id]);const n=(await db.unsafe("SELECT COUNT(*)::int AS total FROM mezon_bot_business_profiles WHERE marketing_opt_in=TRUE"))[0].total;await send(id,"<b>Xabar namunasi</b>\n\n"+esc(body)+"\n\nRozilik berganlar: "+n+"\nBir yuborishda 100 tagacha. Tasdiqlamasangiz yuborilmaydi.",proKeys([[proBtn("✅ Yuborishni tasdiqlash","v4:send:"+cid)],proBack("uz")]));return true}
 if(key.startsWith("pro:v4:send:")){const cid=key.slice("pro:v4:send:".length),db=await storage();const rows=await db.unsafe("UPDATE mezon_bot_v4_campaigns SET status='sending' WHERE id=$1 AND created_by=$2 AND status='draft' AND created_at>NOW()-INTERVAL '1 hour' RETURNING body",[cid,id]);if(!rows.length){await send(id,"Xabar avval ishlangan yoki muddati o‘tgan.");return true}void v4Broadcast(cid,rows[0].body,id);await send(id,"Yuborish boshlandi.");return true}
 return false
}
async function v4Broadcast(cid,body,admin){
 try{const db=await storage(),rows=await db.unsafe("SELECT telegram_user_id FROM mezon_bot_business_profiles WHERE marketing_opt_in=TRUE ORDER BY telegram_user_id LIMIT 100");let success=0,failed=0;for(const row of rows){const uid=row.telegram_user_id;const claim=await db.unsafe("INSERT INTO mezon_bot_v4_deliveries(campaign_id,telegram_user_id) SELECT $1,$2 WHERE EXISTS(SELECT 1 FROM mezon_bot_business_profiles WHERE telegram_user_id=$2 AND marketing_opt_in=TRUE) ON CONFLICT DO NOTHING RETURNING telegram_user_id",[cid,uid]);if(!claim.length)continue;try{await send(String(uid),"📢 <b>MEZON yangiliklari</b>\n\n"+esc(body),proKeys([[proBtn("🔕 Yangiliklarni o‘chirish","v4:optout")]]));success++;await db.unsafe("UPDATE mezon_bot_v4_deliveries SET status='sent' WHERE campaign_id=$1 AND telegram_user_id=$2",[cid,uid])}catch{failed++;await db.unsafe("UPDATE mezon_bot_v4_deliveries SET status='failed' WHERE campaign_id=$1 AND telegram_user_id=$2",[cid,uid])}await new Promise(r=>setTimeout(r,150))}await db.unsafe("UPDATE mezon_bot_v4_campaigns SET status='done' WHERE id=$1",[cid]);await send(admin,"✅ Yuborildi: "+success+"\nYetkazilmadi: "+failed)}catch{console.warn("Campaign interrupted")}
}
async function v4Profile(id,lang){const db=await storage(),x=(await db.unsafe("SELECT full_name,region,phone,marketing_opt_in FROM mezon_bot_business_profiles WHERE telegram_user_id=$1",[id]))[0];if(!x)return proHome(id,lang);return send(id,proT(lang,"<b>👤 Shaxsiy profil</b>","<b>👤 Профиль</b>")+"\n\n👤 "+esc(x.full_name)+"\n📍 "+esc(x.region)+"\n📱 "+esc(x.phone),v4Rows(lang,[[v4Btn(lang,"Ismni tahrirlash","Изменить имя","v4:edit:name"),v4Btn(lang,"Hududni tahrirlash","Изменить регион","v4:edit:region")],[v4Btn(lang,"Telefonni yangilash","Изменить номер","v4:edit:phone")],[v4Btn(lang,x.marketing_opt_in?"🔕 Yangiliklarni o‘chirish":"🔔 Yangiliklarga obuna",x.marketing_opt_in?"🔕 Отписаться":"🔔 Подписаться",x.marketing_opt_in?"v4:optout":"v4:optin")],[v4Btn(lang,"Maxfiylik","Конфиденциальность","privacy")]]))}
async function v4Handle(id,u,lang,key,m,raw,cmd){
 if(key==="pro:v4:demo"){await proClear(id);await send(id,proT(lang,"<b>🚀 Demo markazi</b>\n7 kunlik demo arizasi yoki namunaviy savdo.","<b>🚀 Демо-центр</b>\nЗаявка на 7 дней или учебная продажа."),v4Rows(lang,[[v4Btn(lang,"📝 Demo uchun ariza","📝 Заявка","demo")],[v4Btn(lang,"🖥 Interaktiv demo","🖥 Учебное демо","v4:sample")],[v4Btn(lang,"📋 Arizam holati","📋 Моя заявка","status")]]));return true}
 if(key==="pro:v4:about"){await proClear(id);await send(id,proT(lang,"<b>🏢 MEZON haqida</b>\nSavdo va biznesni boshqarish tizimi.","<b>🏢 О MEZON</b>\nУправление торговлей и бизнесом."),v4Rows(lang,[[{text:proT(lang,"🌐 Rasmiy sayt","🌐 Сайт"),url:PRO_SITE}],[v4Btn(lang,"📊 Imkoniyatlar","📊 Возможности","features"),v4Btn(lang,"🏪 Kimlar uchun?","🏪 Для кого?","v4:audience")],[v4Btn(lang,"💳 Tariflar","💳 Тарифы","v4:tariff"),v4Btn(lang,"⭐ Afzalliklar","⭐ Преимущества","v4:benefits")]]));return true}
 if(key==="pro:v4:contact"){await proClear(id);await send(id,proT(lang,"<b>💬 Bog‘lanish</b>","<b>💬 Контакты</b>"),v4Rows(lang,[[v4Btn(lang,"💬 Operatorga yozish","💬 Написать оператору","support")],[{text:"Telegram",url:V4_CONTACT},{text:"Instagram",url:V4_INSTAGRAM}],[v4Btn(lang,"📞 Telefon","📞 Телефон","v4:phone"),v4Btn(lang,"❓ Savol-javob","❓ Вопросы","v4:faq")],[v4Btn(lang,"👤 Profil","👤 Профиль","v4:profile")]]));return true}
 if(key==="pro:v4:phone"){await send(id,"📞 +998 91 910 26 22",v4Rows(lang,[[v4Btn(lang,"Orqaga","Назад","v4:contact")]]));return true}
 if(key==="pro:v4:audience"){await send(id,proT(lang,"🏪 Oziq-ovqat, kiyim-kechak, qurilish mollari, yem-ozuqa va boshqa savdo korxonalari.","🏪 Продукты, одежда, стройматериалы, корма и другие торговые предприятия."),v4Rows(lang,[[v4Btn(lang,"Orqaga","Назад","v4:about")]]));return true}
 if(key==="pro:v4:benefits"){await send(id,proT(lang,"📊 Savdo va qoldiq nazorati\n💰 Qarz va to‘lovlar hisobi\n👥 Xodimlar boshqaruvi\n🎁 7 kunlik demo arizasi","📊 Продажи и остатки\n💰 Долги и платежи\n👥 Сотрудники\n🎁 Заявка на демо"),v4Rows(lang,[[v4Btn(lang,"Orqaga","Назад","v4:about")]]));return true}
 if(key==="pro:v4:faq"||key==="pro:v4:tariff"){const faq=key.endsWith("faq"),custom=await v4Get((faq?"faq_":"tariff_")+lang);const fallback=faq?proT(lang,"❓ Demo qanday olinadi?\nDemo olish → ariza yuborish.\n\nDemo avtomatik ochiladimi?\nAdministrator arizani ko‘rib chiqadi.\n\nVideo qayerda?\nVideo qo‘llanmalar bo‘limida.","❓ Как получить демо?\nОформите заявку. Администратор рассмотрит её.\n\nГде инструкции?\nВ разделе видео."):proT(lang,"💳 7 kunlik bepul demo. Amaldagi tariflar uchun administrator bilan bog‘laning.","💳 Бесплатное демо на 7 дней. Тарифы уточните у администратора.");await send(id,custom?esc(custom):fallback,v4Rows(lang,[[v4Btn(lang,"💬 Bog‘lanish","💬 Контакты","v4:contact")]]));return true}
 if(key==="pro:v4:sample"){await proSave(id,{mode:"sample",qty:0});await v4Sample(id,lang,0);return true}
 if(["pro:v4:sample:add","pro:v4:sample:minus","pro:v4:sample:pay"].includes(key)){const d=await proDraft(id);if(d?.mode!=="sample"){await proSave(id,{mode:"sample",qty:0});await v4Sample(id,lang,0);return true}if(key.endsWith(":pay")){if(d.qty<1){await v4Sample(id,lang,0);return true}await proClear(id);await send(id,proT(lang,"✅ Namunaviy savdo yakunlandi.","✅ Учебная продажа завершена.")+"\n"+d.qty+" × 12 000 = "+(d.qty*12000)+" so‘m\n"+proT(lang,"Haqiqiy savdo, pul yoki ombor o‘zgarmadi.","Реальные деньги и склад не изменились."),v4Rows(lang,[[v4Btn(lang,"📝 Demo arizasi","📝 Заявка","demo")]]));return true}d.qty=Math.min(10,Math.max(0,d.qty+(key.endsWith("add")?1:-1)));await proSave(id,d);await v4Sample(id,lang,d.qty);return true}
 if(key==="pro:v4:profile"){await proClear(id);await v4Profile(id,lang);return true}
 if(key==="pro:v4:optin"){await send(id,proT(lang,"MEZON yangiliklari va aksiyalarini Telegram orqali olishni xohlaysizmi? Istalgan vaqtda bekor qilishingiz mumkin.","Хотите получать новости и акции MEZON? Отписка доступна в любой момент."),v4Rows(lang,[[v4Btn(lang,"✅ Roziman","✅ Согласен","v4:optin:yes")]]));return true}
 if(key==="pro:v4:optout"||key==="pro:v4:optin:yes"){const db=await storage(),yes=key.endsWith(":yes");await db.unsafe("UPDATE mezon_bot_business_profiles SET marketing_opt_in=$1 WHERE telegram_user_id=$2",[yes,id]);await send(id,yes?proT(lang,"Obuna yoqildi.","Подписка включена."):proT(lang,"Yangiliklar o‘chirildi.","Подписка отключена."),v4Rows(lang,[[v4Btn(lang,"Profil","Профиль","v4:profile")]]));return true}
 if(key.startsWith("pro:v4:edit:")){const field=key.split(":").at(-1);if(!["name","region","phone"].includes(field))return true;await proSave(id,{mode:"v4edit",field});if(field==="phone")await send(id,proT(lang,"Faqat o‘z kontaktingizni yuboring.","Отправьте свой контакт."),{keyboard:[[{text:proT(lang,"📱 Kontaktim","📱 Мой контакт"),request_contact:true}],[{text:"/cancel"}]],resize_keyboard:true,one_time_keyboard:true});else await send(id,field==="name"?proT(lang,"Yangi ism-familiya","Новое имя"):proT(lang,"Viloyat, tuman yoki shahar. Uy manzili shart emas.","Регион или город, без домашнего адреса."),proKeys([proCancel(lang)]));return true}
 const d=await proDraft(id);if(d?.mode==="v4edit"&&m&&!cmd.startsWith("/")){let value=raw;if(d.field==="phone"){if(m.contact?.user_id!==id){await send(id,"Faqat o‘z kontaktingizni ulashing.");return true}value=String(m.contact.phone_number).replace(/[\s()-]/g,"");if(!/^\+?\d{9,15}$/.test(value))return true}else if(value.length<2||value.length>120){await send(id,"2–120 belgi kiriting.");return true}const field=({name:"full_name",region:"region",phone:"phone"})[d.field];if(!field)return true;await proSave(id,{mode:"v4editConfirm",field,value});if(d.field==="phone")await send(id,"Telefon qabul qilindi.",{remove_keyboard:true});await send(id,proT(lang,"Yangi qiymatni tasdiqlang: ","Подтвердите: ")+esc(value),v4Rows(lang,[[v4Btn(lang,"✅ Saqlash","✅ Сохранить","v4:editconfirm")]]));return true}
 if(key==="pro:v4:editconfirm"&&d?.mode==="v4editConfirm"&&["full_name","region","phone"].includes(d.field)){const db=await storage();await db.unsafe("UPDATE mezon_bot_business_profiles SET "+d.field+"=$1 WHERE telegram_user_id=$2",[d.value,id]);if(d.field==="phone")await recordPhone(u,d.value);await proClear(id);await v4Profile(id,lang);return true}
 return false
}
async function v4Sample(id,lang,qty){return send(id,proT(lang,"<b>🖥 Namunaviy POS</b>\nSinov ma’lumotlari · Haqiqiy savdo emas\n\nMahsulot: Sut","<b>🖥 Учебная касса</b>\nТестовые данные · Не реальная продажа\n\nТовар: Молоко")+"\n12 000 so‘m × "+qty+"\nJami: "+(qty*12000)+" so‘m",v4Rows(lang,[[proBtn("−","v4:sample:minus"),proBtn("+","v4:sample:add")],[v4Btn(lang,"✅ Sinov savdosini yakunlash","✅ Завершить тест","v4:sample:pay")]]))}

async function processUpdate(update){
 if(await businessGroupUpdate(update))return;
 const q=update.callback_query,m=update.message,u=q?.from||m?.from;
 if(!u||u.is_bot||((q?.message?.chat?.type||m?.chat?.type)!=="private"))return;
 const id=u.id,raw=String(m?.text||"").trim(),cmd=raw.split(/\s+/)[0].split("@")[0];
 if(m&&await proVideoAdmin(id,m,cmd))return;
 let key=q?.data||"";
 if(key.startsWith("admin:")||key.startsWith("lead:")||["/admin","/leads","/stats","/myid"].includes(cmd))return legacyProcessUpdate(update);
 if(cmd==="/support_admin"){if(isAdmin(id))return proAdminSupport(id);return}
 const lang=await proLang(id);
 if(q){await api("answerCallbackQuery",{callback_query_id:q.id}).catch(()=>{});if(!key.startsWith("pro:")){key=({home:"pro:home",demo:"pro:demo",agree:"pro:agree",features:"pro:features",contact:"pro:support",tour:"pro:guides",cancel:"pro:cancel"})[key]||"pro:home"}}
 else if(cmd==="/start"){await recordStart(u);await v4Source(id,raw);key="pro:home"}
 else if(cmd==="/delete"){await proClear(id);const db=await storage();const sent=await db.unsafe("SELECT g.chat_id,g.message_id FROM mezon_bot_business_group_messages g JOIN mezon_bot_leads_v2 l ON l.id=g.lead_id WHERE l.telegram_user_id=$1",[id]);for(const x of sent){await api("deleteMessage",{chat_id:String(x.chat_id),message_id:Number(x.message_id)}).catch(()=>{})}await db.unsafe("DELETE FROM mezon_bot_business_group_messages WHERE lead_id IN (SELECT id FROM mezon_bot_leads_v2 WHERE telegram_user_id=$1)",[id]);await db.unsafe("DELETE FROM mezon_bot_pro_support WHERE telegram_user_id=$1",[id]);await db.unsafe("DELETE FROM mezon_bot_pro_preferences WHERE telegram_user_id=$1",[id]);await db.unsafe("DELETE FROM mezon_bot_v4_sources WHERE telegram_user_id=$1",[id]);await db.unsafe("DELETE FROM mezon_bot_v4_deliveries WHERE telegram_user_id=$1",[id]);await db.unsafe("DELETE FROM mezon_bot_business_profiles WHERE telegram_user_id=$1",[id]);return legacyProcessUpdate(update)}
 else if(cmd.startsWith("/")){key=({"/demo":"pro:demo","/features":"pro:features","/contact":"pro:support","/status":"pro:status","/language":"pro:language","/guides":"pro:guides","/privacy":"pro:privacy","/cancel":"pro:cancel","/platform":"pro:v4:about","/profile":"pro:v4:profile","/news":"pro:v4:profile","/stopnews":"pro:v4:optout","/admin4":"pro:v4:admin"})[cmd]||"pro:home"}
 if(await v4Admin(id,cmd,raw,key))return;
 if(key==="pro:v4:optout"){await v4Handle(id,u,lang,key,m,raw,cmd);return}
 if(!["pro:privacy","pro:language","pro:lang:uz","pro:lang:ru"].includes(key)&&await registrationGate(id,u,lang,key,m,raw))return;
 if(key!=="pro:home"&&key!=="pro:cancel"&&await v4Handle(id,u,lang,key,m,raw,cmd))return;
 if(key==="pro:home"||key==="pro:cancel"){await proClear(id);if(!q)await send(id,proT(lang,"Bosh menyu","Главное меню"),{remove_keyboard:true});return proHome(id,lang,q?.message?.message_id)}
 if(key==="pro:language")return send(id,"Tilni tanlang / Выберите язык",proKeys([[proBtn("🇺🇿 O‘zbekcha","lang:uz"),proBtn("🇷🇺 Русский","lang:ru")]]));
 if(key==="pro:lang:uz"||key==="pro:lang:ru"){const l=key.slice(-2);await proSetLang(id,l);return proHome(id,l)}
 if(key==="pro:demo"){await proClear(id);return send(id,proT(lang,"<b>7 kunlik demo</b>\n\nIsm, do‘kon nomi va telefon raqamingiz MEZON administratorlari hamda ularning yopiq CRM guruhiga yuboriladi. Demo administrator tomonidan faollashtiriladi. Davom etasizmi?","<b>Демо на 7 дней</b>\n\nИмя, магазин и телефон будут переданы администраторам MEZON и их закрытой CRM-группе. Демо активирует администратор. Продолжить?"),proKeys([[proBtn(proT(lang,"✅ Roziman, boshlash","✅ Согласен, начать"),"agree")],proCancel(lang)]))}
 if(key==="pro:agree"){const p=await businessProfile(id);if(!p)return;const d={mode:"demo",version:4,step:0,key:crypto.randomUUID(),data:{full_name:p.full_name,phone:p.phone}};await proSave(id,d);return proAsk(id,lang,d)}
 if(key==="pro:status")return proStatus(id,lang);
 if(key==="pro:features")return send(id,proT(lang,"<b>📊 MEZON imkoniyatlari</b>\n\n• POS va kassa\n• Ombor nazorati\n• Qarz va to‘lovlar\n• Xodimlar va davomat\n• Biznes hisobotlari","<b>📊 Возможности MEZON</b>\n\n• POS и касса\n• Контроль склада\n• Долги и платежи\n• Сотрудники и посещаемость\n• Бизнес-отчёты"),proKeys([proBack(lang)]));
 if(key==="pro:privacy")return send(id,proT(lang,"<b>🔒 Maxfiylik</b>\nBot Telegram ID va tilni saqlaydi. Demo ma’lumotlari MEZON administratorlari va ularning yopiq CRM guruhiga, operator savollari MEZON jamoasiga uzatiladi. Parol, karta raqami yoki maxfiy ma’lumot yubormang. /delete bot bazasidagi ariza, profil va murojaatlarni o‘chiradi; Telegram chatidagi oldingi xabarlar qolishi mumkin.","<b>🔒 Конфиденциальность</b>\nБот хранит Telegram ID и язык. Заявки передаются администраторам MEZON и их закрытой CRM-группе, вопросы — команде MEZON. Не отправляйте пароли, номера карт и секретные данные. /delete удаляет заявки, профиль и обращения из базы бота; прежние сообщения в Telegram могут остаться."),proKeys([proBack(lang)]));
 if(key==="pro:guides"){const rows=[["intro","Tizim bilan tanishish","Знакомство"],["pos","Savdo va POS","Продажи и POS"],["stock","Ombor","Склад"],["debts","Qarzlar","Долги"],["staff","Xodimlar","Сотрудники"]].map(([k,uz,ru])=>[proBtn(proT(lang,uz,ru),"guide:"+k)]);return send(id,proT(lang,"<b>🎬 Qo‘llanmalar</b>","<b>🎬 Инструкции</b>"),proKeys([...rows,proBack(lang)]))}
 if(key.startsWith("pro:guide:")){const name=key.slice(10);const content={intro:["MEZON savdo, ombor va moliyani birlashtiradi. Demo arizasini yuboring.","MEZON объединяет продажи, склад и финансы. Оставьте заявку."],pos:["POS bo‘limida mahsulotni tanlang, miqdor va to‘lov usulini tekshiring, savdoni tasdiqlang.","В POS выберите товар, проверьте количество и способ оплаты, подтвердите продажу."],stock:["Omborda mahsulot kartasini oching, kirim va qoldiqni tekshiring.","На складе откройте карточку товара, проверьте приход и остаток."],debts:["Qarzlar bo‘limida mijozni tanlang, qarz qoldig‘i va to‘lov tarixini ko‘ring.","В разделе долгов выберите клиента и проверьте баланс и историю оплат."],staff:["Xodimlar bo‘limida ish jadvali, davomat va hisob-kitobni ko‘ring.","В разделе сотрудников проверьте график, посещаемость и расчёты."]};if(!content[name])return proHome(id,lang);if(await proSendGuideVideo(id,lang,name))return;const url=String(Bun.env["GUIDE_"+name.toUpperCase()+"_URL"]||"");const rows=[];if(/^https:\/\/[^\s]+$/.test(url))rows.push([{text:proT(lang,"▶️ Video","▶️ Видео"),url}]);else rows.push([{text:proT(lang,"Rasmiy sayt","Официальный сайт"),url:PRO_SITE}]);return send(id,proT(lang,...content[name])+(rows[0][0].url?"":"\n\n"+proT(lang,"Video hali joylanmagan.","Видео пока не добавлено.")),proKeys([...rows,proBack(lang)]))}
 if(key==="pro:support"){await proSave(id,{mode:"support"});return send(id,proT(lang,"Savolingizni yozing. U MEZON administratoriga yuboriladi. Parol yoki karta ma’lumotini yubormang.","Напишите вопрос. Он будет передан администратору MEZON. Не отправляйте пароли или данные карт."),proKeys([proCancel(lang)]))}
 const d=await proDraft(id);if(!d)return proHome(id,lang);
 if(d.mode==="support"&&m){if(raw.length<3||raw.length>1000)return send(id,proT(lang,"Savolni 3–1000 belgi orasida yozing.","Введите вопрос от 3 до 1000 символов."));const db=await storage();const rows=await db.unsafe("INSERT INTO mezon_bot_pro_support(telegram_user_id,question,update_id) VALUES($1,$2,$3) ON CONFLICT(update_id) DO NOTHING RETURNING id",[id,raw,update.update_id]);await proClear(id);if(rows[0])for(const admin of ADMIN_IDS){try{await send(Number(admin),"<b>💬 MEZON operator #"+rows[0].id+"</b>\nID: "+id+"\n"+esc(raw))}catch{console.warn("Support notify failed")}}return send(id,proT(lang,"✅ Murojaat saqlandi. Administrator ko‘rib chiqishi mumkin.","✅ Обращение сохранено. Администратор сможет его рассмотреть."),proKeys([proBack(lang)]))}

 if(d.mode!=="demo")return proHome(id,lang);
 if(d.version!==4){await proClear(id);return send(id,proT(lang,"Ariza shakli yangilandi. Qayta boshlang.","Форма заявки обновлена. Начните заново."),proMenu(lang))}
 if(key==="pro:confirm"&&d.step===3){
  const db=await storage(),v=d.data;
  const same=(await db.unsafe("SELECT id FROM mezon_bot_leads_v2 WHERE telegram_user_id=$1 AND lower(trim(shop_name))=lower(trim($2)) AND regexp_replace(phone,'[^0-9]','','g')=regexp_replace($3,'[^0-9]','','g') AND status IN ('new','contacted','demo') ORDER BY id DESC LIMIT 1",[id,v.shop_name,v.phone]))[0];
  if(same){await proClear(id);return send(id,proT(lang,"Bu do‘kon uchun faol arizangiz bor: #","У вас уже есть активная заявка: #")+same.id,proMenu(lang))}
  const rows=await db.unsafe("INSERT INTO mezon_bot_leads_v2(telegram_user_id,full_name,shop_name,shop_type,phone,location,pro_request_key) VALUES($1,$2,$3,$4,$5,$6,$7) ON CONFLICT(pro_request_key) DO NOTHING RETURNING id",[id,v.full_name,v.shop_name,v.shop_type,v.phone,v.location,d.key]);
  const saved=rows[0]||(await db.unsafe("SELECT id FROM mezon_bot_leads_v2 WHERE pro_request_key=$1 AND telegram_user_id=$2",[d.key,id]))[0];if(!saved)throw Error("Lead not saved");
  await proClear(id);try{await recordPhone(u,v.phone)}catch{console.warn("Phone statistics update failed")}
  if(rows[0]){const delivered=await businessNotify(Number(saved.id));if(!delivered)await notifyAdmins(saved.id,v)}
  return send(id,proT(lang,"✅ Arizangiz qabul qilindi. Raqami: #","✅ Заявка принята. Номер: #")+saved.id+"\n"+proT(lang,"MEZON jamoasi siz bilan bog‘lanadi.","Команда MEZON свяжется с вами."),proMenu(lang))
 }

 if(d.step===1&&key.startsWith("pro:type:")){const i=Number(key.slice(9));if(Number.isInteger(i)&&PRO_TYPES[i])return proAdvance(id,lang,d,PRO_TYPES[i][0])}
 if(m&&d.step<3&&raw.length>=2&&raw.length<=120)return proAdvance(id,lang,d,raw);

 return proAsk(id,lang,d)
}

Bun.serve({port:PORT,hostname:"0.0.0.0",fetch:async req=>{
 const url=new URL(req.url);
 if(url.pathname==="/"||url.pathname==="/health")return Response.json({service:"MEZON BOT BUSINESS",version:"4.0",status:"running",telegram:webhook,hasToken:Boolean(TOKEN),configured:Boolean(SECRET&&PUBLIC),landing:Boolean(LANDING)});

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
    await businessNotify(id);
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
if(TOKEN){setInterval(()=>{void v4Daily()},60000);void v4Daily()}
if(TOKEN&&SECRET&&PUBLIC.startsWith("https://")){
 void(async()=>{
  try{
   const bot=await api("getMe");
   webhook.username=bot.username||"";
   await api("setWebhook",{url:PUBLIC+"/telegram-hook",secret_token:SECRET,allowed_updates:["message","callback_query"],drop_pending_updates:false,max_connections:1});
   webhook.ok=true;webhook.error="";
   console.log("Telegram webhook connected",Boolean(bot.id));
   await api("setMyCommands",{commands:[{command:"start",description:"Bosh menyu"},{command:"demo",description:"Demo so‘rash"},{command:"features",description:"Imkoniyatlar"},{command:"platform",description:"MEZON platformasi"},{command:"contact",description:"Operator"},{command:"status",description:"Arizalarim"},{command:"language",description:"Til / Язык"},{command:"guides",description:"Qo‘llanmalar"},{command:"cancel",description:"Bekor qilish"},{command:"privacy",description:"Maxfiylik"},{command:"delete",description:"Arizalarni o‘chirish"},{command:"profile",description:"Shaxsiy profil"},{command:"stopnews",description:"Yangiliklarni o‘chirish"},{command:"myid",description:"Telegram ID raqamim"}]}).catch(()=>{});
  }catch(e){webhook.error=String(e).replace(/bot\d+:[\w-]+/g,"bot[REDACTED]").slice(0,170);console.error("Telegram setup error",webhook.error)}
 })();
}
