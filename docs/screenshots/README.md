# UI screenshots

Before/after captures of the stock NVR web interface and the nasfull
modernization (v1.2.0 skin + v1.3.0 text navigation).

| File | What it shows |
|---|---|
| `compare_login.png` | login page: photo-background table → clean white card |
| `compare_system.png` | System page: GIF icon toolbar → text tab bar + breadcrumb; restyled controls |
| `compare_storage.png` | Storage page: same transformation |
| `before_*.png` / `after_*.png` | individual raw captures (1280×900) |
| `nasfile.png` | the nasfile drag & drop file manager (`/nasfile/`) |

Captured with headless Chrome (puppeteer) against the live device:

- **before**: stock `scripts/ping.css` + stock `top.php` (extracted from the
  stock firmware payload)
- **after**: nasfull v1.3.0 — `modern_ui.css` appended to `ping.css` and the
  text-nav `top.php` replacement

Remaining image elements visible in the "after" shots (the in-page
"Network Video Recorder" banner strip and content icons on Home/Playback
pages) are page-body graphics, not navigation — see README "possible next
steps".
