# KinzwTool: برنامج ويندوز وبوت الاشتراكات

## 1) البوت والسيرفر
1. أنشئ بوت من @BotFather وانسخ التوكن، واعرف رقم حسابك من @userinfobot.
2. سجّل في Cloudflare وثبّت Node.js، ثم داخل مجلد `server`:

       npx wrangler login
       npx wrangler d1 create kinzw          (انسخ database_id إلى wrangler.toml)
       npx wrangler d1 execute kinzw --remote --file=schema.sql
       npx wrangler deploy
       npx wrangler secret put BOT_TOKEN
       npx wrangler secret put ADMIN_IDS      (رقم حسابك)
       npx wrangler secret put WEBHOOK_SECRET (أي نص طويل بحروف وأرقام إنجليزية)

3. اربط تيليجرام بالسيرفر (افتح الرابط في المتصفح بعد تعبئته):

       https://api.telegram.org/botTOKEN/setWebhook?url=WORKER_URL/telegram&secret_token=WEBHOOK_SECRET

4. في البوت: `/pay بيانات حسابك` ثم `/price month السعر` (ومثلها year و life).

## 2) برنامج الويندوز
1. عدّل `pc/config.py` (رابط السيرفر ويوزر البوت وحساباتك).
2. ارفع المشروع لمستودع GitHub خاص، وافتح Actions ثم Build Windows EXE، ونزّل الملف من Artifacts.

## ملاحظات
- البرنامج يحتاج إنترنت للتحقق من المفتاح قبل كل معالجة.
- المفتاح يرتبط بأول جهاز، ولنقله: `/reset المفتاح`.
- لا ترسل توكن البوت لأحد ولا تضعه داخل المستودع.
