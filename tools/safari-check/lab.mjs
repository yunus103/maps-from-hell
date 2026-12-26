// The lab: serves a build with inject.js in front, keeps everything the page reports and sends it commands.
import fs from 'node:fs';
import http from 'node:http';
import path from 'node:path';

const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.webmanifest': 'application/manifest+json', '.wasm': 'application/wasm', '.svg': 'image/svg+xml', '.png': 'image/png', '.jpg': 'image/jpeg', '.webp': 'image/webp', '.gif': 'image/gif', '.mp3': 'audio/mpeg' };
const POLL_MS = 20000; // how long a command request may wait before it is asked again

export const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

export function startLab({ dist, port, out }) { // dist: a build, changed with use()
  fs.mkdirSync(out, { recursive: true });
  const t0 = Date.now(), logFile = path.join(out, 'page.log');
  const note = (m) => fs.appendFileSync(logFile, JSON.stringify({ at: Date.now() - t0, ...m }) + '\n');
  const loads = [], problems = []; // every page load; every error a page reported
  let held = null, waiting = []; // requests kept back until release()
  let poll = null; // the page's open command request: { page, send }
  let seq = 0;
  const answers = new Map();

  const body = (req) => new Promise((done) => {
    let s = '';
    req.on('data', (d) => (s += d)).on('end', () => done(s));
  });

  function serve(url, res) {
    const file = path.join(dist, url.pathname === '/' ? 'index.html' : decodeURIComponent(url.pathname));
    if (!fs.existsSync(file) || fs.statSync(file).isDirectory()) return res.writeHead(404).end();
    res.setHeader('Content-Type', TYPES[path.extname(file)] ?? 'application/octet-stream');
    if (path.basename(file) !== 'index.html') return void fs.createReadStream(file).pipe(res);
    res.setHeader('Cache-Control', 'no-store');
    res.end(fs.readFileSync(file, 'utf8').replace(/<head>/i, '<head><script src="/__inject.js"></script>'));
  }

  const server = http.createServer(async (req, res) => {
    const url = new URL(req.url, 'http://x');
    if (url.pathname === '/__log') {
      const m = JSON.parse(await body(req));
      note(m);
      if (m.hello !== undefined) loads.push({ page: m.page, case: m.hello, at: Date.now() - t0 });
      if (m.problem) problems.push({ page: m.page, case: loads.find((l) => l.page === m.page)?.case, kind: m.problem, text: m.text });
      return res.end();
    }
    if (url.pathname === '/__cmd') {
      const p = { page: url.searchParams.get('page'), send: (m) => { poll = poll === p ? null : poll; clearTimeout(timer); m ? res.end(JSON.stringify(m)) : res.writeHead(204).end(); } };
      const timer = setTimeout(() => p.send(null), POLL_MS);
      req.on('close', () => { if (poll === p) poll = null; });
      return void (poll = p);
    }
    if (url.pathname === '/__result') {
      const m = JSON.parse(await body(req));
      answers.get(m.id)?.(m);
      return res.end();
    }
    if (url.pathname === '/__shot') {
      const parts = [];
      for await (const d of req) parts.push(d);
      fs.writeFileSync(path.join(out, path.basename(url.search.slice(1))), Buffer.concat(parts));
      return res.end();
    }
    if (url.pathname === '/__inject.js') return res.setHeader('Content-Type', 'text/javascript').end(fs.readFileSync(path.join(import.meta.dirname, 'inject.js')));
    // The game in a frame of a fixed size: on the runner Safari doesn't answer a script that sizes its window.
    if (url.pathname === '/__frame') return res.setHeader('Content-Type', 'text/html').end(`<!doctype html><body style="margin:0;background:#888"><iframe allow="autoplay; fullscreen" style="border:0;display:block;width:${+url.searchParams.get('w')}px;height:${+url.searchParams.get('h')}px" src="/?${decodeURIComponent(url.searchParams.get('game'))}"></iframe>`);
    if (url.pathname === '/__blank') return res.setHeader('Content-Type', 'text/html').end('<!doctype html><head><script src="/__inject.js"></script></head><body>lab</body>');
    if (held?.test(url.pathname)) {
      note({ held: url.pathname });
      return void waiting.push(() => serve(url, res));
    }
    serve(url, res);
  }).listen(port);

  // Runs JavaScript in the newest page and gives back its value.
  async function run(js, ms = 15000) {
    const end = Date.now() + ms, page = loads.at(-1)?.page;
    while (!poll || poll.page !== page) {
      if (Date.now() > end) throw new Error(`the page does not answer (${js.slice(0, 60)})`);
      await sleep(20);
    }
    const id = ++seq;
    const answer = new Promise((done, fail) => {
      const timer = setTimeout(() => { answers.delete(id); fail(new Error(`no result in ${ms} ms (${js.slice(0, 60)})`)); }, Math.max(1000, end - Date.now()));
      answers.set(id, (m) => { clearTimeout(timer); answers.delete(id); m.error ? fail(new Error(m.error)) : done(m.value); });
    });
    poll.send({ id, js });
    return answer;
  }

  async function until(js, ms = 60000, every = 200) {
    const end = Date.now() + ms;
    for (;;) {
      const v = await run(js, Math.max(1000, end - Date.now())).catch((e) => { if (Date.now() > end) throw e; });
      if (v) return v;
      if (Date.now() > end) throw new Error(`timed out: ${js.slice(0, 80)}`);
      await sleep(every);
    }
  }

  async function nextLoad(count, ms = 40000) {
    for (const end = Date.now() + ms; loads.length <= count; await sleep(50)) if (Date.now() > end) throw new Error('the page did not load');
    return loads.at(-1);
  }

  return {
    loads, problems, run, until, note, nextLoad, port,
    use(build) { dist = build; },
    hold(re) { held = re; },
    release() { held = null; for (const f of waiting.splice(0)) f(); },
    async goto(url) { const n = loads.length; await run(`void setTimeout(() => location.replace(${JSON.stringify(url)}), 50)`); return nextLoad(n); },
    close() { server.closeAllConnections(); server.close(); },
  };
}
