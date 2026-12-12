// Static server with Range support and byte counters, for the VC-159 browser test.
import http from "node:http";
import fs from "node:fs";
import path from "node:path";
import zlib from "node:zlib";
const root = path.resolve(".");
const map = { "/img/": path.resolve("../img") + "/", "/uk/": path.resolve("node_modules/unkernel/dist") + "/" };
const types = { ".html": "text/html", ".mjs": "text/javascript", ".js": "text/javascript", ".wasm": "application/wasm", ".erofs": "application/octet-stream" };
let stats = {};
const gz = new Map();
http.createServer((req, res) => {
  const u = new URL(req.url, "http://x");
  if (u.pathname === "/stats") { res.end(JSON.stringify(stats)); return; }
  if (u.pathname === "/reset") { stats = {}; res.end("{}"); return; }
  let file = path.join(root, u.pathname === "/" ? "page.html" : u.pathname);
  for (const [p, d] of Object.entries(map)) if (u.pathname.startsWith(p)) file = d + u.pathname.slice(p.length);
  if (!fs.existsSync(file) || fs.statSync(file).isDirectory()) { res.statusCode = 404; res.end(); return; }
  const size = fs.statSync(file).size;
  const h = { "Content-Type": types[path.extname(file)] || "application/octet-stream", "Cache-Control": "no-store", "Accept-Ranges": "bytes" };
  const count = (n) => { const s = (stats[u.pathname] ||= { requests: 0, bytes: 0 }); s.requests++; s.bytes += n; };
  const range = req.headers.range && /bytes=(\d+)-(\d*)/.exec(req.headers.range);
  if (range) {
    const a = +range[1], b = range[2] ? Math.min(+range[2], size - 1) : size - 1;
    res.writeHead(206, { ...h, "Content-Range": `bytes ${a}-${b}/${size}`, "Content-Length": b - a + 1 });
    count(b - a + 1);
    fs.createReadStream(file, { start: a, end: b }).pipe(res);
    return;
  }
  if (file.endsWith(".wasm") && /gzip/.test(req.headers["accept-encoding"] || "")) {
    if (!gz.has(file)) gz.set(file, zlib.gzipSync(fs.readFileSync(file), { level: 9 }));
    const body = gz.get(file);
    res.writeHead(200, { ...h, "Content-Encoding": "gzip", "Content-Length": body.length });
    count(body.length); res.end(body); return;
  }
  res.writeHead(200, { ...h, "Content-Length": size });
  count(size);
  fs.createReadStream(file).pipe(res);
}).listen(8159, "127.0.0.1", () => console.log("http://localhost:8159/"));
