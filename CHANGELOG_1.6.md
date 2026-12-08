# QANDOLAT PRO Oddiy 1.6

Maqsad: kichik qandolat sexlari uchun 6 katta tugmali, to‘liq o‘zbekcha, telefon uchun qulay boshqaruv.

## Qo‘shilgan / osonlashtirilgan

- `/oddiy16`: Pishirish, Do‘konga berish, Qarz daftari, Pul hisobi, Ombor, Hisobot.
- `/api/v16/today`: sexga ajratilgan kunlik agregatlar. Bu alohida buxgalteriya daftari EMAS; mavjud buyurtma, payment, expense, dispatch, batch va ingredient ma’lumotlari ishlatiladi.
- Pishirish rejalash, yakunlash, tez mahsulot qo‘shish, do‘kon yaratish, mahsulotni tarqatish, sotildi/qaytdi/pul olindi, buyurtma qarzini to‘lash, xarajat, smena, xomashyo kirimi, ishbay maosh amallari mavjud auditli APIlarga bog‘langan.
- Ertangi buyurtmalar va retsept bo‘yicha reja; hisobot eksportlari va haydovchi sahifasiga havolalar.
- 1.3/1.4/1.5 API va odatiy to‘liq boshqaruv sahifasi saqlanadi.

## Cheklovlar

- Bu 1.6 simple mode. Mustaqil offline navbat kiritilmagan; server aloqasi kerak. Oldingi platforma 1.5 funksiyalari saqlanadi.
- `money_received_orders` faqat buyurtma payment yozuvlari; do‘kon tarqatish puli va boshqa kirimlar qo‘shilmaydi, shu sabab to‘liq kassa qoldig‘i emas.
- Buyurtma qarzi va tarqatish qarzi alohida hisoblanadi, birlashtirilgan mijoz balansiga avtomatik aralashtirilmaydi.
- Ishbay hisoblangan haq to‘langan maosh emas; to‘lov uchun to‘liq panel ishlatiladi.
- Kunlik sana server sanasiga asoslangan; productionda Asia/Tashkent ish kuni va vaqt bo‘yicha hisoblash sinovini kengaytirish zarur.
- PostgreSQL real muhitida migratsiya va restore sinovi, mobil brauzer E2E tekshiruvi va backup scheduler productiondan oldin kerak.
- Productionga qo‘yilmagan; MEZON va QANDOLAT PRO production o‘zgarmagan.

## Test

`python -m pytest tests -q`

`node --check app/static/oddiy16.js`
