import admin from "firebase-admin";

const hasFirebaseCreds = Boolean(
  process.env.FIREBASE_PROJECT_ID &&
  process.env.FIREBASE_CLIENT_EMAIL &&
  process.env.FIREBASE_PRIVATE_KEY
);

function createMemoryDb() {
  const collections = new Map();

  const getCol = (name) => {
    if (!collections.has(name)) collections.set(name, new Map());
    return collections.get(name);
  };

  const makeDocRef = (colName, id) => ({
    id,
    path: `${colName}/${id}`,
    async get() {
      const col = getCol(colName);
      const data = col.get(id);
      return {
        exists: data !== undefined,
        id,
        data: () => (data === undefined ? undefined : structuredClone(data))
      };
    },
    async set(data, opts = {}) {
      const col = getCol(colName);
      const prev = opts.merge ? (col.get(id) || {}) : {};
      col.set(id, { ...structuredClone(prev), ...structuredClone(data) });
    },
    async update(patch) {
      const col = getCol(colName);
      const prev = col.get(id) || {};
      col.set(id, { ...structuredClone(prev), ...structuredClone(patch) });
    }
  });

  const makeQuery = (colName, filters = [], limitCount = null) => ({
    where(field, op, value) {
      return makeQuery(colName, [...filters, { field, op, value }], limitCount);
    },
    limit(n) {
      return makeQuery(colName, filters, n);
    },
    async get() {
      const col = getCol(colName);
      let docs = [];
      for (const [id, data] of col.entries()) {
        const matches = filters.every(({ field, op, value }) => {
          const v = data?.[field];
          if (op === "==") return v === value;
          if (op === "in") return Array.isArray(value) && value.includes(v);
          return true;
        });
        if (matches) docs.push({ id, ref: makeDocRef(colName, id), data: () => structuredClone(data) });
      }
      if (limitCount) docs = docs.slice(0, limitCount);
      return { docs, size: docs.length };
    }
  });

  return {
    collection(colName) {
      return {
        doc(id = `mem_${Date.now()}_${Math.random().toString(36).slice(2, 7)}`) {
          return makeDocRef(colName, id);
        },
        where(field, op, value) {
          return makeQuery(colName).where(field, op, value);
        }
      };
    },
    batch() {
      const ops = [];
      return {
        set(ref, data, opts) {
          ops.push(() => ref.set(data, opts));
        },
        async commit() {
          for (const fn of ops) await fn();
        }
      };
    },
    async runTransaction(fn) {
      const tx = {
        get: (ref) => ref.get(),
        set: (ref, data, opts) => ref.set(data, opts),
        update: (ref, patch) => ref.update(patch)
      };
      return fn(tx);
    }
  };
}

let db;
let FieldValue;
let Timestamp;

if (hasFirebaseCreds) {
  if (!admin.apps.length) {
    const privateKey = process.env.FIREBASE_PRIVATE_KEY.replace(/\\n/g, "\n");
    admin.initializeApp({
      credential: admin.credential.cert({
        projectId: process.env.FIREBASE_PROJECT_ID,
        clientEmail: process.env.FIREBASE_CLIENT_EMAIL,
        privateKey
      })
    });
  }
  db = admin.firestore();
  FieldValue = admin.firestore.FieldValue;
  Timestamp = admin.firestore.Timestamp;
} else {
  console.warn("[VYBE] Firebase env vars missing — running with in-memory fallback (data will not persist).");
  db = createMemoryDb();
  FieldValue = {
    serverTimestamp: () => new Date(),
    arrayUnion: (...items) => items
  };
  Timestamp = {
    fromMillis: (ms) => ({
      toMillis: () => ms,
      toDate: () => new Date(ms)
    })
  };
}

export { db, FieldValue, Timestamp }; 
