import { db, Timestamp } from "../config/firebase.js";

export async function runWithLease(docRef, ownerId, ttlMs, fn) {
  return db.runTransaction(async (tx) => {
    const snap = await tx.get(docRef);
    if (!snap.exists) throw new Error("DOCUMENT_NOT_FOUND");
    const data = snap.data();
    const nowMs = Date.now();
    const lockExpiresMs = data.lock_expires_at?.toMillis?.() || 0;

    if (data.lock_owner && data.lock_owner !== ownerId && lockExpiresMs > nowMs) {
      throw new Error("LOCK_BUSY");
    }

    const nextVersion = (data.state_version || 0) + 1;
    const leaseUntil = Timestamp.fromMillis(nowMs + ttlMs);

    tx.update(docRef, {
      lock_owner: ownerId,
      lock_expires_at: leaseUntil
    });

    const result = await fn(tx, data, nextVersion);

    tx.update(docRef, {
      lock_owner: null,
      lock_expires_at: null,
      state_version: nextVersion
    });

    return result;
  });
}
