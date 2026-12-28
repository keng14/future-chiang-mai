// Local viewer: node web/serve.mjs  ->  http://localhost:5178
// For a phone or tablet on the same Wi-Fi: node web/serve.mjs --phone  ->  https address to type in (browsers only open the camera over https)
import http from 'node:http';
import https from 'node:https';
import { execFileSync } from 'node:child_process';
import { createReadStream, existsSync, mkdirSync, readFileSync, statSync } from 'node:fs';
import { networkInterfaces } from 'node:os';
import { join, normalize, extname, sep } from 'node:path';
const root = import.meta.dirname + sep, phone = process.argv.includes('--phone');
const type = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.json': 'application/json', '.glb': 'model/gltf-binary', '.jpg': 'image/jpeg' };      // nothing else is served, so not the key either
const answer = (q, r) => {
  try {
    const p = normalize(join(root, decodeURIComponent(q.url.split('?')[0]).replace(/\/$/, '/index.html')));
    if (!p.startsWith(root) || !type[extname(p)]) throw 0;
    r.writeHead(200, { 'content-type': type[extname(p)], 'content-length': statSync(p).size, 'cache-control': 'no-cache' });
    createReadStream(p).pipe(r);
  } catch { r.writeHead(404).end('not found'); }
};
if (!phone) http.createServer(answer).listen(5178, '127.0.0.1', () => console.log('http://localhost:5178'));
else {
  const dir = join(root, '..', '.phone-cert'), key = join(dir, 'key.pem'), cert = join(dir, 'cert.pem');
  if (!existsSync(cert)) {      // a certificate made on this computer; the phone warns once and lets you go on
    mkdirSync(dir, { recursive: true });
    const args = ['req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-days', '365', '-subj', '/CN=chiang-mai-local', '-keyout', key, '-out', cert];
    const tools = ['openssl', 'C:/Program Files/Git/usr/bin/openssl.exe', 'C:/Program Files/Git/mingw64/bin/openssl.exe', 'C:/Program Files/Git/ucrt64/bin/openssl.exe'];
    if (!tools.some(t => { try { execFileSync(t, args, { stdio: 'ignore' }); return true; } catch { return false; } })) { console.error('openssl not found: install Git for Windows'); process.exit(1); }
  }
  const host = process.env.HOST || '0.0.0.0';
  https.createServer({ key: readFileSync(key), cert: readFileSync(cert) }, answer).listen(5179, host, () => {
    for (const a of Object.values(networkInterfaces()).flat()) if (a.family === 'IPv4' && !a.internal) console.log(`https://${a.address}:5179`);
  });
}
