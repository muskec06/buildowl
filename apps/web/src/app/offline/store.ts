/** Where queued writes live: IndexedDB in the browser, memory where it is missing (tests). */
import type { QueueEntry } from "./queue";

export interface QueueStore {
  all(): Promise<QueueEntry[]>;
  put(entry: QueueEntry): Promise<void>;
  delete(id: string): Promise<void>;
}

export class MemoryStore implements QueueStore {
  private rows = new Map<string, QueueEntry>();
  async all() {
    return [...this.rows.values()];
  }
  async put(entry: QueueEntry) {
    this.rows.set(entry.id, entry);
  }
  async delete(id: string) {
    this.rows.delete(id);
  }
}

const DB = "buildowl";
const STORE = "queue";

function request<T>(req: IDBRequest<T>): Promise<T> {
  return new Promise((resolve, reject) => {
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error);
  });
}

/** Entries keep Blobs (photos) as they are: IndexedDB stores them by structured clone. */
export class IdbStore implements QueueStore {
  private db: Promise<IDBDatabase> | null = null;

  private open(): Promise<IDBDatabase> {
    this.db ??= new Promise((resolve, reject) => {
      const req = indexedDB.open(DB, 1);
      req.onupgradeneeded = () => req.result.createObjectStore(STORE, { keyPath: "id" });
      req.onsuccess = () => resolve(req.result);
      req.onerror = () => reject(req.error);
    });
    return this.db;
  }

  private async store(mode: IDBTransactionMode): Promise<IDBObjectStore> {
    return (await this.open()).transaction(STORE, mode).objectStore(STORE);
  }

  async all() {
    return request((await this.store("readonly")).getAll() as IDBRequest<QueueEntry[]>);
  }
  async put(entry: QueueEntry) {
    await request((await this.store("readwrite")).put(entry));
  }
  async delete(id: string) {
    await request((await this.store("readwrite")).delete(id));
  }
}

export function browserStore(): QueueStore {
  return typeof indexedDB === "undefined" ? new MemoryStore() : new IdbStore();
}
