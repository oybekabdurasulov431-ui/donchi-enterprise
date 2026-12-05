# MEZON AI Agent — alohida bot

Asosiy MEZON Telegram botidan **mutlaqo mustaqil** xizmat.
Bir xil `BOT_TOKEN` yoki webhook yo‘lini qayta ishlatmang.

## Hozir mavjud
- Professional menyu: /start, /help, /voice_mode, /text_mode, /call
- Telegram webhook maxfiy token bilan tekshiriladi
- /health healthcheck
- Telefon qo‘ng‘irog‘i yoki haqiqiy ElevenLabs suhbatini yolg‘ondan simulyatsiya qilmaydi

## Deploy
- Railway service root directory: `/mezon_ai_agent`
- `AI_AGENT_BOT_TOKEN`: @BotFather orqali **yangi va alohida** bot uchun
- `AI_AGENT_WEBHOOK_SECRET`: uzun tasodifiy maxfiy kalit
- `AI_AGENT_PUBLIC_URL`: yangi agent xizmatining HTTPS domeni
- Health check `/health`
- Start: `uvicorn main:app --host 0.0.0.0 --port $PORT`

## Keyingi integratsiya
ElevenLabs agent/voice ID, ruxsat va telefon provayderi alohida o‘rnatiladi. Roziliksiz qo‘ng‘iroq qilinmaydi; mijoz qarzi shaxsi tekshirilmasdan aytilmaydi.

Asosiy MEZON Telegram botining BOT_TOKEN, webhook va bazasi o‘zgartirilmaydi.
