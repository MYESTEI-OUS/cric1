import { db, FieldValue } from "../config/firebase.js";
import { IPL_2027_SQUADS } from "../data/ipl2027Squads.js";

export async function ensureIpl27Season(chatId) {
  const ref = db.collection("ipl27_seasons").doc(String(chatId));
  const snap = await ref.get();
  if (snap.exists) return snap.data();

  const table = {};
  for (const code of Object.keys(IPL_2027_SQUADS)) {
    table[code] = {
      code,
      played: 0,
      won: 0,
      lost: 0,
      tied: 0,
      points: 0,
      runs_for: 0,
      balls_faced: 0,
      runs_against: 0,
      balls_bowled: 0,
      nrr: 0
    };
  }

  const doc = { chat_id: String(chatId), table, updated_at: FieldValue.serverTimestamp() };
  await ref.set(doc);
  return doc;
}

export async function recordIpl27Result(chatId, teamA, teamB, statsA, statsB, winnerCode = null) {
  const ref = db.collection("ipl27_seasons").doc(String(chatId));
  return db.runTransaction(async (tx) => {
    const snap = await tx.get(ref);
    const data = snap.exists ? snap.data() : await ensureIpl27Season(chatId);
    const table = { ...(data.table || {}) };

    const apply = (code, own, opp, outcome) => {
      const row = { ...(table[code] || {}) };
      row.played = (row.played || 0) + 1;
      row.runs_for = (row.runs_for || 0) + (own.runs || 0);
      row.balls_faced = (row.balls_faced || 0) + (own.balls || 0);
      row.runs_against = (row.runs_against || 0) + (opp.runs || 0);
      row.balls_bowled = (row.balls_bowled || 0) + (opp.balls || 0);

      if (outcome === "W") {
        row.won = (row.won || 0) + 1;
        row.points = (row.points || 0) + 2;
      } else if (outcome === "T") {
        row.tied = (row.tied || 0) + 1;
        row.points = (row.points || 0) + 1;
      } else {
        row.lost = (row.lost || 0) + 1;
      }

      const rrFor = row.balls_faced > 0 ? (row.runs_for / row.balls_faced) * 6 : 0;
      const rrAgainst = row.balls_bowled > 0 ? (row.runs_against / row.balls_bowled) * 6 : 0;
      row.nrr = Number((rrFor - rrAgainst).toFixed(3));
      table[code] = row;
    };

    const outcomeA = winnerCode === teamA ? "W" : winnerCode === teamB ? "L" : "T";
    const outcomeB = winnerCode === teamB ? "W" : winnerCode === teamA ? "L" : "T";
    apply(teamA, statsA, statsB, outcomeA);
    apply(teamB, statsB, statsA, outcomeB);

    tx.set(ref, { table, updated_at: FieldValue.serverTimestamp() }, { merge: true });
    return table;
  });
}
