// localStorage wrappers that never throw: storage can be disabled or blocked (privacy mode,
// locked-down presentation PCs), and the viewer must still load without saved notes or theme.

export function storageGet(key) {
  try {
    return window.localStorage.getItem(key);
  } catch {
    return null;
  }
}

export function storageSet(key, value) {
  try {
    window.localStorage.setItem(key, value);
  } catch {
    // storage unavailable: the value lives only in component state for this session
  }
}

export function storageRemove(key) {
  try {
    window.localStorage.removeItem(key);
  } catch {
    // storage unavailable: nothing to remove
  }
}

/** Speaker-notes key, namespaced by project so two Beadline projects on one origin never share notes. */
export function notesKey(project, slideId) {
  const projectId = project?.id || project?.docTitle || 'default';
  return `beadline-notes:${projectId}:${slideId}`;
}

/** Old key for a slide's notes: un-namespaced, and slides were called scenes (`scene3`). */
export function legacyNotesKey(slideId) {
  return `beadline-notes-${String(slideId).replace(/^slide/, 'scene')}`;
}

/** Saved notes for a slide, or null. Falls back once to the legacy key so notes typed before
 *  the rename are not lost; the next edit saves them under the namespaced key. */
export function readNotes(project, slideId) {
  return storageGet(notesKey(project, slideId)) ?? storageGet(legacyNotesKey(slideId));
}
