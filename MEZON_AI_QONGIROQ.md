# MEZON AI qo‘ng‘iroq agenti — ulash yo‘riqnomasi

Agent qarzdor mijozga qo‘ng‘iroq qiladi, qarzini o‘zbek tilida aytadi, qachon to‘lashini so‘raydi.
Suhbatdan keyin:
- va’da sanasi va summasi **Qarz nazorati**ga avtomatik yoziladi;
- Telegram guruhga **suhbat yozuvi (MP3)** va ostida izoh keladi:

```
📞 Baxtiyor aka bilan gaplashdim
⏱ 1:14 · 💰 Qarz: 1 361 000 so‘m
📌 To‘lashga va’da berdi
📅 Va’da: 11.12.2026 — 1 361 000 so‘m
📝 Hosil sotilgach juma kuni to‘liq olib kelishini aytdi.
☎️ +998901095863 · 🏪 Denov Yem Savdo
```

## 1. ElevenLabs
1. elevenlabs.io’da hisob oching (Agents va telefon qo‘ng‘iroqlari bor tarif). **Settings → API keys** → kalit yarating.
2. **Voice Library**’dan o‘zbekcha yaxshi gapiradigan ovozni tanlang, uning **Voice ID** sini oling.
3. Agentni yarating (kompyuteringizda yoki Railway shell’da):
   ```
   export ELEVENLABS_API_KEY=...
   export ELEVENLABS_VOICE_ID=...
   python tools/elevenlabs_setup_agent.py
   ```
   Chiqqan `ELEVENLABS_AGENT_ID` ni saqlang. Agent o‘zbek tilida, `eleven_v3_conversational` ovoz modeli bilan ishlaydi.
4. ElevenLabs panelida agentni oching → **Tools** → **End call** ni yoqing. Keyin o‘z telefoningizga sinov qo‘ng‘irog‘i qiling va ovozni tekshiring.

## 2. Telefon raqami
Ikki yo‘l bor:
- **Twilio** — eng oson: Twilio’da raqam oling, ElevenLabs → **Phone Numbers → Import from Twilio**. O‘zbekistonga (+998) qo‘ng‘iroq narxini Twilio’da oldindan tekshiring.
- **SIP trunk** — mahalliy operator (masalan, Uztelecom yoki boshqa SIP provayder) orqali, odatda arzonroq. ElevenLabs → **Phone Numbers → Import SIP trunk**. Bu holda `ELEVENLABS_TELEPHONY=sip`.

Import qilingan raqamning **ID** sini oling → `ELEVENLABS_PHONE_NUMBER_ID`.

## 3. Webhook (natija va yozuvni qaytarish)
ElevenLabs → **Agents → Settings → Post-call webhook**:
- URL: `https://<sizning-domeningiz>/api/voice/elevenlabs/webhook` (MEZON’da «AI qo‘ng‘iroqlar» sahifasida tayyor manzil bor, «Nusxa» tugmasi bilan oling);
- **Transcription** va **Audio** webhook’larini yoqing;
- ko‘rsatilgan **secret** ni oling → `ELEVENLABS_WEBHOOK_SECRET`.

## 4. Telegram guruh
1. @BotFather’da bot yarating (agar hali yo‘q bo‘lsa) → token → `DONCHI_TELEGRAM_BOT_TOKEN`.
2. Botni do‘kon guruhiga qo‘shing va admin qiling.
3. Guruh ID sini oling (masalan, guruhga @RawDataBot ni vaqtincha qo‘shib). U `-100…` bilan boshlanadi.
4. MEZON → **AI qo‘ng‘iroqlar** → Sozlamalar → «Telegram guruh ID» → Saqlash → **«Telegram’ga sinov xabari»**.

## 5. Railway → Variables
| O‘zgaruvchi | Qiymat |
|---|---|
| `ELEVENLABS_API_KEY` | ElevenLabs API kaliti |
| `ELEVENLABS_AGENT_ID` | 1-bosqichdagi agent ID |
| `ELEVENLABS_PHONE_NUMBER_ID` | 2-bosqichdagi raqam ID |
| `ELEVENLABS_TELEPHONY` | `twilio` (standart) yoki `sip` |
| `ELEVENLABS_WEBHOOK_SECRET` | 3-bosqichdagi secret |
| `DONCHI_TELEGRAM_BOT_TOKEN` | Telegram bot tokeni |
| `MEZON_CRON_TOKEN` | Avtomatik rejim uchun uzun tasodifiy matn (ixtiyoriy) |

Kalitlar bazaga yozilmaydi va brauzerga hech qachon qaytarilmaydi.

## 6. Ishlatish
- **Qo‘lda:** Qarz nazorati → mijoz qatoridagi 📞 tugmasi (egasi va menejer uchun).
- **Avtomatik:** AI qo‘ng‘iroqlar → «Avtomatik rejim»ni yoqing va Railway’da kunlik cron qo‘shing (masalan, 10:00 Toshkent = 05:00 UTC):
  ```
  curl -X POST -H "X-Cron-Token: $MEZON_CRON_TOKEN" https://<domen>/api/voice/auto-run
  ```
  Bunda va’dasi o‘tgan va qarzi belgilangan kundan eski (va’da bermagan) mijozlarga qo‘ng‘iroq qilinadi, har do‘kondan bir martada ko‘pi bilan 15 ta.

## 7. Himoya qoidalari (kodda majburiy)
- Qo‘ng‘iroq faqat belgilangan soatlarda (standart 09:00–20:00).
- Bir mijozga kuniga 1 marta, haftasiga ko‘pi bilan 1–3 marta.
- Agent o‘zini AI deb tanishtiradi va suhbat yozilishini aytadi.
- Qarz summasini faqat mijozning o‘ziga aytadi. Boshqa odam javob bersa, faqat «do‘kondan qo‘ng‘iroq qilishdi» deydi.
- Qo‘rqitish, sud yoki jarima haqida gapirish taqiqlangan.
- Mijoz «qo‘ng‘iroq qilmang» desa, u avtomatik ro‘yxatga tushadi va boshqa qo‘ng‘iroq qilinmaydi. Ro‘yxatdan faqat egasi chiqara oladi.
- Audio yozuv serverda saqlanmaydi, faqat Telegram guruhga yuboriladi.

⚖️ Suhbatni yozib olish va mijoz telefon raqamidan foydalanish shaxsga doir ma’lumotlar qonunchiligiga tegishli. Mijozlar bilan nasiya shartnomasida «eslatma qo‘ng‘irog‘i va yozuv»ga rozilik bandini qo‘shish va yurist bilan maslahatlashish tavsiya etiladi.

## Test
```
python -m unittest discover -s tests -p 'test_mezon_voice.py' -v
```
Testlarda ElevenLabs va Telegram soxta (haqiqiy qo‘ng‘iroq bo‘lmaydi).
