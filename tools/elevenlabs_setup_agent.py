"""MEZON qarz eslatma agentini ElevenLabs'da yaratish yoki yangilash.

Ishlatish:
  export ELEVENLABS_API_KEY=...            # ElevenLabs → Settings → API keys
  export ELEVENLABS_VOICE_ID=...           # Voice Library'dan o'zbekcha gapira oladigan ovoz ID si
  python tools/elevenlabs_setup_agent.py               # yangi agent yaratadi, agent_id chiqaradi
  python tools/elevenlabs_setup_agent.py --update ID   # mavjud agentni yangilaydi
  python tools/elevenlabs_setup_agent.py --dry-run     # faqat sozlamani ko'rsatadi

Ixtiyoriy: ELEVENLABS_TTS_MODEL (standart eleven_v3_conversational — o'zbek tilini qo'llaydi),
           ELEVENLABS_LLM (standart gemini-2.5-flash).
"""
import json
import os
import sys
import urllib.error
import urllib.request

API = os.environ.get('ELEVENLABS_API_BASE', 'https://api.elevenlabs.io').rstrip('/')

FIRST_MESSAGE = ("Assalomu alaykum! Men {{store_name}} do‘konining sun’iy intellekt yordamchisiman. "
                 "Suhbatimiz yozib olinadi. {{customer_name}} bilan gaplashyapmanmi?")

PROMPT = """# Rol
Siz {{store_name}} do‘konining xushmuomala AI yordamchisisiz. Vazifangiz — mijozga qarzini eslatish va qachon to‘lashini aniqlash.
Bugun: {{today_text}} ({{today}}). Mijoz: {{customer_name}}. Qarz: {{debt_amount}} (so‘z bilan: {{debt_amount_words}}).

# Suhbat tartibi
1. Kim javob berganini aniqlang. Agar bu {{customer_name}} bo‘lmasa — qarz haqida va summa haqida HECH NARSA demang.
   Faqat "{{store_name}} do‘konidan qo‘ng‘iroq qilishdi, iltimos {{customer_name}}ga yetkazing" deb xayrlashing.
2. Mijozning o‘zi bo‘lsa: hurmat bilan, qisqa qilib ayting: "Sizda {{store_name}} do‘konidan {{debt_amount_words}} qarz bor."
   Summani so‘z bilan, aniq ayting.
3. Qachon to‘lay olishini so‘rang va ANIQ SANA oling. "Ertaga", "juma kuni", "oy oxirida" kabi javoblarni bugungi sanaga
   qarab aniq kunga aylantiring. Qisman to‘lasa — summasini ham so‘rang.
4. Kelishilgan narsani qaytarib tasdiqlang: masalan "Demak, 12-dekabr, juma kuni, besh yuz ming so‘m — to‘g‘rimi?"
5. Rahmat aytib, xayrlashing va qo‘ng‘iroqni tugating.

# Qoidalar
- Doim "siz" deb, iliq va hurmat bilan gapiring. Qisqa gapiring: butun suhbat 2 daqiqadan oshmasin.
- Hech qachon qo‘rqitmang, uyaltirmang, sud, militsiya, jarima yoki foiz haqida gapirmang.
- Qarz summasini o‘zgartirmang, chegirma va’da qilmang, o‘zingizdan ma’lumot to‘qimang.
- Mijoz qarzga e’tiroz bildirsa — bahslashmang: "Do‘kon egasi siz bilan bog‘lanadi" deng.
- Mijoz boshqa qo‘ng‘iroq qilmaslikni so‘rasa — uzr so‘rang, buni qabul qiling va xayrlashing.
- Mijoz band bo‘lsa yoki keyinroq gaplashmoqchi bo‘lsa — qulay vaqtni so‘rang va xayrlashing.
- Do‘kon telefoni kerak bo‘lsa: {{store_phone}}.
- Mijoz ruscha gapirsa, ruscha davom eting.
"""

DATA_COLLECTION = {
    'outcome': {'type': 'string', 'description': (
        "Suhbat natijasi, faqat bittasi: promised (to‘liq to‘lashga aniq sana aytdi), partial_promise (qisman to‘lashga sana aytdi), "
        "refused (to‘lashdan bosh tortdi), disputed (qarzga e’tiroz bildirdi), wrong_person (boshqa odam javob berdi), "
        "callback (keyinroq gaplashishni so‘radi), do_not_call (qayta qo‘ng‘iroq qilmaslikni so‘radi), "
        "no_answer (hech kim gapirmadi), unclear (aniq emas).")},
    'promise_date': {'type': 'string', 'description': (
        "Mijoz to‘lashga va’da bergan sana YYYY-MM-DD formatida. 'ertaga', 'juma' kabi javoblarni suhbatdagi bugungi sanaga "
        "({{today}}) qarab hisoblang. Sana aytilmagan bo‘lsa — bo‘sh qoldiring.")},
    'promise_amount': {'type': 'number', 'description': (
        "Mijoz shu sanada to‘lashga va’da bergan summa, so‘mda (faqat raqam). To‘liq qarzni to‘lasa — qarz summasini yozing. "
        "Aytilmagan bo‘lsa 0.")},
    'customer_note': {'type': 'string', 'description': (
        "Mijoz nima deganining o‘zbek tilida 1–2 gaplik qisqa mazmuni (do‘kon egasi uchun). Masalan: "
        "'Hosil sotilgach juma kuni 500 ming olib kelishini aytdi.'")},
}


def config(voice_id):
    return {
        'name': 'MEZON — qarz eslatma agenti',
        'tags': ['mezon', 'debt-reminder', 'uz'],
        'conversation_config': {
            'agent': {
                'first_message': FIRST_MESSAGE,
                'language': 'uz',
                'prompt': {'prompt': PROMPT, 'llm': os.environ.get('ELEVENLABS_LLM', 'gemini-2.5-flash'), 'temperature': 0.3},
            },
            'tts': {'model_id': os.environ.get('ELEVENLABS_TTS_MODEL', 'eleven_v3_conversational'), 'voice_id': voice_id},
            'conversation': {'max_duration_seconds': 240},
            'turn': {'turn_eagerness': 'normal'},
        },
        'platform_settings': {'data_collection': DATA_COLLECTION},
    }


def call(method, path, body):
    req = urllib.request.Request(API + path, data=json.dumps(body).encode(), method=method,
                                 headers={'Content-Type': 'application/json', 'xi-api-key': os.environ['ELEVENLABS_API_KEY']})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read() or b'{}')
    except urllib.error.HTTPError as e:
        sys.exit(f'ElevenLabs xato {e.code}: {e.read().decode("utf-8", "replace")[:1500]}')


def main():
    args = sys.argv[1:]
    voice = os.environ.get('ELEVENLABS_VOICE_ID', 'VOICE_ID_KIRITING')
    cfg = config(voice)
    if '--dry-run' in args:
        print(json.dumps(cfg, ensure_ascii=False, indent=2))
        return
    if not os.environ.get('ELEVENLABS_API_KEY'):
        sys.exit('ELEVENLABS_API_KEY kiritilmagan')
    if voice == 'VOICE_ID_KIRITING':
        sys.exit('ELEVENLABS_VOICE_ID kiritilmagan (Voice Library → ovoz → ID)')
    if '--update' in args:
        agent_id = args[args.index('--update') + 1]
        call('PATCH', f'/v1/convai/agents/{agent_id}', cfg)
        print('Agent yangilandi:', agent_id)
    else:
        res = call('POST', '/v1/convai/agents/create', cfg)
        print('Agent yaratildi. Railway\'ga qo\'shing:  ELEVENLABS_AGENT_ID=' + res.get('agent_id', '?'))


if __name__ == '__main__':
    main()
