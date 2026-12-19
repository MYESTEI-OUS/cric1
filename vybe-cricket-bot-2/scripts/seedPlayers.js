import "dotenv/config";
import { db, FieldValue } from "../src/config/firebase.js";

const SEED_PLAYERS = [
  {
    id: "p_kohli",
    name: "Virat Kohli",
    stylized_name: "ᴠ. ᴋᴏʜʟɪ",
    country_flag: "🇮🇳",
    role: "BAT",
    ovr: 95,
    bat: 97,
    bowl: 28,
    pop: 96,
    franchise: "RCB",
    preview_url: "https://raw.githubusercontent.com/MYESTEI-OUS/vybe/main/Sidhu%20Moose%20Wala%20-%20295.m4a",
    active: true
  },
  {
    id: "p_bumrah",
    name: "Jasprit Bumrah",
    stylized_name: "ᴊ. ʙᴜᴍʀᴀʜ",
    country_flag: "🇮🇳",
    role: "BOWL",
    ovr: 96,
    bat: 24,
    bowl: 98,
    pop: 94,
    franchise: "MI",
    preview_url: "https://raw.githubusercontent.com/MYESTEI-OUS/vybe/main/Karan%20Aujla%2C%20Ikky%20-%20For%20A%20Reason.m4a",
    active: true
  },
  {
    id: "p_pandya",
    name: "Hardik Pandya",
    stylized_name: "ʜ. ᴘᴀɴᴅʏᴀ",
    country_flag: "🇮🇳",
    role: "AR",
    ovr: 90,
    bat: 87,
    bowl: 86,
    pop: 88,
    franchise: "MI",
    preview_url: "https://raw.githubusercontent.com/MYESTEI-OUS/vybe/main/Navaan%20Sandhu%2C%20Dhanda%20Nyoliwala%2C%20Sanya%20Dandona%20-%20K.m4a",
    active: true
  },
  {
    id: "p_pant",
    name: "Rishabh Pant",
    stylized_name: "ʀ. ᴘᴀɴᴛ",
    country_flag: "🇮🇳",
    role: "WK",
    ovr: 89,
    bat: 91,
    bowl: 15,
    pop: 85,
    franchise: "DC",
    preview_url: null,
    active: true
  },
  {
    id: "p_head",
    name: "Travis Head",
    stylized_name: "ᴛ. ʜᴇᴀᴅ",
    country_flag: "🇦🇺",
    role: "BAT",
    ovr: 91,
    bat: 93,
    bowl: 42,
    pop: 82,
    franchise: "SRH",
    preview_url: null,
    active: true
  },
  {
    id: "p_rashid",
    name: "Rashid Khan",
    stylized_name: "ʀ. ᴋʜᴀɴ",
    country_flag: "🇦🇫",
    role: "BOWL",
    ovr: 92,
    bat: 62,
    bowl: 95,
    pop: 87,
    franchise: "GT",
    preview_url: null,
    active: true
  }
];

async function seed() {
  const batch = db.batch();
  for (const player of SEED_PLAYERS) {
    const ref = db.collection("players").doc(player.id);
    batch.set(ref, { ...player, updated_at: FieldValue.serverTimestamp() }, { merge: true });
  }

  await db.collection("config").doc("game_flags").set({
    claims_enabled: true,
    market_enabled: true,
    autoplay_enabled: true,
    stars_enabled: true,
    ai_sparring_enabled: true,
    engine_version: "1.0.0",
    active_event_id: null,
    updated_at: FieldValue.serverTimestamp()
  }, { merge: true });

  await db.collection("config").doc("emoji_registry").set({
    bat: { customId: null, fallback: "🏏" },
    bowl: { customId: null, fallback: "🎯" },
    wk: { customId: null, fallback: "🧤" },
    ar: { customId: null, fallback: "⚡" },
    coins: { customId: null, fallback: "🪙" },
    gems: { customId: null, fallback: "💎" },
    streak: { customId: null, fallback: "🔥" },
    dot: { customId: null, fallback: "0️⃣" },
    run_1: { customId: null, fallback: "1️⃣" },
    run_2: { customId: null, fallback: "2️⃣" },
    run_3: { customId: null, fallback: "3️⃣" },
    run_4: { customId: null, fallback: "4️⃣" },
    run_6: { customId: null, fallback: "6️⃣" },
    wd: { customId: null, fallback: "WD" },
    nb: { customId: null, fallback: "NB" },
    ot: { customId: null, fallback: "OT" },
    wicket: { customId: null, fallback: "🟥" }
  }, { merge: true });

  await batch.commit();
  console.log(`Seeded ${SEED_PLAYERS.length} players, game_flags, and emoji_registry.`);
  process.exit(0);
}

seed().catch((err) => {
  console.error(err);
  process.exit(1);
});
