# 🧁 QANDOLAT PRO Enterprise 1.1

Pishiriq ishlab chiqaruvchi sexlar uchun FastAPI + PostgreSQL multi-tenant SaaS **ishlaydigan MVP**. MEZON bazasiga yoki kodiga tegmaydi.

## Boshlash (Windows PowerShell)

```powershell
cd qandolat-pro
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
Copy-Item .env.example .env
notepad .env
```

`.env` faylida `SUPERADMIN_EMAIL` va `SUPERADMIN_PASSWORD` ni o'zgartiring. Parol uzunligi **kamida 12 ta belgi** bo'lsin. `.env` fayli GitHub'ga qo'yilmasin. Mahalliy sinov uchun SQLite sozlangan.

```powershell
python -m uvicorn app.main:app --reload
```

Brauzer: http://127.0.0.1:8000/ . `.env` dagi Super Admin hisob bilan kiring. Chap menyudagi **Super Admin** orqali yangi sex yaratib, egasining email/parolini belgilang. So'ng **Chiqish** va sex egasi bilan qayta kiring. Yangi sexda mijoz, xomashyo, retsept, partiya va buyurtma yarating.

API hujjati: http://127.0.0.1:8000/api/docs

### Mahalliy sinov

```powershell
python -m pytest -q tests/
```

Test faqat vaqtinchalik SQLite bazasida ishlaydi, haqiqiy ishlab chiqarish bazasiga tegmaydi.

## Biznes oqimi

1. Xomashyo yarating, **Kirim +** orqali omborga kiriting.
2. Mahsulot yarating va **Retsept** tugmasidan bir dona uchun masalliqlarni yozing.
3. **Ishlab chiqarish** bo'limida partiya yarating, **Tayyorlandi** deb tasdiqlang. Masalliqlar avtomatik kamayadi, tayyor mahsulot ko'payadi.
4. Mijoz va buyurtma yarating. **To'lov** tugmasi orqali qisman/to'liq to'lov oling.
5. **Yetkazib berish** bo'limidan buyurtmaga yetkazma yarating; **Yetkazildi** tasdig'ida tayyor mahsulot kamayadi.
6. **Kassa va qarzlar** orqali natijani ko'ring. **Sifat nazorati** bo'limida partiyani tekshirishni qayd eting.

## Railway + PostgreSQL (alohida loyiha)

1. Yangi GitHub repo oching, shu papkadagi fayllarni push qiling.
2. Railway'ga **alohida project** yarating; managed PostgreSQL ulang. MEZON xizmatiga ulanmang.
3. App service uchun environment variables:

   - `DATABASE_URL=${{Postgres.DATABASE_URL}}` (Railway variable reference; Railway UI orqali kiriting)
   - `SUPERADMIN_EMAIL` — o'zingizning Super Admin emailingiz.
   - `SUPERADMIN_PASSWORD` — uzun maxfiy parol.
   - `COOKIE_SECURE=true`
   - `TELEGRAM_BOT_TOKEN` (ixtiyoriy)
   - `TELEGRAM_CHAT_ID` (ixtiyoriy)

4. Railway Dockerfile'ni avtomatik topadi. Healthcheck: `/api/health`, port `$PORT`.
5. Kirgandan so'ng Super Admin orqali sex yarating.
6. `DATABASE_URL` postgres bo'lishi shart. Railway'ga SQLite bilan deploy qilish xavfsizlik uchun bloklangan.

**Muhim:** Ushbu paket Railway'ga avtomatik deploy qilinmagan va GitHub'ga yuklanmagan. Hostingni o'rnatishda alohida credentiallar kerak.

## Backup

PostgreSQL'da `pg_dump` va `pg_restore` (PostgreSQL client binaries) o'rnatilgan server/kompyuterda:

```powershell
python scripts/backup_postgres.py
```

`DATABASE_URL` environment variable mavjud bo'lsin. Natija `backups/qandolat-full-...dump`. Skript `pg_restore --list` yordamida arxiv o'qilishini tekshiradi. **Railway container ichida lokal `.dump` faylni saqlamang** — S3, boshqa tashqi backup manzili yoki doimiy diskka xavfsiz ko'chiring, restore mashqini bajaring.

## Loyiha tuzilmasi

- `app/main.py` — API, biznes qoidalar, autentifikatsiya.
- `app/models.py` — SQLAlchemy sxemasi.
- `app/db.py` — SQLite/PostgreSQL ulanishi.
- `app/static/` — responsive HTML/CSS/JS boshqaruv paneli.
- `tests/test_workflows.py` — tenant xavfsizligi va operatsion testlar.
- `scripts/backup_postgres.py` — PostgreSQL backup yordamchisi.
- `ARCHITECTURE_UZ.md` — batafsil arxitektura va mavjud cheklovlar.

## Halol holat

Bu **ishlaydigan MVP**: retsept, ishlab chiqarish, buyurtma, kassa, qarz, xodim, sifat va dashboardning bazaviy ishlashi bor. **To'liq Enterprise ishlab chiqarish tayyorligi emas** — Alembic migratsiya, FIFO, lot-level karantin, fiskal POS, avtomatik ish haqi, qat'iy fin-hisob, backup-to-S3 va real generativ AI keyingi bosqich. Tizimning "AI" sahifasi hozircha tushuntiriladigan qoidalarga asoslangan. Telegram xabar faqat boshqaruv tugmasi bosilganda yuboriladi.


## QANDOLAT PRO 1.1 — Premium UI + Xodimlar va xarajatlar

**Yangi sahifalar:** Xarajatlar nazorati, Xodimlar 360°, Xodim topshiriqlari,
Maosh va to‘lovlar. Interfeysda SVG ikonlar, yagona rang/shrift tizimi,
moslashuvchan yon menyu, planshet va telefon uchun responsive jadvallar bor.

**Xarajat kiritish:** Xarajatlar nazorati → **Xarajat kiritish**. Kategoriyalar:
ijara, elektr/gaz/suv, transport, qadoqlash, ta’mirlash, reklama va boshqa.
Har operatsiya sanasi, summasi, usuli, izohi va kim yozgani audit bilan saqlanadi.
Joriy oy xarajatlari, maosh to‘lovlari va jami pul chiqimi alohida hisoblanadi.
**Xomashyo kirimi xarajatlar daftariga avtomatik takrorlanmaydi**; aks holda tannarx
va xarajat ikki marta hisoblanishi mumkin.

**Xodim nazorati:** Xodimlar bo‘limidan hisob yaratish, davomat belgilash;
egalik roli bilan xodimning tizimga kirishini bloklash/faollashtirish.
Topshiriqlar oynasida rahbar xodimga vazifa va muddat beradi, xodim
bajarilganini belgilaydi. Maosh bo‘limida egasi oylik stavkani belgilaydi,
ega yoki buxgalter to‘lovni qayd qiladi. Avtomatik mehnat haqi hisoblash,
soliq va avansni hisoblash hali yo‘q — bu **to‘lovlar jurnali**.

**Xavfsizlik:** Har yangi operatsiya tenant_id bilan ajratilgan, rol serverda
tekshiriladi. Boshqa sex xodimi yoki xarajatiga kirish bloklanadi.
Xodim bloklanganda uning oldingi login sessiyalari ham bekor qilinadi.

**Yangi API:**
- `GET/POST /api/expenses`; `GET /api/expenses/summary?month=YYYY-MM`
- `GET /api/staff/overview`; `PATCH /api/staff/{id}/status`
- `GET/POST /api/staff/tasks`; `PATCH /api/staff/tasks/{id}`
- `GET /api/staff/salaries`; `PUT /api/staff/{id}/salary`
- `POST /api/staff/{id}/salary-payments`

**Test:** `python -m pytest -q` — eski va yangi API sinovlari. Brauzerning
avtomatik screenshot tekshiruvi mavjud muhitda bloklangan, shuning uchun
UI’ni Windows/Chrome’da ochib vizual tekshirish tavsiya etiladi.

**Eslatma:** 1.1 jadvallari yangi qo‘shiladi (`create_all`), lekin kompleks schema
migratsiyasi uchun kelgusida Alembic kerak. Haqiqiy ishlab chiqarish uchun
backup/restore va PostgreSQL da alohida sinovlar zarur. Bu paket xizmatga
o‘zi deploy qilmaydi.

## QANDOLAT PRO Enterprise 1.2 — Cheklar, qaytarish va kameralar (2026-12-07)

### Haqiqatan qo‘shilgan imkoniyatlar

- **Buyurtma cheki:** Buyurtmalar jadvalidagi **Chek 🖨** tugmasi 58/80 mm printerga mos ichki hujjatni alohida oynada chiqaradi. Brauzerdagi **Chop etish** tugmasi printer oynasini ochadi. Qog‘oz turini **Kassa va qarzlar** bo‘limida tanlang.
- **To‘lov cheki:** **Kassa va qarzlar** > kerakli to‘lov > **Chek**. Mablag‘, sana, usul, buyurtma va joriy qarz qoldig‘i ko‘rsatiladi.
- **Qaytarish cheki:** Topshirilgan buyurtmaning **Qaytarish cheki** tugmasi oxirgi qaytarish operatsiyasini chop etadi.
- **Pul qaytarish:** Topshirilgan buyurtmada qaytarish qaydi mavjud bo‘lsa, **Pul qaytarish** orqali real qaytarilgan summani kiritish mumkin. Owner/manager ruxsati talab qilinadi; tizim mavjud qaytarish limiti oshirilishini bloklaydi. Kassa bo‘limida pul qaytarish tarixi va uning cheki bor.
- **Bekor qilish:** To‘lovi, yetkazmasi va qaytarish yozuvi bo‘lmagan, hali topshirilmagan buyurtma rahbar tomonidan sabab bilan bekor qilinadi. Yozuv o‘chirilmaydi, auditda saqlanadi.
- **Qarz daftari:** Mijozlar jadvalidagi **Qarz tarixi** tugmasi topshirilgan savdolar, to‘lov, qaytarish va haqiqatan qaytarilgan pul bo‘yicha qoldiqni ko‘rsatadi. Jami qoldiq eng oxirgi 500 buyurtma bilan cheklangan — katta ma’lumotlarda keyinchalik barcha yozuvlar uchun aggregatsion hisobot qilish zarur.
- **Kamera reyestri:** Kameralar > **+ Kamera qo‘shish**: Hikvision, Dahua, IMOU, Ezviz, TP-Link, Uniview yoki boshqa brend/modelni ro‘yxatga olish. Kamera autentifikatsiyasi yoki RTSP ma’lumotlari saqlanmaydi; jonli efir **hali ulanmagan**.

### Xavfsizlik va cheklovlar

1. Cheklar **ichki hisob hujjati** bo‘lib, **fiskal chek emas**. Rasmiy fiskal chek uchun tegishli onlayn kassa/fiskal servis integratsiyasi kerak.
2. Bevosita USB/COM/ESC-POS drayver bilan avtomatik printerga yuborish mavjud emas. Brauzerning chop etish oynasi ishlaydi. Real printer modelida 58/80 mm sozlamalarini tekshirish kerak.
3. Qaytgan pishiriqlar sifat nazoratisiz avtomatik omborga qayta kiritilmaydi. Oqimdagi qaytarishlar pul/qarz hisobiga ta’sir qiladi.
4. Camera reyestri real video integratsiya emas. Jonli video uchun modelga qarab ONVIF/RTSP, tarmoq va xavfsiz video server talab qilinadi. Kamera parollarini chatga yubormang.
5. PostgreSQL productionda migratsiya va tiklashni tekshirmasdan ishlatmaslik kerak. Dastlabki `create_all` yangi jadvallarni yaratadi, lekin professional migratsiya vositasi (Alembic) alohida bosqich bo‘lib qoladi.
6. Barcha moliyaviy hisoblar bo‘yicha mustaqil buxgalteriya va soliq tekshiruvi kerak. Lokal SQLite testlar bajarilgan; Railway/POS hardware integratsiyasi testdan o‘tmagan.

### Test

```powershell
python checks/check_receipts.py
python -m pytest tests -q
```

### Keyingi tavsiyalar

- Fiskal chek integratsiyasi (mahalliy fiskal provayder va qonunchilik talablariga mos ravishda).
- USB/Ethernet/Bluetooth ESC/POS printer agenti — ulangan qurilmaga bevosita bosish.
- Real ONVIF kameralar uchun autentifikatsiyalangan gateway va faqat rahbar uchun ekran.
- Barcha davrlar uchun paginatsiyali mijoz qarz daftari, PDF/Excel eksport.
- Kassa smenasini ochish/yopish va inkassatsiya (hozirgi kassa bo‘limida hali yo‘q).

---

## QANDOLAT PRO 1.3 — 12 ta tanlangan ishchi imkoniyat

**Ushbu paket 1.2 loyihasining davomidir.** Avvalgi API, ma'lumotlar modeli, chek va kamera reyestri saqlangan. `app/features13.py` orqali yangi endpointlar qo'shiladi. Dastur ilk ishga tushganda yangi jadvallar yaratadi. Mavjud production bazada ishga tushirishdan oldin albatta `pg_dump` backup olib, restore jarayonini sinang. Katta production uchun Alembic migratsiyalari talab qilinadi.

1. **Do'konlarga tarqatish 360°**: tayyor mahsulotni do'konga yuborish; sotilgan, qaytarilgan dona va yig'ilgan pul bo'yicha o'zgartirib bo'lmaydigan voqealar tarixi. Qoldiq qarz faqat sotilgan mahsulot bo'yicha hisoblanadi; qaytgan mahsulot tayyor omborga kiradi. Oddiy buyurtmalardan alohida hisoblanadi.
2. **Ertangi ishlab chiqarish**: sanasi ko'rsatilgan ochiq buyurtmalar, mavjud mahsulotlar va retsept asosida ishlab chiqarish rejasi va masalliq yetishmovchiligi. Avtomatik ishga tushmaydi.
3. **Haydovchi nazorati**: har bir haydovchi uchun tarqatish, sotilgan/qaytgan dona, yig'ilgan pul jamlanmasi. Pul qaydlari ruxsatga va topshiriqqa bog'langan.
4. **Kassir smenasi**: ochish/yopish, boshlang'ich pul, smena ichidagi naqd to'lovlar, xarajatlar va qaytarilgan pullardan kutilgan qoldiq. Eski operatsiyalar avtomatik import qilinmaydi. Smena ochilmagan bo'lsa, eski amallar ishlashda davom etadi va smenaga kirmaydi.
5. **Qarz muddati**: oddiy buyurtmalar uchun jadval, kechikkan qarzlar. Jadval to'lovlar bilan avtomatik taqsimlanmagan; `order_remaining` — joriy jami qoldiq.
6. **Foyda tahlili**: yetkazilgan savdo, barcha davr ishlab chiqarish tannarxi, xarajatlar, maosh to'lovlari, chiqindi asosida **taxminiy farq**. Bu sof foyda yoki sertifikatlangan buxgalteriya hisoboti emas; sotilmagan zaxiralar, ikki marta hisoblanadigan xarajatlar va davriy moslashtirish alohida yechilishi kerak.
7. **Brak**: mahsulot omboridan kamaytiradi, taxminiy zararni qayd etadi, audit yozadi.
8. **QR etiketka**: partiya QR identifikatori va 80 mm namunaviy etiketka chop etiladi. Tarkib retseptga asoslanadi; allergen / me'yoriy yorliq foydalanuvchi tomonidan tekshirilishi zarur.
9. **Yetkazib beruvchi qarzi**: korxona yaratish, qarz, qisman to'lov, tarix va qoldiq.
10. **Ishbay maosh**: xodim, mahsulot, dona, stavka va sana; hisoblangan ishbay summa haqiqiy maosh to'lovi emas.
11. **CSV, Excel, PDF**: tarqatishlar, brak, yetkazib beruvchilar, ishbay maosh va xarajatlar; ruxsat tekshiriladi. PDF qisqa jurnal bo'lib, maxsus hisobot maketi emas.
12. **Telegram ogohlantirishlar**: kam ombor, kechikkan buyurtma va qarz muddati; bot va chat ID `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` orqali serverda. Yuborish tugma orqali, avtomatik jadval hali yo'q.

### Endpointlar

`GET/POST /api/v13/dispatches`, `POST /api/v13/dispatches/{id}/events`, `GET /api/v13/dispatches/{id}/ledger`, `GET /api/v13/drivers/summary`.

`POST /api/v13/shifts/open`, `GET /api/v13/shifts`, `POST /api/v13/shifts/{id}/close`.

`GET/POST /api/v13/debt-schedules`, `GET/POST /api/v13/waste`, `GET/POST /api/v13/suppliers`, `POST/GET /api/v13/suppliers/{id}/transactions`, `GET/POST /api/v13/piecework`, `GET /api/v13/production/plan`.

`GET /api/v13/batches/{id}/label`, `GET /api/v13/batches/{id}/label/print`, `GET /api/v13/profit`, `GET /api/v13/reports`, `GET /api/v13/reports/export/{kind}?format=csv|xlsx|pdf`, `GET /api/v13/alerts`, `POST /api/v13/telegram/send-alerts`.

### Testlar

```powershell
py -m pip install -r requirements-dev.txt
py -m pytest tests/test_enterprise13.py -q
py -m pytest tests/test_workflows.py tests/test_expenses_staff.py -q
```

Testlarni alohida buyruqlarda ishga tushiring: har bir test fayli o'zining izolatsiyalangan SQLite muhiti uchun sozlangan va bitta jarayonda ishga tushganda muhit o'zgaruvchilari to'qnashishi mumkin.

### Ishga tushirish

`START-WINDOWS.bat` dan foydalaning. `.env` ni ochib `SUPERADMIN_EMAIL` va `SUPERADMIN_PASSWORD` ni belgilang. Muhim: bu ZIP tarkibida haqiqiy mijozlar ma'lumotlari va maxfiy tokenlar **yo'q**. Dastlabki mahalliy sinov uchun SQLite ishlaydi, production uchun PostgreSQL tavsiya etiladi.

**Kameralar**: 1.2 dagi kamera qurilmalari reyestri saqlangan. Kamera videosini haqiqiy ko'rsatish uchun alohida xavfsiz media-gateway/RTSP–WebRTC integratsiyasi zarur, bu ZIP ichida video oqimi yo'q.
