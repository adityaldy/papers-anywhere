# Setup, step by step

Allow about 30 minutes for the sign-ins. Conversion then runs by itself.

## 1. Back up Zotero
On your computer: sync, quit Zotero, copy your `Zotero` folder somewhere safe, reopen Zotero.

## 2. Install
`sudo ./install.sh --user papers --name Papers`. You can run it again: it keeps your library and sign-ins.

## 3. Make a Google sign-in (free, once)
This lets the server write to your Drive, only to files it creates itself.
1. Create a project at [console.cloud.google.com](https://console.cloud.google.com) and turn on the **Google Drive API**.
2. Open **Google Auth Platform**, choose **External**, and give the app a name.
3. Under **Clients**, create a **Desktop app**. Keep the Client ID and secret.
4. Under **Audience**, publish the app. In *Testing* the sign-in ends after 7 days. Google may ask for a homepage and privacy page: use real pages of your own, for example on GitHub Pages. You don't need its verification for your own use with this limited access.

## 4. Sign in
Run the command the installer printed, **on your own computer**. It opens two private tunnels, so nothing is exposed.
1. **Zotero:** connect a VNC viewer to `127.0.0.1:5901` with the password shown. In Zotero: **Edit > Settings > Sync**, sign in, close the settings and click the green sync arrow. When the script asks, click **Always Allow** on Zotero's screen.
2. **Google Drive:** paste the Client ID and secret, then open the `127.0.0.1:53682` link in the browser of the same computer.
3. **Claude:** open the link and sign in.
4. **First questions:** choose a theme, trust the folder, type `/exit`.

The chat appears in the Claude app within a minute. The Drive folders **Zotero Library** and **Zotero Sync (don't touch)** can be moved anywhere in your Drive.

## 5. Zotero files
By default the server uses Zotero's own file storage (300 MB free). If your PDFs already sync there, you're done. For more room without paying Zotero, `cloud/deploy-webdav.sh` runs a small WebDAV server that keeps the files in your Drive. Use the same WebDAV details on every device. **Keep the old files on zotero.org until every device works.**

## 6. Optional extras
- **Email alerts:** make a free check at [healthchecks.io](https://healthchecks.io) with period and grace of 30 minutes, then `sudo /usr/local/lib/paper-library/set-alert.sh`.
- **More online searches:** a free [OpenAlex](https://openalex.org/settings/api) key, then `run/openalex-key.sh`.
- **Figure descriptions:** a free [Gemini key](https://aistudio.google.com/apikey) **from a project without billing**, then `run/gemini-key.sh`. Read the privacy note in the README first.
- **Zotero links:** they pass through a tiny static page, because the Claude app removes `zotero://` links. The item code is never sent to the page's host. To use your own copy, publish `docs/open.html` and install with `--open-url`.
- **Antigravity (agy):** the `chat/agy-*.json` files and `chat/GEMINI.md` are templates for the same tools and checks. The installer doesn't set this up yet. Their settings switch permission prompts off, so read them first.

## If something is wrong
| Problem | Try |
|---|---|
| Added on your computer, not in the chat | Let Zotero sync there. The server can't see the paper before that. |
| In Drive, but the chat can't find it | It is still being converted |
| Chat says the library is offline | `sudo python3 /usr/local/lib/paper-library/health.py --dry` |
| Drive sign-in ended | Run `run/drive-login.sh` again with the tunnel from step 4 |
| Need a backup | `Zotero Backup (don't touch)` in your Drive: 7 daily and 3 monthly. `tools/restore-test.py` checks the newest. |
