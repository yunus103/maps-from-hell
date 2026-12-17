# Project rules

## Portable architecture
The game may later move to a native engine (Godot/Unity) for Steam and mobile. Keep logic portable so a port only rewrites rendering and UI:

- Game logic (economy, orders, missions, NPC/traffic decisions, save data) is plain TypeScript. It never imports `three` or touches the DOM.
- Three.js and DOM code is a thin view layer: it reads logic state and draws it. Logic never calls into the view.
- Persistent data goes through a single storage module, never `localStorage` directly. (Module not built yet: `shift`, `economy` and `types` still call `localStorage`; route them through it when touched.)
- Files that mix logic and visuals (`game/damage`, `game/markers`, `game/passengers`, `car` building its own model) get split when a task already opens them. No standalone refactor tasks for this.
