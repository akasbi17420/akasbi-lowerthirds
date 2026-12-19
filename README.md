# Akasbi LowerThirds

**AI lower thirds for conferences in OBS Studio** — the app reads your event programme (multi-page PDF or images) to build the speaker list, and when that is not possible it reads the **name card (présentoir / table tent)** in front of the speaker on camera and suggests the name. One click puts an animated lower third on air.

[العربية](#العربية) · [Français](#français) · [English](#english)

![Lower third](docs/overlay-demo.jpg)

> Designed by **Mouhssine Akasbi**.
> Free & open source under the MIT license.

---

## English

### How it works
1. **Speakers from the programme** – select one or several files (PDF and/or photos of each page). Google Gemini (free tier) reads all pages in one request and returns every speaker in programme order: **name, title/affiliation, talk title, time** — including session chairs.
2. **Fallback: name-card reading** – if the programme cannot be read (or you have none), name-card reading is switched on automatically. When the camera shot changes (OBS scene change or ATEM/switcher cut), the app grabs a frame, reads the card in front of the speaker and matches it with the list — or proposes it as a **new speaker**.
3. **You stay in control** – suggestions appear in the panel: **✔ Show** or **✖ Ignore**. There are also quick buttons per speaker, **⏭ Next speaker** and **⏹ Hide**.
4. **Overlay** – animated lower third (Browser Source), Arabic names on the right in RTL, Latin names on the left, your colours, automatic hide after N seconds.

![Control panel](docs/screenshot-control-ar.png) ![Speakers](docs/screenshot-speakers-fr.png)

### Requirements
- OBS Studio 28+ (obs-websocket built in) · Python 3.10+
- A free Gemini API key: <https://aistudio.google.com/apikey>

### Install
1. Download this repository (Code ▸ Download ZIP) and unzip it, e.g. in `Documents/akasbi-lowerthirds`.
2. OBS ▸ **Tools ▸ WebSocket Server Settings** ▸ **Enable WebSocket server** (password read automatically).
3. OBS ▸ **Tools ▸ Scripts ▸ +** ▸ `akasbi_lowerthirds_obs.lua` — the app starts with OBS.
4. OBS ▸ **Docks ▸ Custom Browser Docks** ▸ `Akasbi LowerThirds` → `http://127.0.0.1:8766`.
5. In the panel: *Settings* ▸ paste the Gemini key ▸ **Add the lower third to every OBS scene**
   (or add a Browser Source `http://127.0.0.1:8766/lower`, 1920×1080).

### Tips
- Name-card reading needs a **close shot** where the card is readable.
- Auto-detection runs **only while streaming or recording** by default, to save the free Gemini quota; it pauses 10 minutes if the quota is reached.
- Test with an old recording: add it as a Media Source, then *Speakers ▸ From a video in OBS*.

### Privacy
Keys stay in `config.json` on your computer (git-ignored). Frames/programmes are sent to Google Gemini only for recognition; on the free tier Google may use them to improve its products — inform your speakers if needed.

**Security notes**
- The app listens on `127.0.0.1:8766` only — it is not reachable from your network.
- Requests coming from other websites (cross-site) or through a foreign host name (DNS-rebinding) are refused.
- Secrets (API keys, App Secret, Page tokens) live only in your local `config.json`, which is excluded by `.gitignore`. Never send this file to anyone.

---

## العربية

**Akasbi LowerThirds** إضافة مجانية لـ OBS تُظهر **شريط اسم المتدخل** تلقائياً في الندوات:
1. **من برنامج الندوة**: اختر ملف PDF أو صور الصفحات (عدة صفحات)، فيستخرج الذكاء الاصطناعي كل المتدخلين بالترتيب: **الاسم، الصفة/المؤسسة، عنوان المداخلة، الساعة**، بما فيهم رؤساء الجلسات.
2. **إن تعذّر ذلك**: يُفعَّل تلقائياً **التعرف على البطاقة (présentoir)** أمام المتدخل في اللقطة القريبة، ويقترح الاسم — وإن لم يكن في اللائحة يقترحه كمتدخل جديد.
3. **أنت من يقرر**: «✔ عرض» أو «✖ تجاهل»، مع أزرار سريعة لكل متدخل و«المتدخل التالي» و«إخفاء».
4. **التصميم**: شريط متحرك، الأسماء العربية يميناً واللاتينية يساراً، بالألوان التي تختارها.

**التثبيت:** فعّل WebSocket في OBS ← أضف السكريبت `akasbi_lowerthirds_obs.lua` من *Outils ▸ Scripts* ← أضف Dock بالرابط `http://127.0.0.1:8766` ← ضع مفتاح Gemini المجاني ثم «أضف الشريط إلى كل مشاهد OBS».

**ملاحظة:** التعرف التلقائي يعمل فقط أثناء البث أو التسجيل لحفظ الحصة المجانية.

---

## Français

**Akasbi LowerThirds** affiche automatiquement le **bandeau du nom de l'intervenant** pendant vos colloques :
1. **Depuis le programme** (PDF ou images, plusieurs pages) : l'IA extrait tous les intervenants dans l'ordre — **nom, fonction/établissement, titre de l'intervention, horaire** — y compris les présidents de séance.
2. **Sinon** : la **lecture du chevalet (présentoir)** devant l'intervenant s'active automatiquement et propose le nom (ou un nouvel intervenant).
3. **Vous validez** : « ✔ Afficher » / « ✖ Ignorer », boutons rapides, « Intervenant suivant », « Masquer ».

**Installation :** activez le serveur WebSocket d'OBS ← *Outils ▸ Scripts ▸ +* : `akasbi_lowerthirds_obs.lua` ← Dock : `http://127.0.0.1:8766` ← collez la clé Gemini gratuite puis « Ajouter le bandeau à toutes les scènes ».

---

## License
MIT © 2026 Mouhssine Akasbi. See [LICENSE](LICENSE).
Companion project: **[Akasbi Stream](https://github.com/akasbi17420/akasbi-stream)** — multi-platform live streaming for OBS.
