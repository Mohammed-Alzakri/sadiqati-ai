# صديقتي AI — 0.1.0
نسخة أولية فعلية مستقلة، عربية RTL، للأندرويد والويب. لا تتضمن خدمة استدلال مجانية مستضافة تلقائياً ولا مفاتيح. لا توجد اشتراكات إجبارية. البرامج مفتوحة المصدر أو مجانية للتطوير، لكن الأجهزة والاستضافة وبعض النماذج السحابية قد تكلف مالاً.

## التشغيل
- نسخة HTML المستقلة تتيح الواجهة والذاكرة المحلية وإعدادات HTTP، وتحتاج إلى CORS من خدمات الويب. قد لا يدعم المتصفح المحلي الميكروفون أو اختيار المجلد. MCP يحتاج نسخة Vite/Android (SDK).
- `npm install` ثم `npm test` و `npm run dev`؛ لبناء Android: `npm run build` ثم `npx cap add android` أول مرة، `npx cap sync android`، ثم `cd android && ./gradlew assembleDebug`. Java 21 وAndroid SDK مطلوبان. ملف GitHub Actions يبني APK تجريبيًا فقط (ليس إصدارًا موقّعًا للإنتاج).
- ضع عنوان الجهاز الذي يشغل الخدمة؛ 127.0.0.1 على الهاتف يعني الهاتف ذاته. للشبكة المحلية استخدم IP الكمبيوتر مع إعداد الاستماع والجدار الناري، وHTTPS عند الإمكان. لا تضع مفاتيحك في GitHub.

## الموصلات
- دردشة Ollama: رابط مثل `http://192.168.1.10:11434`، نموذج مثبت مثل `qwen2.5:3b`. أو API متوافق مع OpenAI: رابط ينتهي بـ `/v1`، اسم النموذج ومفتاح إن لزم. لا تتضمن الحزمة النموذج نفسه. 
- البحث: SearXNG بخيار JSON المفعّل. البحث المعمق يجري 3 استعلامات ثم يزيل التكرار ويرسل المقتطفات للنموذج إن وجد. لا يقرأ النص الكامل لكل صفحة، ولا يضمن صحة نتائج النموذج.
- ComfyUI: عنوان مثل `http://192.168.1.10:8188`، اختر صورة أو فيديو، الصق workflow بصيغة API JSON مع استبدال نص الطلب في عقدته بـ `{{prompt}}`. يجب تثبيت النموذج والعقد المطلوبة على الخدمة. يتم الاستعلام عن حالة التنفيذ وحفظ الملفات الناجحة. لا يتضمن المشروع نماذج ضخمة أو workflows خاصة مثبتة.
- HTTP JSON: اختر الوظيفة وضع endpoint كاملًا، قالب JSON (مثل `{"prompt":"{{prompt}}"}`)، ومسار النتيجة مثل `data.0.url`. للطلبات غير المتزامنة ضع مسار رقم المهمة ورابط GET للحالة باستخدام `{{id}}`. ينتظر حتى وجود النتيجة أو الفشل أو انتهاء المهلة. كل الموصلات يتم اختيارها حسب الوظيفة وأول موصل فعال. لا يوجد تحويل تلقائي إلى مزود مدفوع.
- MCP Streamable HTTP: في النسخة المبنية فقط، عنوان MCP، مفتاح Bearer اختياري، اسم أداة، وقالب JSON للوسائط (arguments)؛ اختبر لعرض قائمة الأدوات. اكتب `/mcp نص الطلب` في الدردشة لتنفيذ الأداة. لا يدعم هذا الإصدار تسجيل الدخول OAuth آليًا أو تشغيل stdio على الهاتف. SDK يستخدم الاتصال بحسب دعم الخادم وبيئة HTTP.

## التخزين والخصوصية
المحادثات والشخصيات والتدريب والذكريات والسجل محفوظة في localStorage؛ الوسائط في IndexedDB. في Android تُنسخ الذاكرة إلى Documents/ذاكرتي/memory.json والوسائط إلى Documents/الصور وDocuments/الفيديوهات عبر Filesystem. لا تُنسخ المفاتيح إلى ملف الذاكرة؛ تبقى في تخزين التطبيق المحلي، دون تشفير إضافي في هذا الإصدار. في المتصفح يمكن تصدير JSON واختيار مجلد عندما يكون File System Access API مدعومًا. نسخة JSON لا تتضمن البايتات الخاصة بالوسائط؛ احفظ الوسائط منفصلة. إزالة التطبيق أو تنظيف بياناته قد يفقد السجل المحلي. البيانات التي يحتاجها الموصل المختار تُرسل إلى عنوانه، رغم أن السجل محفوظ محليًا. التدريب هو تعليمات وأمثلة واسترجاع نصي، وليس تعديل أوزان النموذج. الصوت يعتمد على محركات النظام (قد تحتاج إنترنت).

## فريق التطوير الوظيفي
- الواجهة والمحادثة: صفحات الشخصيات، السجلات، وضع العمل، RTL.
- الذاكرة: تخزين، استرجاع الكلمات العربية، تعليمات قابلة للتعديل، نسخ احتياطي.
- الموصلات: إعدادات، اختبارات اتصال، HTTP/MCP، سجل العمليات.
- البحث: استعلامات متعددة، مصادر، توليف نصي.
- الوسائط: طلبات صور وفيديو، متابعة وحفظ.
- الصوت والبناء: Capacitor، التعرف والنطق، بناء Android واختباراته.
هذه وحدات وظيفية ومهام تطوير وليست حسابات وكلاء مستقلة تعمل في الخلفية بعد إغلاق التطبيق.

## المستودعات المرجعية
- https://github.com/ollama/ollama
- https://github.com/searxng/searxng
- https://github.com/Comfy-Org/ComfyUI
- https://github.com/ionic-team/capacitor
- https://github.com/capacitor-community/speech-recognition
- https://github.com/capacitor-community/text-to-speech
- https://github.com/modelcontextprotocol/typescript-sdk

## حالة الإصدار
الواجهة والمنطق مكتوبان. اختبارات Node والمنطق والمتصفح محلية؛ لا يوجد تحقق من نموذج إنتاج أو خدمة خارجية، ولا APK مبني من هذا الجهاز. لا تُعد هذه النسخة إصدارًا نهائيًا.

### نتائج التحقق في بيئة الإنشاء
نجحت اختبارات Node الستة وفحص صياغة JavaScript. محاولة اختبار Chromium توقفت قبل تحميل الصفحة بسبب ERR_BLOCKED_BY_ADMINISTRATOR. تعذر تنزيل حزم npm بسبب DNS (EAI_AGAIN)، ولذلك لم يُبن APK ولم تُختبر حزم Capacitor أو MCP أو الخدمات الحية. ملف standalone.html نسخة محلية للواجهة لا تحتاج npm؛ لا تتضمن SDK الخاص بـ MCP.

## 0.2.0 — مكتبة الموصلات
- البحث الموسوعي Wikipedia مدمج ومفعّل دون مفتاح؛ ليس بحث ويب عامًا.
- سجل MCP الرسمي قابل للبحث مع إضافة عناوين Streamable HTTP من الكتالوج؛ لا تثبّت الحزم تلقائيًا.
- شغّل الخدمات المحلية: docker compose up -d ثم docker compose exec ollama ollama pull qwen2.5:3b ثم npm install و SEARXNG_URL=http://127.0.0.1:8080 npm run gateway. استخدم عنوان الخادم الفعلي من الهاتف؛ localhost يشير إلى الهاتف نفسه. للخادم الشبكي اضبط HOST وMCP_TOKEN واستخدم HTTPS أمامه. ComfyUI يحتاج تثبيتًا ونماذج وسير عمل خاصًا. المفاتيح لا تُحفظ في المستودع. المصادر ليست خدمات متصلة تلقائيًا ولا ضمانًا لمجانية مزوديها.

## 0.3.0 Remote-first
Default hosted AI Horde chat/image (anonymous shared quota), Exa search MCP, GitMCP docs, optional OpenRouter free models with user key. Old localhost default entries removed on first migration; custom entries preserved. Network services receive prompts and relevant context; volunteer inference is not guaranteed confidential. No verified keyless hosted AI video provider included. Live tests report availability independently of APK build; unit tests use mocked network.

## 0.4.0 Automatic connector manager
Automatic startup/foreground checks of curated connectors, five-minute checks while open, sequential failover with cooldown and latency preference, and up to 1,000 deduplicated MCP registry listings (not 1,000 verified free APIs). Pollinations Classic adds free rate-limited chat/image; no automatic payments. Openverse and Commons are media discovery, not generation. No verified no-key free hosted video or TTS generation provider added. Registry discovery is metadata only, no arbitrary package installation or tool execution. Health probes avoid generating images or calling paid services in the background. The app still requires network access, provider availability, and any required authorization.

## 0.5.0 me love
Select an existing `me love` directory with Android Storage Access Framework. The app creates missing folders, writes immutable timestamped snapshots and reads existing app snapshots. Private Habibi has separate personas, memory, media, and selected instruction files; cloud use is optional and not guaranteed private. Functional audit validates Arabic output and image bytes. Scheduled CI audit records results without automatically modifying production code. Voices enumerate the system TTS engine. No guaranteed free cloud video generation or unrestricted provider access. Debug APK signatures may vary between runners; keep the folder before reinstalling.

## 0.6.0 Generation only
Removed licensed media retrieval UI and built-in search connectors. Direct public Gradio Space generation adapters for FLUX.1 Schnell, Wan 2.2, Nabra Arabic and Multilingual TTS. Public quotas and cold starts apply. The actual live-generation test verifies API schema, job result, media download and file signature. Optional Cloudflare Free-plan FLUX requires account ID and user token. Comfy Router Nano Banana Pro 3 is paid, disabled, and excluded from automatic routing. No paid usage authorized. No guaranteed unlimited public generation. Preserve `me love` snapshots.

## ComfyUI — local integration
- Open Connectors, choose ComfyUI صور or ComfyUI فيديو, enter the actual server URL and save. For Android on the same LAN use the computer IP, not 127.0.0.1. Start ComfyUI with `python main.py --listen 0.0.0.0 --port 8188 --enable-cors-header` only on a trusted local network; browser origins need CORS. Use HTTPS for remote access.
- Images: install a compatible SD1.5/SDXL checkpoint under models/checkpoints; the app detects common checkpoint names or accepts an explicit compatible name. Other architectures require API JSON workflows with {{prompt}}. Video requires an installed model and API workflow that saves MP4 or WebM. A running server/GPU is not included in this application.
- The connector test reports server and available checkpoints; it is not a generation test. Once an enabled ComfyUI connector exists for a media type, that type uses it instead of cloud providers. Generated bytes are downloaded using the configured bearer header if present and checked before storage. A failure is reported rather than returning a fake result.
