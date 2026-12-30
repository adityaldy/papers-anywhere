# Credits

This project mostly connects other people's work. Thank you to:

| Project | What it does here | Licence |
|---|---|---|
| **[Zotero](https://www.zotero.org)** ([source](https://github.com/zotero/zotero)), Corporation for Digital Scholarship | The library itself: papers, notes, collections and sync | AGPL-3.0 |
| **[Zocrates](https://github.com/alexplaka/Zocrates)** by alexplaka | PDF conversion, search, contents lists, related papers, online discovery. `tools/server.py` started from its MCP tools, and the research rules in `chat/SKILL.md` from its way of working | AGPL-3.0-or-later |
| [Docling](https://github.com/docling-project/docling) | Turns PDFs into structured text | MIT |
| [Jina embeddings](https://huggingface.co/jinaai/jina-embeddings-v5-text-nano) by Jina AI | Search by meaning | CC BY-NC 4.0 (non-commercial) |
| [Chroma](https://github.com/chroma-core/chroma) and [SQLite](https://sqlite.org) | Search index | Apache-2.0, public domain |
| [PyTorch](https://pytorch.org) and [Transformers](https://github.com/huggingface/transformers) | Run the models | BSD-style, Apache-2.0 |
| [rclone](https://rclone.org) | Google Drive copies, backups and WebDAV | MIT |
| [Model Context Protocol](https://modelcontextprotocol.io) | Connects the tools to the chat | See the project |
| [uv](https://github.com/astral-sh/uv) by Astral | Python setup | MIT or Apache-2.0 |
| [Poppler](https://poppler.freedesktop.org), Xvfb, [x11vnc](https://github.com/LibVNC/x11vnc), [tmux](https://github.com/tmux/tmux) | PDF tools and the virtual screen | GPL and others, from Ubuntu |

Services you can connect: [Claude](https://claude.com) by Anthropic, [OpenAlex](https://openalex.org), Google Drive, Gemini and Antigravity, [healthchecks.io](https://healthchecks.io).

None of these programs is copied into this repository, apart from the parts derived from Zocrates described above. The installer downloads them from their own sources. Names and trademarks belong to their owners, and none of them endorses this project.

Changes made to the Zocrates-derived code: added library editing, Google Drive and Zotero links, readable text versions and labels for AI-written figure descriptions. Zocrates itself is installed unmodified; `tools/backend_main.py` changes two things while it runs (PDFs are converted 25 pages at a time, and searching isn't blocked while a paper is added).

Built with [Claude Code](https://claude.com/claude-code).
