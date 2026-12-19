import { Bot } from "grammy";
import { db } from "./config/firebase.js";

const token = (process.env.BOT_TOKEN || process.env.TELEGRAM_BOT_TOKEN || "").trim();
if (!token) {
  console.error("[VYBE] Missing BOT_TOKEN in environment. Set BOT_TOKEN in Render Environment and redeploy.");
  process.exit(1);
}

const adminIds = new Set(
  (process.env.ADMIN_IDS || "")
    .split(",")
    .map((id) => id.trim())
    .filter(Boolean)
);

const bot = new Bot(token);

bot.command("start", async (ctx) => {
  const userId = String(ctx.from?.id || "");
  const isAdmin = adminIds.has(userId);
  await ctx.reply(
    `VYBE IPL 2027 bot is online (in-memory mode).\nRole: ${isAdmin ? "Admin" : "Player"}`
  );
});

bot.command("health", async (ctx) => {
  const docRef = db.collection("health").doc("ping");
  await docRef.set({ ok: true, at: Date.now() }, { merge: true });
  const snap = await docRef.get();
  await ctx.reply(`Memory DB ok: ${Boolean(snap.exists)}`);
});

bot.catch((err) => {
  console.error("[VYBE] Bot error:", err.error || err);
});

async function start() {
  console.log(`[VYBE] Loaded ${adminIds.size} admin ID(s). Starting polling...`);
  await bot.start({
    onStart: (botInfo) => {
      console.log(`[VYBE] Logged in as @${botInfo.username}`);
    }
  });
}

start().catch((err) => {
  console.error("[VYBE] Fatal startup error:", err);
  process.exit(1);
});
