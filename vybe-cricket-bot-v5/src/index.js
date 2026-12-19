import { Bot } from "grammy";
import { db, FieldValue, Timestamp } from "./config/firebase.js";

const token = (process.env.BOT_TOKEN || process.env.TELEGRAM_BOT_TOKEN || "").trim();
if (!token) {
  console.error(
    "[VYBE] Missing BOT_TOKEN in environment. Set BOT_TOKEN in Render Environment and redeploy."
  );
  process.exit(1);
}

// Replace "YOUR_NUMERIC_ID" with your numeric Telegram ID (e.g. "123456789")
const HARDCODED_ADMIN_IDS = ["YOUR_NUMERIC_ID"];

const adminIds = new Set([
  ...(process.env.ADMIN_IDS || "")
    .split(",")
    .map((id) => id.trim())
    .filter(Boolean),
  ...HARDCODED_ADMIN_IDS.map((id) => String(id).trim()).filter(
    (id) => id && id !== "YOUR_NUMERIC_ID"
  )
]);

const bot = new Bot(token);

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function getUserId(ctx) {
  return String(ctx.from?.id || "");
}

function isAdminUser(ctx) {
  return adminIds.has(getUserId(ctx));
}

async function requireAdmin(ctx, next) {
  if (!isAdminUser(ctx)) {
    await ctx.reply("Admin access required for this command.");
    return;
  }
  await next();
}

bot.command("start", async (ctx) => {
  const role = isAdminUser(ctx) ? "Admin" : "Player";
  const userId = getUserId(ctx);
  await ctx.reply(
    [
      "VYBE IPL 2027 bot is online (in-memory mode).",
      `Role: ${role}`,
      `Your ID: ${userId || "unknown"}`,
      "Commands: /health, /ipl27, /setmatch, /vsbot, /simover, /standings, /claim"
    ].join("\n")
  );
});

bot.command("whoami", async (ctx) => {
  const userId = getUserId(ctx);
  await ctx.reply(`ID: ${userId}\nAdmin: ${isAdminUser(ctx) ? "yes" : "no"}`);
});

bot.command("health", async (ctx) => {
  const docRef = db.collection("health").doc("ping");
  await docRef.set({ ok: true, updatedAt: FieldValue.serverTimestamp() }, { merge: true });
  const snap = await docRef.get();
  await ctx.reply(`Memory DB ok: ${Boolean(snap.exists)}`);
});

bot.command("ipl27", async (ctx) => {
  const matchRef = db.collection("matches").doc("ipl27_active");
  const snap = await matchRef.get();
  if (!snap.exists) {
    await ctx.reply("No active IPL 2027 match set yet. Admins can run /setmatch.");
    return;
  }
  const data = snap.data();
  await ctx.reply(`Active Match: ${data.title || "IPL 2027"} (${data.status || "scheduled"})`);
});

bot.command("setmatch", requireAdmin, async (ctx) => {
  const title = ctx.match?.trim() || "IPL 2027 Opener";
  const matchRef = db.collection("matches").doc("ipl27_active");
  await matchRef.set(
    {
      title,
      status: "live",
      updatedBy: getUserId(ctx),
      updatedAt: Timestamp.fromMillis(Date.now())
    },
    { merge: true }
  );
  await ctx.reply(`Updated active match to: ${title}`);
});

bot.command("vsbot", async (ctx) => {
  const runs = Math.floor(Math.random() * 19) + 4;
  await ctx.reply(`VS Bot over simulated: you scored ${runs} runs.`);
});

bot.command("simover", async (ctx) => {
  const balls = Array.from({ length: 6 }, () => {
    const outcomes = ["0", "1", "2", "4", "6", "W"];
    return outcomes[Math.floor(Math.random() * outcomes.length)];
  });
  await ctx.reply(`Over: ${balls.join(" ")}`);
});

bot.command("standings", async (ctx) => {
  const snap = await db.collection("standings").where("season", "==", 2027).get();
  if (!snap.size) {
    await ctx.reply("Standings are empty in memory right now.");
    return;
  }
  const lines = snap.docs.map((d) => {
    const row = d.data();
    return `${row.team || d.id}: ${row.pts ?? 0} pts`;
  });
  await ctx.reply(lines.join("\n"));
});

bot.command("claim", async (ctx) => {
  const userId = getUserId(ctx);
  if (!userId) {
    await ctx.reply("Could not read your Telegram user ID.");
    return;
  }
  const userRef = db.collection("players").doc(userId);
  await userRef.set(
    {
      userId,
      claims: FieldValue.arrayUnion(`pack_${Date.now()}`),
      lastClaimAt: Timestamp.fromMillis(Date.now())
    },
    { merge: true }
  );
  await ctx.reply("Claim recorded in memory (resets on restart).");
});

bot.catch((err) => {
  console.error("[VYBE] Bot error:", err.error || err);
});

let stopping = false;

async function stopBot(signal) {
  if (stopping) return;
  stopping = true;
  console.log(`[VYBE] Received ${signal}, stopping polling...`);
  try {
    await bot.stop();
  } catch (err) {
    console.error("[VYBE] Error during stop:", err);
  }
}

process.once("SIGINT", () => {
  void stopBot("SIGINT");
});
process.once("SIGTERM", () => {
  void stopBot("SIGTERM");
});

async function start() {
  console.log(`[VYBE] Loaded ${adminIds.size} admin ID(s).`);

  // Clear any leftover webhook so getUpdates can poll cleanly.
  await bot.api.deleteWebhook({ drop_pending_updates: false });

  // Brief settle delay helps Render rolling deploys release the previous poller.
  await sleep(3000);

  let attempt = 0;
  while (!stopping) {
    attempt += 1;
    try {
      console.log(`[VYBE] Starting polling (attempt ${attempt})...`);
      await bot.start({
        drop_pending_updates: false,
        onStart: (botInfo) => {
          attempt = 0;
          console.log(`[VYBE] Logged in as @${botInfo.username}`);
        }
      });
      break;
    } catch (err) {
      const isConflict =
        err?.error_code === 409 || String(err?.message || "").includes("409");
      if (!isConflict || stopping) {
        throw err;
      }
      const backoffMs = Math.min(15000, 3000 * attempt);
      console.warn(
        `[VYBE] 409 polling conflict; another instance may still be shutting down. Retrying in ${backoffMs / 1000}s...`
      );
      await sleep(backoffMs);
    }
  }
}

start().catch((err) => {
  console.error("[VYBE] Fatal startup error:", err);
  process.exit(1);
});
