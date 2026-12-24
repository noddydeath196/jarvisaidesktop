import { useEffect, useRef, useState } from 'react';
import { Bell, Brain, Check, Download, FileText, Pin, PinOff, Plus, Search, Timer, Trash2, Upload, X } from 'lucide-react';
import { ConfirmDialog, Panel, formatDateTime } from './ui';
import { api } from '../services/api';
import { useJarvis } from '../stores/useJarvis';
import type { MemoryItem } from '../types';

const CATEGORIES = ['all', 'fact', 'preference', 'project', 'goal', 'note', 'date', 'summary', 'instruction'];

function downloadFile(filename: string, content: string, mime = 'application/json') {
  const blob = new Blob([content], { type: mime });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export default function MemoryPanel() {
  const [section, setSection] = useState<'memories' | 'notes' | 'reminders'>('memories');
  const memories = useJarvis((s) => s.memories);
  const notes = useJarvis((s) => s.notes);
  const reminders = useJarvis((s) => s.reminders);
  const timers = useJarvis((s) => s.timers);
  const refreshMemories = useJarvis((s) => s.refreshMemories);
  const refreshProductivity = useJarvis((s) => s.refreshProductivity);
  const addMemory = useJarvis((s) => s.addMemory);
  const updateMemory = useJarvis((s) => s.updateMemory);
  const deleteMemory = useJarvis((s) => s.deleteMemory);
  const clearMemories = useJarvis((s) => s.clearMemories);
  const importMemories = useJarvis((s) => s.importMemories);
  const addNote = useJarvis((s) => s.addNote);
  const updateNote = useJarvis((s) => s.updateNote);
  const deleteNote = useJarvis((s) => s.deleteNote);
  const addReminder = useJarvis((s) => s.addReminder);
  const deleteReminder = useJarvis((s) => s.deleteReminder);
  const addTimer = useJarvis((s) => s.addTimer);
  const cancelTimer = useJarvis((s) => s.cancelTimer);
  const pushToast = useJarvis((s) => s.pushToast);

  const [category, setCategory] = useState('all');
  const [query, setQuery] = useState('');
  const [newMemory, setNewMemory] = useState('');
  const [newCategory, setNewCategory] = useState('fact');
  const [newPinned, setNewPinned] = useState(false);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [editText, setEditText] = useState('');
  const [confirm, setConfirm] = useState<null | { title: string; message: string; action: () => Promise<void> | void }>(null);
  const [noteTitle, setNoteTitle] = useState('');
  const [noteContent, setNoteContent] = useState('');
  const [editingNote, setEditingNote] = useState<number | null>(null);
  const [editNoteTitle, setEditNoteTitle] = useState('');
  const [editNoteContent, setEditNoteContent] = useState('');
  const [reminderText, setReminderText] = useState('');
  const [reminderWhen, setReminderWhen] = useState('tomorrow at 9 AM');
  const [timerMinutes, setTimerMinutes] = useState('5');
  const [now, setNow] = useState(Date.now());
  const fileRef = useRef<HTMLInputElement | null>(null);

  useEffect(() => {
    refreshMemories();
    refreshProductivity();
  }, [refreshMemories, refreshProductivity]);

  useEffect(() => {
    const id = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(id);
  }, []);

  const filtered = memories.filter((m) => (category === 'all' || m.category === category) && (!query.trim() || m.content.toLowerCase().includes(query.trim().toLowerCase())));

  const submitMemory = async () => {
    const content = newMemory.trim();
    if (!content) return;
    await addMemory(content, newCategory, newPinned);
    setNewMemory('');
    setNewPinned(false);
    pushToast('success', 'Memory saved', 'JARVIS will remember this.');
  };

  const startEdit = (m: MemoryItem) => {
    setEditingId(m.id);
    setEditText(m.content);
  };
  const saveEdit = async () => {
    if (editingId === null || !editText.trim()) return;
    await updateMemory(editingId, { content: editText.trim() });
    setEditingId(null);
  };

  const exportAll = async () => {
    try {
      const res = await api<{ success: boolean; data: unknown }>('/api/memory/export');
      downloadFile(`jarvis-memory-export-${new Date().toISOString().slice(0, 10)}.json`, JSON.stringify(res.data, null, 2));
      pushToast('success', 'Export ready', 'Memory export file downloaded.');
    } catch (err) {
      pushToast('error', 'Export failed', err instanceof Error ? err.message : String(err));
    }
  };

  const onImportFile = async (file: File) => {
    try {
      const text = await file.text();
      const data = JSON.parse(text);
      await importMemories(data, false);
    } catch {
      pushToast('error', 'Import failed', 'That file is not a valid JARVIS memory export.');
    }
  };

  const submitNote = async () => {
    if (!noteTitle.trim() && !noteContent.trim()) return;
    const title = noteTitle.trim() || noteContent.trim().slice(0, 50);
    await addNote(title, noteContent.trim());
    setNoteTitle('');
    setNoteContent('');
    pushToast('success', 'Note saved', title);
  };

  const submitReminder = async () => {
    if (!reminderText.trim() || !reminderWhen.trim()) return;
    const ok = await addReminder(reminderText.trim(), reminderWhen.trim());
    if (ok) {
      pushToast('success', 'Reminder set', `${reminderText.trim()} — ${reminderWhen.trim()}`);
      setReminderText('');
    }
  };

  const submitTimer = async () => {
    const mins = Number(timerMinutes);
    if (!Number.isFinite(mins) || mins <= 0 || mins > 1440) {
      pushToast('warn', 'Timer', 'Enter a number of minutes between 1 and 1440.');
      return;
    }
    await addTimer(Math.round(mins * 60), `Timer ${mins} min`);
    pushToast('success', 'Timer started', `${mins} minute(s).`);
  };

  return (
    <div className="flex h-full min-h-0 flex-col gap-3 fade-in">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-1.5">
          {([
            { id: 'memories', label: `Memories (${memories.length})`, icon: <Brain size={13} /> },
            { id: 'notes', label: `Notes (${notes.length})`, icon: <FileText size={13} /> },
            { id: 'reminders', label: `Reminders & Timers (${reminders.length + timers.length})`, icon: <Bell size={13} /> },
          ] as const).map((s) => (
            <button key={s.id} type="button" className={`btn-ghost !py-2 ${section === s.id ? '!border-cyan !bg-cyan/15 !text-cyan' : ''}`} onClick={() => setSection(s.id)}>
              {s.icon} {s.label}
            </button>
          ))}
        </div>
        {section === 'memories' && (
          <div className="flex items-center gap-1.5">
            <button type="button" className="btn-ghost !py-1.5 !text-[0.7rem]" onClick={exportAll}><Download size={12} /> Export</button>
            <button type="button" className="btn-ghost !py-1.5 !text-[0.7rem]" onClick={() => fileRef.current?.click()}><Upload size={12} /> Import</button>
            <input
              ref={fileRef}
              type="file"
              accept="application/json,.json"
              className="hidden"
              onChange={(e) => {
                const f = e.target.files?.[0];
                if (f) onImportFile(f);
                e.target.value = '';
              }}
            />
            <button
              type="button"
              className="btn-ghost danger !py-1.5 !text-[0.7rem]"
              disabled={memories.length === 0}
              onClick={() => setConfirm({ title: 'Clear all memories', message: `Delete all ${memories.length} saved memories? This cannot be undone. Notes and reminders are not affected.`, action: clearMemories })}
            >
              <Trash2 size={12} /> Clear all
            </button>
          </div>
        )}
      </div>

      {section === 'memories' && (
        <div className="grid min-h-0 flex-1 gap-3 lg:grid-cols-[1fr_340px]">
          <Panel title="Saved memories" icon={<Brain size={12} className="text-cyan" />} className="min-h-0">
            <div className="flex h-full min-h-0 flex-col">
              <div className="flex shrink-0 flex-wrap items-center gap-2 border-b border-cyan/10 p-2.5">
                <div className="relative min-w-[180px] flex-1">
                  <Search size={12} className="pointer-events-none absolute left-2.5 top-1/2 -translate-y-1/2 text-muted" />
                  <input className="holo-input !py-1.5 !pl-8 !text-xs" placeholder="Search memories…" value={query} onChange={(e) => setQuery(e.target.value)} />
                </div>
                <div className="flex flex-wrap gap-1">
                  {CATEGORIES.map((c) => (
                    <button key={c} type="button" className={`chip cursor-pointer ${category === c ? '!border-cyan !bg-cyan/20 !text-cyan' : ''}`} onClick={() => setCategory(c)}>
                      {c}
                    </button>
                  ))}
                </div>
              </div>
              <div className="scroll-area min-h-0 flex-1 space-y-2 p-3">
                {filtered.length === 0 ? (
                  <div className="flex h-full flex-col items-center justify-center gap-2 text-center text-xs text-muted">
                    <Brain size={24} className="text-cyan/40" />
                    {memories.length === 0 ? 'No memories yet. Add one on the right, or say “Jarvis, remember that my name is Asim.”' : 'No memories match your filter.'}
                  </div>
                ) : (
                  filtered.map((m) => (
                    <div key={m.id} className={`border p-2.5 ${m.pinned ? 'border-cyan/40 bg-cyan/[0.06]' : 'border-cyan/12 bg-navy/45'}`}>
                      <div className="flex items-start justify-between gap-2">
                        <div className="flex min-w-0 flex-wrap items-center gap-1.5">
                          <span className="chip !py-0.5 !text-[0.58rem]">{m.category}</span>
                          {!!m.pinned && <span className="chip !border-warning/40 !py-0.5 !text-[0.58rem] !text-warning">Pinned</span>}
                          <span className="text-[0.6rem] text-muted/70">{formatDateTime(m.updated_at)}</span>
                        </div>
                        <div className="flex shrink-0 items-center gap-1">
                          <button type="button" className="icon-btn !h-6 !w-6" title={m.pinned ? 'Unpin' : 'Pin memory'} onClick={() => updateMemory(m.id, { pinned: !m.pinned })}>
                            {m.pinned ? <PinOff size={11} /> : <Pin size={11} />}
                          </button>
                          <button type="button" className="icon-btn !h-6 !w-6" title="Edit memory" onClick={() => startEdit(m)}>
                            <FileText size={11} />
                          </button>
                          <button type="button" className="icon-btn !h-6 !w-6 hover:!border-danger hover:!text-danger" title="Delete memory" onClick={() => setConfirm({ title: 'Delete memory', message: `Delete this memory?\n\n“${m.content}”`, action: () => deleteMemory(m.id) })}>
                            <Trash2 size={11} />
                          </button>
                        </div>
                      </div>
                      {editingId === m.id ? (
                        <div className="mt-2 space-y-1.5">
                          <textarea className="holo-input min-h-[60px] !text-xs" value={editText} onChange={(e) => setEditText(e.target.value)} />
                          <div className="flex gap-1.5">
                            <button type="button" className="btn-ghost !py-1 !text-[0.68rem]" onClick={saveEdit}><Check size={11} /> Save</button>
                            <button type="button" className="btn-ghost !py-1 !text-[0.68rem]" onClick={() => setEditingId(null)}><X size={11} /> Cancel</button>
                          </div>
                        </div>
                      ) : (
                        <p className="mt-1.5 whitespace-pre-wrap break-words text-[0.8rem] leading-relaxed text-ink/95" style={{ userSelect: 'text' }}>{m.content}</p>
                      )}
                    </div>
                  ))
                )}
              </div>
            </div>
          </Panel>

          <Panel title="Teach JARVIS" icon={<Plus size={12} className="text-cyan" />} className="min-h-0">
            <div className="scroll-area h-full space-y-3 p-3">
              <p className="text-[0.72rem] leading-relaxed text-muted">
                Memories persist across restarts and are used by JARVIS in conversations. Avoid storing passwords or financial details.
              </p>
              <label className="block">
                <span className="mb-1 block text-[0.66rem] uppercase tracking-wider text-muted">Memory</span>
                <textarea
                  className="holo-input min-h-[96px] !text-xs"
                  placeholder="e.g. My name is Asim and I am studying computer science."
                  value={newMemory}
                  onChange={(e) => setNewMemory(e.target.value)}
                />
              </label>
              <div className="grid grid-cols-2 gap-2">
                <label className="block">
                  <span className="mb-1 block text-[0.66rem] uppercase tracking-wider text-muted">Category</span>
                  <select className="holo-input !py-1.5 !text-xs" value={newCategory} onChange={(e) => setNewCategory(e.target.value)}>
                    {CATEGORIES.filter((c) => c !== 'all').map((c) => (
                      <option key={c} value={c}>{c}</option>
                    ))}
                  </select>
                </label>
                <label className="flex items-end gap-2 pb-1.5 text-xs text-muted">
                  <input type="checkbox" checked={newPinned} onChange={(e) => setNewPinned(e.target.checked)} className="accent-[#00F0FF]" /> Pin memory
                </label>
              </div>
              <button type="button" className="btn-holo w-full" disabled={!newMemory.trim()} onClick={submitMemory}>
                <Plus size={13} /> Save memory
              </button>
              <div className="divider" />
              <div className="space-y-1.5 text-[0.7rem] text-muted">
                <div className="font-display text-[0.62rem] uppercase tracking-wider text-cyan">Voice examples</div>
                <div>“Jarvis, remember that my name is Asim.”</div>
                <div>“Jarvis, remember that I am studying computer science.”</div>
                <div>“Jarvis, what do you remember about my current project?”</div>
                <div>“Jarvis, remind me tomorrow at 5 PM to study cybersecurity.”</div>
              </div>
            </div>
          </Panel>
        </div>
      )}

      {section === 'notes' && (
        <div className="grid min-h-0 flex-1 gap-3 lg:grid-cols-[1fr_340px]">
          <Panel title="Notes" icon={<FileText size={12} className="text-cyan" />} className="min-h-0">
            <div className="scroll-area h-full space-y-2 p-3">
              {notes.length === 0 ? (
                <div className="flex h-full items-center justify-center text-xs text-muted">No notes yet. Create one with the form, or say “Jarvis, take a note: …”.</div>
              ) : (
                notes.map((n) => (
                  <div key={n.id} className="border border-cyan/12 bg-navy/45 p-2.5">
                    {editingNote === n.id ? (
                      <div className="space-y-1.5">
                        <input className="holo-input !py-1.5 !text-xs" value={editNoteTitle} onChange={(e) => setEditNoteTitle(e.target.value)} />
                        <textarea className="holo-input min-h-[80px] !text-xs" value={editNoteContent} onChange={(e) => setEditNoteContent(e.target.value)} />
                        <div className="flex gap-1.5">
                          <button type="button" className="btn-ghost !py-1 !text-[0.68rem]" onClick={async () => { await updateNote(n.id, editNoteTitle.trim() || n.title, editNoteContent); setEditingNote(null); }}><Check size={11} /> Save</button>
                          <button type="button" className="btn-ghost !py-1 !text-[0.68rem]" onClick={() => setEditingNote(null)}><X size={11} /> Cancel</button>
                        </div>
                      </div>
                    ) : (
                      <>
                        <div className="flex items-start justify-between gap-2">
                          <div className="min-w-0">
                            <div className="truncate text-sm text-ink">{n.title}</div>
                            <div className="text-[0.6rem] text-muted/70">{formatDateTime(n.updated_at)}</div>
                          </div>
                          <div className="flex shrink-0 gap-1">
                            <button type="button" className="icon-btn !h-6 !w-6" title="Edit note" onClick={() => { setEditingNote(n.id); setEditNoteTitle(n.title); setEditNoteContent(n.content); }}>
                              <FileText size={11} />
                            </button>
                            <button type="button" className="icon-btn !h-6 !w-6 hover:!border-danger hover:!text-danger" title="Delete note" onClick={() => setConfirm({ title: 'Delete note', message: `Delete the note “${n.title}”?`, action: () => deleteNote(n.id) })}>
                              <Trash2 size={11} />
                            </button>
                          </div>
                        </div>
                        {n.content && <p className="mt-1.5 whitespace-pre-wrap break-words text-[0.78rem] leading-relaxed text-ink/85" style={{ userSelect: 'text' }}>{n.content}</p>}
                      </>
                    )}
                  </div>
                ))
              )}
            </div>
          </Panel>
          <Panel title="New note" icon={<Plus size={12} className="text-cyan" />}>
            <div className="space-y-3 p-3">
              <label className="block">
                <span className="mb-1 block text-[0.66rem] uppercase tracking-wider text-muted">Title</span>
                <input className="holo-input !text-xs" placeholder="Note title" value={noteTitle} onChange={(e) => setNoteTitle(e.target.value)} />
              </label>
              <label className="block">
                <span className="mb-1 block text-[0.66rem] uppercase tracking-wider text-muted">Content</span>
                <textarea className="holo-input min-h-[140px] !text-xs" placeholder="Write anything…" value={noteContent} onChange={(e) => setNoteContent(e.target.value)} />
              </label>
              <button type="button" className="btn-holo w-full" disabled={!noteTitle.trim() && !noteContent.trim()} onClick={submitNote}>
                <Plus size={13} /> Save note
              </button>
            </div>
          </Panel>
        </div>
      )}

      {section === 'reminders' && (
        <div className="grid min-h-0 flex-1 gap-3 lg:grid-cols-2">
          <Panel title="Reminders" icon={<Bell size={12} className="text-cyan" />} className="min-h-0">
            <div className="flex h-full min-h-0 flex-col">
              <div className="shrink-0 space-y-2 border-b border-cyan/10 p-3">
                <div className="grid gap-2 sm:grid-cols-[1fr_190px]">
                  <input className="holo-input !py-1.5 !text-xs" placeholder="Remind me to…" value={reminderText} onChange={(e) => setReminderText(e.target.value)} />
                  <input className="holo-input !py-1.5 !text-xs" placeholder="tomorrow at 5 PM" value={reminderWhen} onChange={(e) => setReminderWhen(e.target.value)} />
                </div>
                <div className="flex items-center justify-between gap-2">
                  <span className="text-[0.64rem] text-muted">Natural times: “in 20 minutes”, “tomorrow at 9 AM”, “today at 18:30”.</span>
                  <button type="button" className="btn-holo !py-1.5" disabled={!reminderText.trim() || !reminderWhen.trim()} onClick={submitReminder}>
                    <Plus size={12} /> Add
                  </button>
                </div>
              </div>
              <div className="scroll-area min-h-0 flex-1 space-y-2 p-3">
                {reminders.length === 0 ? (
                  <div className="flex h-full items-center justify-center text-xs text-muted">No pending reminders.</div>
                ) : (
                  reminders.map((r) => (
                    <div key={r.id} className="flex items-center justify-between gap-2 border border-cyan/12 bg-navy/45 px-2.5 py-2">
                      <div className="min-w-0">
                        <div className="break-words text-sm text-ink">{r.text}</div>
                        <div className="text-[0.64rem] text-cyan/80">{formatDateTime(r.due_at)}</div>
                      </div>
                      <button type="button" className="icon-btn !h-7 !w-7 hover:!border-danger hover:!text-danger" title="Delete reminder" onClick={() => deleteReminder(r.id)}>
                        <Trash2 size={12} />
                      </button>
                    </div>
                  ))
                )}
              </div>
            </div>
          </Panel>

          <Panel title="Timers" icon={<Timer size={12} className="text-cyan" />} className="min-h-0">
            <div className="flex h-full min-h-0 flex-col">
              <div className="shrink-0 space-y-2 border-b border-cyan/10 p-3">
                <div className="flex flex-wrap gap-1.5">
                  {[1, 5, 10, 25].map((m) => (
                    <button key={m} type="button" className="btn-ghost !py-1.5 !text-[0.7rem]" onClick={() => { setTimerMinutes(String(m)); addTimer(m * 60, `Timer ${m} min`); pushToast('success', 'Timer started', `${m} minute(s).`); }}>
                      {m} min
                    </button>
                  ))}
                </div>
                <div className="flex gap-2">
                  <input className="holo-input !py-1.5 !text-xs" type="number" min={1} max={1440} value={timerMinutes} onChange={(e) => setTimerMinutes(e.target.value)} placeholder="Minutes" />
                  <button type="button" className="btn-holo !py-1.5" onClick={submitTimer}><Plus size={12} /> Start</button>
                </div>
              </div>
              <div className="scroll-area min-h-0 flex-1 space-y-2 p-3">
                {timers.length === 0 ? (
                  <div className="flex h-full items-center justify-center text-xs text-muted">No active timers.</div>
                ) : (
                  timers.map((t) => {
                    const remaining = Math.max(0, Math.round((t.ends_at * 1000 - now) / 1000));
                    const mm = Math.floor(remaining / 60);
                    const ss = remaining % 60;
                    return (
                      <div key={t.id} className="flex items-center justify-between gap-2 border border-cyan/12 bg-navy/45 px-2.5 py-2">
                        <div>
                          <div className="text-sm text-ink">{t.label}</div>
                          <div className="font-mono text-lg text-cyan glow-text">{String(mm).padStart(2, '0')}:{String(ss).padStart(2, '0')}</div>
                        </div>
                        <button type="button" className="btn-ghost danger !py-1 !text-[0.68rem]" onClick={() => cancelTimer(t.id)}><X size={11} /> Cancel</button>
                      </div>
                    );
                  })
                )}
              </div>
            </div>
          </Panel>
        </div>
      )}

      <ConfirmDialog
        open={!!confirm}
        title={confirm?.title || ''}
        message={confirm?.message || ''}
        confirmLabel="Delete"
        danger
        onCancel={() => setConfirm(null)}
        onConfirm={async () => {
          const c = confirm;
          setConfirm(null);
          if (c) await c.action();
        }}
      />
    </div>
  );
}
