# Integrations: what TBC² connects to, and what could come next

Rule for every integration: it sits behind an interface with a simulated version, so the demo
never depends on someone else's server, and nothing is sent without a person's approval
(CLAUDE.md). Ni-kshay and real ASHA systems stay out.

## Already in the repo

| Integration | Where | Status |
| --- | --- | --- |
| ABHA lookup | `services/api/app/integrations/abha.py` (`AbhaProvider`) | Simulated (4 synthetic records). Consent is checked in the router before any provider is asked |
| Supabase (Postgres + login, Mumbai) | `services/api/app/db.py`, `app/auth.py` | Optional; without keys everything runs in memory |
| Hugging Face model repo (private) | `services/api/scripts/fetch_models.py` | The deployed API downloads the model files at start-up |
| LangGraph agent | `services/api/app/agent/graph.py` | Rule-based drafts, always pending; no LLM key needed |
| Public data for the blind-spot map | `data/blindspot/build_map.py` | Built once into a static file; sources in `data/README.md` |

## What we looked for (5 Dec 2026)

We wanted to hear from ASHAs, patients and developers. Reddit couldn't be read by our tools,
so this is from news reports, studies and official pages instead.

- **ASHAs are overloaded with apps.** One ASHA is described juggling seven apps plus WhatsApp
  groups, often on her own phone and data ([New Lines](https://newlinesmag.com/reportage/indias-digital-health-push-is-overworking-its-front-line-women/)).
  **Karnataka ASHAs protested** for a ₹15,000 honorarium and for help with apps such as Ni-kshay,
  which they say they can't use without support ([NewsBytes](https://www.newsbytesapp.com/news/india/karnataka-asha-workers-protest-seeking-rs15000-honorarium-and-app-support/tldr)).
  Telangana workers keep paper records alongside the apps because of poor connectivity and phones
  ([Ideas for India](https://www.ideasforindia.in/topics/trade/is-digitalisation-a-double-edged-sword-for-workers-in-indias-public-healthcare-system.html)).
  → TBC² must not become an eighth app to fill in: few taps, no duplicate entry, offline later.
- **Nutrition payments arrive late.** Ni-kshay Poshan Yojana (now ₹1,000/month) took 63–136 days
  for the first instalment depending on the state, longer for private-sector patients
  ([Infectious Diseases of Poverty, 2024](https://idpjournal.biomedcentral.com/counter/pdf/10.1186/s40249-024-01206-3.pdf));
  Punjab and Faridabad reported months without payment ([Tribune](https://www.tribuneindia.com/news/ludhiana/as-tb-elimination-target-year-ends-patients-suffer-health-dept-in-ludhiana-awaits-central-funds)).
  → A delayed payment is a known dropout risk (our synthetic data already has `nutrition_payment_delayed`).
- **The government already has a TB chatbot.** "Khushi" in the TB Mukt Bharat app gives medicine
  reminders in 12 languages by text or voice ([YourStory](https://yourstory.com/ai-story/khushi-chatbot-bharatgpt-tb-patient-care)).
  → Don't build another patient chatbot; point patients to the official one.
- **Indian-language voice is becoming a public service.** Bhashini is partnering with the NHA to
  bring translation, speech-to-text and text-to-speech to Ayushman Bharat apps, and released
  VoicERA, an open-source (MIT) voice stack ([Devdiscourse](https://www.devdiscourse.com/article/humor/3775197-bhashini-partners-with-nha-to-enable-multilingual-ai-across-ayushman-bharat-platforms),
  [Analytics India](https://analyticsindiamag.com/ai-news/bhashini-unveils-voicera-open-source-multilingual-voice-ai-stack)).
  Glific documents a working Bhashini TTS flow ([Glific docs](https://glific.github.io/docs/docs/Integrations/Bhashini%20Integrations)).
  Sarvam sells a Kannada TTS API with a free tier ([Sarvam](https://www.sarvam.ai/apis/text-to-speech/kannada)).
  No published Kannada accuracy figures for healthcare were found.
- **WhatsApp bots for health workers exist** (ASHABot, 20 ASHAs and 15 ANMs in Rajasthan:
  [arXiv 2409.10913](https://arxiv.org/html/2409.10913v3)); a 2026 South African WhatsApp TB-adherence
  pilot still calls for a randomised trial ([JMIR Formative Research](https://formative.jmir.org/2026/1/e85242/PDF)).

## Candidates, ranked (value for the project ÷ effort)

| # | Addition | Why | Effort | Notes |
| --- | --- | --- | --- | --- |
| 1 | **Nutrition-payment check** in the patient drawer and the agent ("payment late: ask the TB unit / call 1800-11-6666") | Late payments are common and a dropout risk; no outside service needed | ½ day | Synthetic `nutrition_payment_delayed`; never connects to DBT or Ni-kshay |
| 2 | **Kannada for the fixed questions and slips**, hand-translated once and checked by a Kannada speaker; Bhashini TTS to read them aloud | Counter customers and ASHAs work in Kannada | 1–2 days | `LanguageProvider` with a static provider first; Bhashini is free for proof of concept only |
| 3 | **Offline mode for the ASHA portal** (queue steps, sync later) | Connectivity is the most-reported app problem | 2–3 days | Next.js PWA + a local queue; the API's 409 checks already stop double steps |
| 4 | **Point to Khushi / TB Mukt Bharat app** on the referral slip and treatment start | Reuse the official patient channel instead of building one | 1 hour | A link and helpline text only |
| 5 | ABDM sandbox (M1: ABHA verification) | Real ABHA lookups | weeks (approval ~7+ days, Aadhaar OTP) | Interface ready (`AbhaProvider`); not before the EL ends |
| 6 | SMS / WhatsApp after approval | Approved suggestions actually reach people | weeks | Needs DLT sender and template registration; keep simulated |
| 7 | Self-hosted VoicERA / IndicTrans2 | No per-call cost, data stays local | large | Too heavy for a 4 GB laptop or the free API host |

Not to add: Ni-kshay, real ASHA systems, location tracking of ASHAs.
