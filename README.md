# Papers Anywhere

**Connect Claude directly to your Zotero library.** Ask questions about your papers and get answers with word-for-word quotes, powered by the search and PDF reading of [Zocrates](https://github.com/alexplaka/Zocrates). It can also keep your PDFs in your own Google Drive, so you aren't held back by Zotero's free 300 MB of storage.

- **Chat on the go.** It runs on an always-on Ubuntu server, so you can use it from your phone, tablet or laptop, even when your own computer is off.
- **Tested with Claude Code and Google Antigravity.** The installer sets up Claude Code. Antigravity needs [a few manual steps](docs/setup.md#6-optional-extras).
- **No server?** [Your own computer may work too](#can-i-run-it-on-my-own-computer), with some limits.

> **Unofficial and experimental.** This is a personal project shared as is. It is not affiliated with or endorsed by Zotero, Zocrates, Anthropic, Google or any other project named here. Back up your Zotero folder before you try it.

It stands on two projects that do the real work: **[Zotero](https://www.zotero.org)** and **[Zocrates](https://github.com/alexplaka/Zocrates)** by alexplaka. See [CREDITS.md](CREDITS.md).

## What you get

- **Chat from anywhere.** Ask about your papers in the Claude app through [Remote Control](https://code.claude.com/docs/en/remote-control).
- **Answers you can check.** Every cited answer must include word-for-word quotes. An automatic check looks for each quote in the paper's text and rejects invented ones. It checks that a quote is real, not that it proves the claim: that part is still yours.
- **Three links per source:** the paper in your Zotero app, the PDF in Google Drive, and a text version in the chat.
- **Add and organise by chat.** Add a paper by DOI or PDF, write notes, make collections. Deleting only moves things to Zotero's Trash.
- **Readable Google Drive folders** that follow your Zotero collections, with PDFs and notes side by side.
- **It looks after itself:** new papers every 5 minutes, a nightly backup to your Drive, and a health check that restarts frozen parts and can email you.
- **Optional:** searchable descriptions of figures (free Gemini key), more searches for new papers (free OpenAlex key), file sync through your own Drive, and Google's Antigravity as a second chat app.

## How it works

```mermaid
flowchart LR
  Z[Zotero on your devices] <-->|Zotero sync| S
  subgraph S[Your Linux server]
    ZS[Zotero, no screen] --> ZC[Zocrates: PDF to text, search]
    ZC --> T[MCP tools]
    T --> C[Claude Code]
  end
  C <-->|Remote Control| A[Claude app on phone, tablet, laptop]
  S -->|one-way copy and backup| D[Google Drive]
```

Zotero stays the original. Everything else is a copy made from it.

## What you need

| | |
|---|---|
| **Server** | Ubuntu 24.04, ARM64 or x86-64, 2 CPUs, **8 GB of memory** (12 GB for two people), about 20 GB of free disk. The x86-64 path has not been tested yet. |
| **Claude** | A paid plan that includes Claude Code |
| **Zotero** | A free account |
| **Google** | An account with some Drive space, and a free Google Cloud project for the sign-in |

The software costs nothing. Your server, Claude plan and any extra storage may.

### Can I run it on my own computer?

Yes, if it runs Ubuntu 24.04 and has 8 GB of memory or more. The chat then works only while that computer is on, awake and online, and converting papers will keep it busy.

| Your computer | Can it work? |
|---|---|
| **Ubuntu 24.04** | Yes, with the same installer. Not tested on a laptop yet. |
| **Mac or Windows** | Not directly. An Ubuntu 24.04 virtual machine should work, but it is untested. |

If you only want to chat at your desk, [Zocrates](https://github.com/alexplaka/Zocrates) on its own is simpler: it is a Zotero add-on that runs on your computer.

## Install

```bash
git clone https://github.com/adityaldy/papers-anywhere && cd papers-anywhere
sudo ./install.sh --user papers --name Papers
```

It creates a separate Linux user without a password or admin rights, downloads about 3 GB (and about 3 GB of search models on first use), and prints one command to run on your own computer for the sign-ins. Follow **[docs/setup.md](docs/setup.md)** for those steps.

For a second person on the same server, run it again with other ports:

```bash
sudo ./install.sh --user papers-sam --name Zotero --zotero-port 23129 --backend-port 8775 --display 98
```

Converting PDFs takes about 1 to 4 minutes each on 2 small CPUs, so a library of 100 papers may take a night.

To remove it: `sudo ./uninstall.sh --user papers`. Your Zotero account and Drive are not touched.

## Privacy and safety

- **What leaves your server:** the passages Claude reads go to Anthropic. Copies and backups go to your Google Drive. With the optional Gemini key, figures go to Google, and on the free plan Google may use them to improve its products. Don't turn that on for unpublished or confidential work.
- **Nothing is opened to the internet** except the optional WebDAV service, which has a password. The local ports only accept their own Linux user.
- **Drive access is limited** to files this tool creates (`drive.file`).
- **Whoever runs the server can read everything on it**, including saved sign-ins. Tell the other people who use it.
- **Copyright:** the library is for your own reading. Don't share converted papers, and don't use this to get around access rules. Paywalled papers need your own legal access.

## Known limits

- Zotero for Android can't open links to a paper, so use the PDF link there.
- Text version links open in the Claude desktop app only.
- Formulas may convert badly. Check them, and any quote you publish, against the PDF.
- **Not tested yet on a fresh install:** the guided sign-in from start to finish, `cloud/deploy-webdav.sh`, and x86-64 servers. The rest was tested on a clean ARM64 Ubuntu 24.04 system. Reports are welcome in Issues.
- It relies on Zotero 11's local interface and Zocrates 0.96.0. Newer versions may need changes, so the installer pins both.

## Checking and changing things

```bash
sudo -iu papers python3 tools/selftest.py                          # 29 checks, uses throwaway items only
sudo python3 /usr/local/lib/paper-library/health.py --dry          # is everything working?
journalctl -u paper-update-papers -n 50                            # conversions
```

## Licence

[AGPL-3.0-or-later](LICENSE), the same as Zocrates, because the chat tools are built on its code. If you offer a changed version to others over a network, you must offer them its source too.

The search model that Zocrates downloads (Jina embeddings) has its own licence, **CC BY-NC 4.0: non-commercial use only**.
