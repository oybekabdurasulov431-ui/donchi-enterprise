# MEZON Pro — yangi professional funksiyalar

Hammasi bitta modulda: `mezon_pro.py` (server) va `web/mezon-pro.js` (interfeys). Eski jadvallar o‘zgartirilmaydi, faqat 2 ta yangi jadval qo‘shiladi: `mezon_cash_movements` va `mezon_debt_promises`.

| Menyu | Kim ko‘radi | Nima qiladi |
|---|---|---|
| **Hisobot markazi** | egasi, menejer | Istalgan davr (bugun, 7/30/90 kun, bu oy, o‘tgan oy, o‘z sanangiz) uchun foyda-zarar: sof tushum, tannarx, yalpi va sof foyda, marja. Oldingi davr bilan % solishtirish, kunlik grafik, ABC tahlil, kassirlar samaradorligi, xarajatlar tarkibi, soat va hafta kunlari bo‘yicha savdo. CSV va chop etish. |
| **Qarz nazorati** | egasi, menejer, sotuvchi | Qarz yoshi: 0–30, 31–60, 61–90, 90+ kun (FIFO, ya’ni to‘lov eng eski qarzni yopadi). Mijoz va’da qilgan to‘lov sanasi, muddati o‘tganlar, xavf darajasi. Eslatma matnini SMS/Telegram uchun nusxalash. CSV. |
| **Aqlli buyurtma** | egasi, menejer, omborchi | Sotuv tezligiga qarab necha kunga yetishi va qancha buyurtma berish kerakligini hisoblaydi. Tugagan, shoshilinch va harakatsiz (pul muzlagan) tovarlar. Xarid ro‘yxatini CSV yoki chop etish. |
| **Kassa kirim-chiqim** | egasi, menejer, sotuvchi | Smena ichida inkassatsiya, egasiga topshirilgan pul yoki mayda pul kirimini yozish. «Kassada bo‘lishi kerak» summasi va smenani yopishdagi farq avtomatik hisoblanadi. Har bir amal audit jurnaliga tushadi. |

## API (v17)
- `GET /api/v17/reports/summary?start=YYYY-MM-DD&end=YYYY-MM-DD`
- `GET /api/v17/debts/aging`, `PUT|DELETE /api/v17/debts/{customer_id}/promise`
- `GET /api/v17/inventory/reorder?days=30&cover=14`
- `GET|POST /api/v17/shifts/cash`

## Xavfsizlik
- Har bir so‘rovda do‘kon va rol server tomonida tekshiriladi (`store_from`).
- Bekor qilingan (void) cheklar hech bir hisobotga kirmaydi.
- Kassa amallari takrorlanmaydi (`client_id`), chiqim kassadagi naqddan oshmaydi.

## Test
```
python -m unittest discover -s tests -p 'test_mezon_pro.py' -v
```
Production'ga chiqarishdan oldin: Railway **staging** bazasida sinab ko‘ring va backup oling.
