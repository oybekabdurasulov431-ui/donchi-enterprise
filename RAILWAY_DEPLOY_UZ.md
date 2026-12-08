# QANDOLAT PRO Enterprise 1.3 — GitHub va Railway'ga chiqarish

## Tayyorlangan Railway infratuzilma (7-dekabr 2026)

- **Loyiha**: `QANDOLAT-PRO-ENTERPRISE`
- **Project ID**: `1ca56d87-3e5e-460b-b5f6-f5a6b0100e78`
- **Environment ID**: `a2429de8-088a-4704-a7bc-889bbe28c3e8` (`production`)
- **Postgres**: `0ed25f3d-d260-4f37-8763-39f93431f343` (muvaffaqiyatli ishga tushgan; persistent volume mavjud)
- **Web service**: `qandolat-pro-web`, ID `8dae0ee2-433a-4ad6-b970-29bf20929cb6`; **hozircha GitHub source ulanmagan, shu sabab web ishga tushmagan**.
- Web service'da `DATABASE_URL=${{Postgres.DATABASE_URL}}` va `COOKIE_SECURE=true` mavjud.

**MEZON loyiha va bazasidan mustaqil.** `BARAKA-ENTERPRISE` loyihasi topildi, ammo ichida hozir hech qanday xizmat, disk yoki baza yo'q. U hali o'chirilmagan, chunki mavjud Railway ulanishi project delete amalini taqdim etmaydi. Railway Dashboard'da loyihaning Settings bo'limida Delete Project orqali o'chiriladi.

## GitHub'da mustaqil repository oching

1. GitHub → New repository → `qandolat-pro-enterprise` → **Private** → Create repository. `README`, `.gitignore`, license yaratishni belgilamang (fayllar ZIP ichida mavjud).
2. Shu ZIP tarkibini bir papkaga oching.
3. PowerShell'da papkaga kiring va quyidagilarni ishga tushiring:

```powershell
git init
git branch -M main
git add .
git commit -m "QANDOLAT PRO Enterprise 1.3 initial release"
git remote add origin https://github.com/USERNAME/qandolat-pro-enterprise.git
git push -u origin main
```

`USERNAME` o'rniga o'z GitHub login nomingizni yozing. `.env` ni hech qachon GitHub'ga push qilmang.

## Railway'da web servisni ishga tushirish

1. Railway'da **QANDOLAT-PRO-ENTERPRISE** loyihasiga kiring.
2. `qandolat-pro-web` xizmatini oching → Settings → Source → Connect Repository.
3. Yaratilgan `qandolat-pro-enterprise` repository'ni va `main` branch'ni tanlang.
4. Variables bo'limida **hozir mavjud** `DATABASE_URL` va `COOKIE_SECURE` qoladi.
5. Yana `SUPERADMIN_EMAIL` (o'zingizning email) va `SUPERADMIN_PASSWORD` (kamida 12 belgili, yangi maxfiy parol) ni Railway Variables orqali qo'shing. Parolni chatga yoki GitHub'ga yozmang.
6. Deploy `SUCCESS` bo'lgach, `/api/health` ni tekshiring. Networking → Generate Domain orqali web manzili oling.
7. Login qiling, Super Admin orqali sex yarating va birinchi operatsiyani test qiling.

**Muhim:** PostgreSQL strukturasi hozir MVP sifatida ilova startup'da `Base.metadata.create_all` bilan yaratiladi. Mavjud bazani kelajakda o'zgartirish uchun Alembic migratsiyalarni alohida joriy qilish zarur. Real pul/sex ma'lumotlarini kiritishdan oldin backup/restore test qiling. Hozir avtomatik tashqi backup hali sozlanmagan.

## Ma'lumot xavfsizligi

- `DATABASE_URL` faqat Railway private networkdagi yangi QANDOLAT Postgres'ga ulangan.
- `SUPERADMIN_PASSWORD` qo'lda Railway Variables orqali yaratilishi kerak.
- `COOKIE_SECURE=true`, login sessiyalari HttpOnly cookie.
- Har bir tenant uchun ma'lumotlar izolyatsiyasi API rol tekshiruvlari bilan himoyalangan; RLS/enterprise security audit alohida bosqich.
- Kamera jonli video va fiskal printer bilan moslik real qurilmalarda alohida integratsiya qilinadi.
