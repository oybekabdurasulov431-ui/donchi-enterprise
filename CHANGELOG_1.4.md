# QANDOLAT PRO Enterprise 1.4 — 8 dekabr 2026

**Manba:** QANDOLAT PRO 1.3, alohida GitHub branch. MEZON va Railway productionga tegilmagan.

## Yangi ishlaydigan API va UI

1. **Smart buyurtmalar taqvimi:** `GET /api/v14/calendar` — sana oralig‘i va buyurtmalar.
2. **Partiyalar va yaroqlilik:** `GET /api/v14/lots`, karantin belgilash/olib tashlash. Muhim: mavjud 1.3 umumiy mahsulot ombori hali lotga biriktirilmagan; karantin real-time POS blokirovkasi emas. To‘liq lot-level reservation keyingi versiyaga qoldirildi.
3. **Ishlab chiqarish bosqichlari:** `POST /api/v14/batches/{id}/stage` va tarix. Yakuniy tayyor mahsulot chiqimi asl `/api/batches/{id}/complete` orqali.
4. **Do‘kon shaxsiy kabineti:** owner qayta generatsiya qiladigan, SHA-256 hashda saqlanadigan token; `GET /api/v14/shop-portal/me`, mobil `/partner14` — faqat o‘z buyurtma va tarqatma ko‘rinishi.
5. **Haydovchi mobil kabineti:** `GET /api/v14/driver/tasks`, qabul qilish qaydi; `/driver14`. 1.3 tarqatishdagi real pul va qaytarish operatsiyalari saqlangan.
6. **Smart inventarizatsiya:** ikki bosqichli sanash → owner tasdiqlaydi, ombor farqi va audit. Ombor sanashdan keyin o‘zgargan bo‘lsa bloklanadi.
7. **Retsept versiyalari:** tasdiqlangan tarkib snapshot tarixi, asl retseptni avtomatik qayta yozmaydi.
8. **Backup va Restore Center:** Super Admin o‘qish API; `scripts/backup_postgres.py` va `scripts/verify_restore_postgres.py`. **Avtomatik scheduler hali ulanmagan**; backup va restore TEST bazasida qo‘lda ishga tushirilishi kerak, Railway ephemeral FS ichida saqlash mumkin emas.
9. **Kengaytirilgan Super Admin:** sexlar soni/holati, backup statusi; do‘konning moliyaviy qatorlarini ko‘rsatmaydi.
10. **Qadoqlash va etiketkalar:** mahsulot bo‘yicha alohida qadoq tannarxi jadvali, 1.3 QR label/print API saqlangan. Qadoq tannarxi eski buyurtma tannarxiga avtomatik qo‘shilmaydi.
11. **Sifat va sanitariya:** hudud, nazorat turi, natija, xodim va sanadan iborat audit jurnali; oziq-ovqat xavfsizligi sertifikati emas.

## Ishga tushirish

1. `.env.example` dan `.env` nusxa yarating; `SUPERADMIN_EMAIL` va uzun maxfiy parolni belgilang.
2. `pip install -r requirements-dev.txt`
3. `python -m pytest tests -q` — mavjud 1.3 regressiya va yangi 1.4 izolyatsiya testlari.
4. `uvicorn app.main:app --reload`
5. `/` — 1.3 + 1.4 menyu, `/enterprise14` — yangi panel, `/partner14` — hamkor, `/driver14` — haydovchi.

**PostgreSQL / Railway:** kod umumiy SQLAlchemy modelida yangi jadvallarni create_all qiladi. Bu versiya serverga release bo‘lmagan; produktsiya migrationdan oldin Alembic schema diff, backup va staging PostgreSQL testlari shart. Ko‘p ishchi/parallel so‘rovlarning moliyaviy va ombor race sinovlari alohida qilinishi kerak.
