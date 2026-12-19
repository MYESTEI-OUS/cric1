import { db, FieldValue, Timestamp } from "../config/firebase.js";

export async function sweepOrphanedMatches(bot) {
  const cutoff = Timestamp.fromMillis(Date.now() - 24 * 60 * 60 * 1000);
  const snap = await db
    .collection("matches")
    .where("status", "in", ["LOBBY", "PAUSED"])
    .where("updated_at", "<=", cutoff)
    .limit(50)
    .get();

  for (const doc of snap.docs) {
    const m = doc.data();
    await doc.ref.update({
      status: "ARCHIVED",
      lock_owner: null,
      lock_expires_at: null,
      archived_at: FieldValue.serverTimestamp()
    });
    if (m.chat_id && m.live_message_id && bot?.api) {
      await bot.api.deleteMessage(m.chat_id, m.live_message_id).catch(() => {});
    }
  }
  return snap.size;
}
