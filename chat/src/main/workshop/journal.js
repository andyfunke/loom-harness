'use strict';
const { createHash } = require('node:crypto');
const digest = s => createHash('sha256').update(s).digest('hex');

// These rows share the project database and its deletion boundary. Each update
// must match the session version observed before the provider call.
function journal(db) {
  db.exec(`
    CREATE TABLE IF NOT EXISTS workshop(
      chat INTEGER PRIMARY KEY REFERENCES chats(id) ON DELETE CASCADE,
      generation INTEGER NOT NULL, body TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS workshop_events(
      chat INTEGER REFERENCES chats(id) ON DELETE CASCADE,
      generation INTEGER NOT NULL, record TEXT NOT NULL,
      PRIMARY KEY(chat,generation));
    CREATE TABLE IF NOT EXISTS workshop_delivery(
      file INTEGER PRIMARY KEY REFERENCES project_files(id) ON DELETE CASCADE,
      receipt TEXT NOT NULL);
  `);
  const read = chat => {
    const row = db.prepare('SELECT body FROM workshop WHERE chat=?').get(chat);
    return row ? JSON.parse(row.body) : {generation:0, head:null, pending:false};
  };
  const events = chat => db.prepare('SELECT record FROM workshop_events WHERE chat=? ORDER BY generation').all(chat).map(r=>JSON.parse(r.record));
  function write(chat, previous, next, entry, delivery) {
    const generation = previous.generation+1;
    db.exec('BEGIN IMMEDIATE');
    try {
      const project = db.prepare('SELECT project_id FROM chats WHERE id=?').get(chat)?.project_id;
      if (!project || project !== next.project || read(chat).generation !== previous.generation) throw Error('Workshop changed. Reload to continue.');
      const event = {...entry,generation,at:Date.now()};
      if (delivery) {
        const {text,receipt}=delivery;
        event.file= db.prepare('INSERT INTO project_files(project_id,name,size,text,created_ms) VALUES(?,?,?,?,?)')
          .run(project,'Jacquard-'+receipt.revision.slice(0,12)+'.md',Buffer.byteLength(text),text,event.at).lastInsertRowid;
        db.prepare('INSERT INTO workshop_delivery VALUES(?,?)').run(event.file,JSON.stringify(receipt));
      }
      const state={...next,generation};
      db.prepare('INSERT INTO workshop_events VALUES(?,?,?)').run(chat,generation,JSON.stringify(event));
      db.prepare('INSERT OR REPLACE INTO workshop VALUES(?,?,?)').run(chat,generation,JSON.stringify(state));
      db.exec('COMMIT');
      return state;
    } catch (e) { db.exec('ROLLBACK'); throw e; }
  }
  return {
    read, write, events,
    delivery(project,file) {
      const row=db.prepare('SELECT receipt FROM workshop_delivery d JOIN project_files f ON d.file=f.id WHERE f.project_id=? AND d.file=?').get(project,file);
      return row ? JSON.parse(row.receipt) : null;
    },
    recover() {
      for (const {chat} of db.prepare('SELECT chat FROM workshop').all()) {
        const s=read(chat);
        if (s.status==='running') write(chat,s,{...s,status:'unknown',reason:'Interrupted. Remote billing is unknown. Retry explicitly.'},{status:'unknown',occurrence:s.occurrence});
      }
    }
  };
}
module.exports={journal,digest};
