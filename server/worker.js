const now = () => Math.floor(Date.now() / 1000);
const date = t => new Date(t * 1000).toISOString().slice(0, 10);
const q = (env, sql, ...a) => env.DB.prepare(sql).bind(...a);
const tg = (env, method, body) => fetch(`https://api.telegram.org/bot${env.BOT_TOKEN}/${method}`,
  { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
const say = (env, chat_id, text, rows) =>
  tg(env, "sendMessage", { chat_id, text, ...(rows && { reply_markup: { inline_keyboard: rows } }) });
const btn = (text, callback_data) => ({ text, callback_data });
const admins = env => env.ADMIN_IDS.split(",").map(Number);

async function newKey(env, days, user = null) {
  const A = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789";
  const c = [...crypto.getRandomValues(new Uint8Array(16))].map(b => A[b % 32]).join("");
  const key = "KZ-" + c.match(/.{4}/g).join("-");
  await q(env, "INSERT INTO licenses (key, days, user_id, created_at) VALUES (?,?,?,?)", key, days, user, now()).run();
  return key;
}

async function check(env, { key, device }) {
  if (typeof key !== "string" || typeof device !== "string" || !device) return { ok: false, error: "طلب غير صحيح" };
  const t = now();
  // أول استخدام: يربط المفتاح بالجهاز ويبدأ العد
  await q(env, `UPDATE licenses SET device = ?, expires_at = COALESCE(expires_at,
    CASE WHEN days > 0 THEN ? + days * 86400 END) WHERE key = ? AND device IS NULL AND active = 1`, device, t, key).run();
  const l = await q(env, "SELECT * FROM licenses WHERE key = ?", key).first();
  if (!l) return { ok: false, error: "المفتاح غير موجود" };
  if (!l.active) return { ok: false, error: "الاشتراك موقوف" };
  if (l.device !== device) return { ok: false, error: "المفتاح مربوط بجهاز ثاني" };
  if (l.expires_at && l.expires_at < t) return { ok: false, error: "انتهى الاشتراك" };
  return { ok: true, until: l.expires_at ? date(l.expires_at) : "مدى الحياة" };
}

const describe = l => `${l.key}\n${!l.active ? "موقوف" : l.expires_at ? (l.expires_at < now() ? "منتهي " : "ينتهي ") + date(l.expires_at)
  : l.days ? "لم يُفعّل بعد" : "مدى الحياة"}`;

async function admin(env, chat, text) {
  const [cmd, a, ...rest] = text.split(/\s+/), b = rest.join(" ");
  const done = r => say(env, chat, r.meta.changes ? "تم ✅" : "ما لقيت شي");
  if (cmd === "/new") {
    const plan = await q(env, "SELECT * FROM plans WHERE id = ?", a ?? "").first();
    if (!plan) return say(env, chat, "الصيغة: /new month 5");
    const keys = [];
    for (let i = 0; i < Math.min(+b || 1, 20); i++) keys.push(await newKey(env, plan.days));
    return say(env, chat, keys.join("\n"));
  }
  if (cmd === "/stop" || cmd === "/resume")
    return done(await q(env, "UPDATE licenses SET active = ? WHERE key = ?", cmd === "/resume" ? 1 : 0, a ?? "").run());
  if (cmd === "/reset") return done(await q(env, "UPDATE licenses SET device = NULL WHERE key = ?", a ?? "").run());
  if (cmd === "/extend" && +b > 0)
    return done(await q(env, `UPDATE licenses SET reminded = 0,
      days = CASE WHEN expires_at IS NULL AND days > 0 THEN days + ?1 ELSE days END,
      expires_at = CASE WHEN expires_at IS NOT NULL THEN MAX(expires_at, ?2) + ?1 * 86400 END
      WHERE key = ?3`, Math.floor(+b), now(), a).run());
  if (cmd === "/price" && b) return done(await q(env, "UPDATE plans SET price = ? WHERE id = ?", b, a).run());
  if (cmd === "/pay" && a) return done(await q(env, "INSERT OR REPLACE INTO settings VALUES ('pay', ?)", text.slice(5).trim()).run());
  if (cmd === "/find" && a) {
    const { results } = await q(env, `SELECT l.* FROM licenses l LEFT JOIN users u ON u.id = l.user_id
      WHERE l.key = ?1 OR u.name LIKE '%' || ?1 || '%' OR CAST(u.id AS TEXT) = ?1 LIMIT 10`, a).all();
    return say(env, chat, results.map(describe).join("\n\n") || "ما لقيت شي");
  }
  if (cmd === "/pending") {
    const { results } = await q(env, "SELECT * FROM orders WHERE status = 'pending' LIMIT 10").all();
    for (const o of results) await notify(env, o, chat);
    return results.length || say(env, chat, "ما فيه طلبات معلقة");
  }
  if (cmd === "/stats") {
    const s = await q(env, `SELECT (SELECT COUNT(*) FROM users) u,
      (SELECT COUNT(*) FROM licenses WHERE active = 1 AND device IS NOT NULL AND (expires_at IS NULL OR expires_at > ?1)) a,
      (SELECT COUNT(*) FROM licenses WHERE expires_at <= ?1) e,
      (SELECT COUNT(*) FROM orders WHERE status = 'pending') p,
      (SELECT COUNT(*) FROM orders WHERE status = 'approved') ok`, now()).first();
    return say(env, chat, `المستخدمين: ${s.u}\nالنشطة: ${s.a}\nالمنتهية: ${s.e}\nالمعلقة: ${s.p}\nالمقبولة: ${s.ok}`);
  }
  return say(env, chat, "أوامر الإدارة:\n/stats\n/pending\n/new month 5\n/find اسم\n/extend المفتاح 30\n/stop المفتاح\n/resume المفتاح\n/reset المفتاح\n/price month 25 ريال\n/pay بيانات التحويل");
}

const getUser = (env, id) => q(env, "SELECT * FROM users WHERE id = ?", id).first();

// يرسل للإدارة صورة الحساب ويوزر التيك توك
async function sendProfile(env, u, chat) {
  await tg(env, "copyMessage", { chat_id: chat, from_chat_id: u.id, message_id: +u.shot });
  await say(env, chat, `${u.name} (${u.id})\nتيك توك: @${u.tiktok}\nhttps://www.tiktok.com/@${u.tiktok}`);
}

// بعد اختيار الباقة واكتمال بيانات التيك توك
async function proceed(env, id, planId) {
  if (planId === "trial") {
    await q(env, "UPDATE users SET chosen = NULL WHERE id = ?", id).run();
    const r = await q(env, "UPDATE users SET trial_used = 1 WHERE id = ? AND trial_used = 0", id).run();
    if (!r.meta.changes) return say(env, id, "استخدمت التجربة من قبل");
    await say(env, id, "مفتاح التجربة:\n" + await newKey(env, 3, id));
    const u = await getUser(env, id);
    for (const a of admins(env)) { await say(env, a, "تجربة جديدة:"); await sendProfile(env, u, a); }
    return;
  }
  const plan = await q(env, "SELECT * FROM plans WHERE id = ?", planId).first();
  if (!plan) return;
  const pay = await q(env, "SELECT value FROM settings WHERE name = 'pay'").first();
  return say(env, id, `${plan.name} — ${plan.price}\n${pay?.value ?? "تواصل مع الإدارة لبيانات التحويل"}\n\nبعد التحويل أرسل صورة الإيصال هنا.`);
}

async function notify(env, o, chat) {
  const u = await getUser(env, o.user_id);
  await sendProfile(env, u, chat);
  await tg(env, "copyMessage", { chat_id: chat, from_chat_id: o.user_id, message_id: +o.receipt });
  await say(env, chat, `طلب #${o.id}\nالباقة: ${o.plan} — ${o.price}`,
    [[btn("قبول ✅", `ok:${o.id}`), btn("رفض ❌", `no:${o.id}`)]]);
}

async function update(env, u) {
  const cb = u.callback_query, m = u.message ?? cb?.message;
  if (!m || m.chat.type !== "private") return;
  const from = cb?.from ?? m.from, id = from.id, isAdmin = admins(env).includes(id);
  await q(env, "INSERT INTO users (id, name) VALUES (?,?) ON CONFLICT(id) DO UPDATE SET name = excluded.name",
    id, [from.first_name, from.username && "@" + from.username].filter(Boolean).join(" ")).run();

  if (cb) {
    await tg(env, "answerCallbackQuery", { callback_query_id: cb.id });
    const [act, arg] = cb.data.split(":");
    if ((act === "ok" || act === "no") && isAdmin) {
      const o = await q(env, "UPDATE orders SET status = ? WHERE id = ? AND status = 'pending' RETURNING *",
        act === "ok" ? "approved" : "rejected", +arg).first();
      if (!o) return say(env, id, "الطلب تمت معالجته من قبل");
      if (act === "no") await say(env, o.user_id, "تم رفض طلبك، تأكد من الإيصال وأعد المحاولة.");
      else {
        const plan = await q(env, "SELECT days FROM plans WHERE id = ?", o.plan).first();
        await say(env, o.user_id, "تم قبول طلبك ✅ مفتاحك:\n" + await newKey(env, plan.days, o.user_id));
      }
      return say(env, id, `طلب #${o.id}: ${act === "ok" ? "قُبل" : "رُفض"}`);
    }
    if (act === "mine") {
      const { results } = await q(env, "SELECT * FROM licenses WHERE user_id = ?", id).all();
      return say(env, id, results.map(describe).join("\n\n") || "ما عندك اشتراك");
    }
    if (act === "buy") {
      const r = await q(env, "UPDATE users SET chosen = ?1 WHERE id = ?2 AND EXISTS (SELECT 1 FROM plans WHERE id = ?1)", arg, id).run();
      if (!r.meta.changes) return;
      const u = await getUser(env, id);
      if (u.shot) return proceed(env, id, arg);
      await q(env, "UPDATE users SET tiktok = NULL WHERE id = ?", id).run();
      return say(env, id, "اكتب يوزرك في التيك توك (مثال: @name)");
    }
    return;
  }

  if (isAdmin && m.text?.startsWith("/") && !m.text.startsWith("/start")) return admin(env, id, m.text);
  const me = await getUser(env, id);
  if (me.chosen && !me.shot) {
    const name = m.text?.trim().replace(/^@/, "");
    if (name && /^[A-Za-z0-9_.]{2,24}$/.test(name)) {
      await q(env, "UPDATE users SET tiktok = ? WHERE id = ?", name, id).run();
      return say(env, id, "تمام، الحين أرسل سكرين شوت لحسابك في التيك توك.");
    }
    if (me.tiktok && m.photo) {
      await q(env, "UPDATE users SET shot = ? WHERE id = ?", String(m.message_id), id).run();
      return proceed(env, id, me.chosen);
    }
    if (!m.text?.startsWith("/")) return say(env, id, me.tiktok ? "أرسل السكرين شوت كصورة." : "اكتب اليوزر بالإنجليزي، مثل @name");
  }
  if (m.photo || m.document) {
    const p = await q(env, "SELECT p.id, p.price FROM users u JOIN plans p ON p.id = u.chosen WHERE u.id = ?", id).first();
    if (!p) return say(env, id, "اختر الباقة أولاً: /start");
    const o = await q(env, `INSERT OR IGNORE INTO orders (user_id, plan, price, receipt, created_at)
      VALUES (?,?,?,?,?) RETURNING *`, id, p.id, p.price, String(m.message_id), now()).first();
    if (!o) return say(env, id, "عندك طلب قيد المراجعة");
    await q(env, "UPDATE users SET chosen = NULL WHERE id = ?", id).run();
    for (const a of admins(env)) await notify(env, o, a);
    return say(env, id, "وصل الإيصال، بنراجعه ونرسل لك المفتاح.");
  }
  const { results } = await q(env, "SELECT * FROM plans").all();
  return say(env, id, "أهلاً بك في KinzwTool، اختر:",
    [...results.map(p => [btn(`${p.name} — ${p.price}`, "buy:" + p.id)]), [btn("اشتراكي", "mine")]]);
}

export default {
  async fetch(req, env) {
    const path = new URL(req.url).pathname;
    if (req.method === "POST" && path === "/api/check")
      return Response.json(await check(env, await req.json().catch(() => ({}))));
    if (req.method === "POST" && path === "/telegram" &&
        req.headers.get("x-telegram-bot-api-secret-token") === env.WEBHOOK_SECRET) {
      await update(env, await req.json());
      return new Response("ok");
    }
    return new Response("Not found", { status: 404 });
  },
  // تذكير يومي قبل الانتهاء بثلاثة أيام
  async scheduled(_, env) {
    const { results } = await q(env, `SELECT * FROM licenses WHERE active = 1 AND reminded = 0 AND user_id IS NOT NULL
      AND expires_at BETWEEN ?1 AND ?1 + 259200`, now()).all();
    for (const l of results) {
      await say(env, l.user_id, "اشتراكك قرب ينتهي:\n" + describe(l));
      await q(env, "UPDATE licenses SET reminded = 1 WHERE key = ?", l.key).run();
    }
  }
};
