"""Wraps the dashboard in a password-protected page for publishing online.

The dashboard is encrypted (AES-256-GCM, key from the password via PBKDF2-SHA256),
so the published file holds no readable data. The browser decrypts it after the
password is entered. The password comes from the PAGE_PASSWORD environment variable
(a GitHub Actions secret), never from this file.

"Remember this device": after unlocking, the browser keeps the derived AES key (not
the password) in localStorage for 24 hours, so that device opens the page without
asking again. The salt is fixed so the key stays the same across the daily rebuilds;
a fresh random IV is still used for every build. Changing PAGE_PASSWORD (or SALT)
signs out every remembered device.

Usage: PAGE_PASSWORD=... python lock_page.py dashboard.html site/index.html
"""

from __future__ import annotations

import base64
import os
import sys
from pathlib import Path

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

from brand import HEAD_ICONS, LOGO_CSS, LOGO_TILE

ITERATIONS = 250_000
# Fixed (not secret) so remembered keys keep working after each daily rebuild.
SALT = b"rsi-screener-online/remember-v1"

PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex">
<title>RSI Screener</title>
__ICONS__
<style>
__LOGOCSS__
:root{--bg:#f7f7f5;--panel:#fff;--fg:#1d1d1b;--muted:#6b6b66;--line:#e4e3de;--bad:#c2410c;color-scheme:light}
@media (prefers-color-scheme:dark){:root:not([data-theme=light]){--bg:#161615;--panel:#1f1f1d;--fg:#ededea;--muted:#a3a39d;--line:#34342f;--bad:#fb923c;color-scheme:dark}}
:root[data-theme=dark]{--bg:#161615;--panel:#1f1f1d;--fg:#ededea;--muted:#a3a39d;--line:#34342f;--bad:#fb923c;color-scheme:dark}
body{margin:0;min-height:100vh;display:grid;place-items:center;background:var(--bg);color:var(--fg);font:15px/1.45 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif}
form{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:28px;width:min(340px,88vw);display:flex;flex-direction:column;gap:12px}
h1{font:400 26px/1.2 Georgia,serif;margin:0}
p{margin:0;color:var(--muted);font-size:13px}
input,button{font:inherit;padding:10px 12px;border-radius:10px;border:1px solid var(--line);background:var(--bg);color:var(--fg)}
button{background:var(--fg);color:var(--bg);border-color:var(--fg);cursor:pointer;font-weight:600}
#err{color:var(--bad);min-height:1.2em}
.rem{display:flex;align-items:center;gap:8px;color:var(--muted);font-size:13px;cursor:pointer}
.rem input{padding:0;margin:0;width:16px;height:16px;accent-color:var(--fg)}
button:disabled{opacity:.75;cursor:default}
.foot{display:flex;justify-content:space-between;align-items:center;gap:12px;border-top:1px solid var(--line);margin-top:-2px;padding-top:12px;font-size:12px;color:var(--muted)}
.foot span{display:flex;align-items:center;gap:5px}
.foot span:last-child{color:var(--fg)}
body{transition:opacity .2s ease}
body.out{opacity:0}
.bar{height:4px;border-radius:4px;background:var(--line);overflow:hidden;opacity:0;transition:opacity .2s ease}
.bar i{display:block;height:100%;width:0;background:var(--fg);border-radius:4px;transition:width 1.4s cubic-bezier(.2,.7,.3,1)}
.busy .bar{opacity:1}
#load{display:none;width:min(340px,88vw);flex-direction:column;gap:12px}
#load .bar{opacity:1}
html.auto form{display:none}
html.auto #load{display:flex}
@keyframes shake{20%,60%{transform:translateX(-6px)}40%,80%{transform:translateX(6px)}}
.shake{animation:shake .35s ease}
@media (prefers-reduced-motion:reduce){body,.bar i{transition:none}.shake{animation:none}}
</style>
<script>
// Use the theme picked on the dashboard (Light / Dark), if any.
try { const t = JSON.parse(localStorage.getItem("rsi-screener:theme")); if (t === "light" || t === "dark") document.documentElement.dataset.theme = t; } catch (e) {}
// A remembered device skips the password box: show the loading bar from the first paint.
try { const s = JSON.parse(localStorage.getItem("rsi-remember") || "null");
  if (s && s.k && s.until > Date.now()) document.documentElement.classList.add("auto"); } catch (e) {}
</script>
</head>
<body>
<form id="f">
  <h1 class="logo">__LOGO__RSI Screener</h1>
  <p>Enter the password to view the dashboard.</p>
  <input id="pw" type="password" autocomplete="current-password" placeholder="Password" autofocus>
  <label class="rem"><input id="rem" type="checkbox" checked> Remember this device for 24 hours</label>
  <button type="submit" id="go">Open</button>
  <div class="bar"><i></i></div>
  <p id="err"></p>
  <div class="foot"><span><svg viewBox="0 0 24 24" width="12" height="12" aria-hidden="true"><rect x="5" y="11" width="14" height="10" rx="2" fill="none" stroke="currentColor" stroke-width="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4" fill="none" stroke="currentColor" stroke-width="2"/></svg>Private dashboard</span><span>Mr Yogesh Shirsath</span></div>
</form>
<div id="load">
  <h1 class="logo">__LOGO__RSI Screener</h1>
  <div class="bar"><i></i></div>
  <p>Loading dashboard…</p>
</div>
<script>
(() => {
const SALT="__SALT__", IV="__IV__", DATA="__DATA__", ITER=__ITER__;
const STORE = "rsi-remember", DAY = 24 * 60 * 60 * 1000;
const b64 = s => Uint8Array.from(atob(s), c => c.charCodeAt(0));
const toB64 = buf => btoa(String.fromCharCode(...new Uint8Array(buf)));
async function deriveKey(pw) {
  const base = await crypto.subtle.importKey("raw", new TextEncoder().encode(pw), "PBKDF2", false, ["deriveKey"]);
  return crypto.subtle.deriveKey({name:"PBKDF2", salt:b64(SALT), iterations:ITER, hash:"SHA-256"}, base, {name:"AES-GCM", length:256}, true, ["decrypt"]);
}
async function decrypt(key) {
  const plain = await crypto.subtle.decrypt({name:"AES-GCM", iv:b64(IV)}, key, b64(DATA));
  return new TextDecoder().decode(plain);
}
const $ = id => document.getElementById(id);
const wait = ms => new Promise(r => setTimeout(r, ms));
const frame = () => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
// The bar eases towards 85% while the browser works, then fills when the dashboard is ready.
async function startBar(root) { const i = root.querySelector(".bar i"); i.style.width = "0"; await frame(); i.style.width = "85%"; return i; }
async function finishBar(i) { i.style.transition = "width .2s ease"; i.style.width = "100%"; if (!calm) await wait(220); }
async function show(html) {
  if (!calm) { document.body.classList.add("out"); await wait(200); }   // fade the lock screen out
  document.open(); document.write(html); document.close();
  if (calm) return;
  const de = document.documentElement;                                    // fade the dashboard in
  de.style.opacity = "0";
  await frame();
  de.style.transition = "opacity .3s ease"; de.style.opacity = "1";
  setTimeout(() => { de.style.removeProperty("opacity"); de.style.removeProperty("transition"); }, 350);
}
function forget() { try { localStorage.removeItem(STORE); } catch (e) {} }
try { sessionStorage.removeItem("rsi-pw"); } catch (e) {}  // old tab-only copy of the password
$("f").addEventListener("submit", async e => {
  e.preventDefault();
  const f = $("f"), go = $("go"), err = $("err");
  if (go.disabled) return;
  go.disabled = true; go.textContent = "Unlocking…"; err.textContent = "";
  f.classList.add("busy");
  const bar = await startBar(f);
  let key, html;
  try { key = await deriveKey($("pw").value); html = await decrypt(key); }
  catch (x) {
    f.classList.remove("busy"); go.disabled = false; go.textContent = "Open";
    err.textContent = "Wrong password.";
    f.classList.remove("shake"); void f.offsetWidth; f.classList.add("shake");
    $("pw").select(); return;
  }
  forget();
  if ($("rem").checked) {
    try {
      const raw = await crypto.subtle.exportKey("raw", key);
      localStorage.setItem(STORE, JSON.stringify({k: toB64(raw), until: Date.now() + DAY}));
    } catch (x) {}
  }
  go.textContent = "Loading dashboard…";
  await finishBar(bar);
  await show(html);
});
(async () => {
  let saved = null;
  try { saved = JSON.parse(localStorage.getItem(STORE) || "null"); } catch (e) {}
  if (!saved || !saved.k || !(saved.until > Date.now())) { if (saved) forget(); return; }
  try {
    // document.open() is ignored while the page is still loading, so wait for it.
    if (document.readyState === "loading") await new Promise(r => document.addEventListener("DOMContentLoaded", r, {once: true}));
    const bar = await startBar($("load"));
    const key = await crypto.subtle.importKey("raw", b64(saved.k), "AES-GCM", false, ["decrypt"]);
    const html = await decrypt(key);
    await finishBar(bar);
    await show(html);
  } catch (e) { forget(); document.documentElement.classList.remove("auto"); $("pw").focus(); }  // password changed: ask again
})();
})();
</script>
</body>
</html>
"""


def lock(html: str, password: str) -> str:
    salt, iv = SALT, os.urandom(12)
    key = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=ITERATIONS).derive(password.encode())
    data = AESGCM(key).encrypt(iv, html.encode("utf-8"), None)
    enc = lambda b: base64.b64encode(b).decode()
    page = PAGE.replace("__ICONS__", HEAD_ICONS).replace("__LOGOCSS__", LOGO_CSS).replace("__LOGO__", LOGO_TILE)
    return (page.replace("__SALT__", enc(salt)).replace("__IV__", enc(iv))
                .replace("__DATA__", enc(data)).replace("__ITER__", str(ITERATIONS)))


def main() -> None:
    src, dst = Path(sys.argv[1]), Path(sys.argv[2])
    password = os.environ.get("PAGE_PASSWORD", "")
    if not password:
        raise SystemExit("PAGE_PASSWORD is not set. Add it as a repository secret on GitHub.")
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(lock(src.read_text(encoding="utf-8"), password), encoding="utf-8")
    print(f"Locked page written to {dst}")


if __name__ == "__main__":
    main()
