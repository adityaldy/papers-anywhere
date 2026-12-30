"""Starts Zocrates with one change: PDFs are converted in short-lived helper processes, CHUNK pages at a time.
Memory is freed after every part, a stuck part is killed, and unreadable parts fall back to plain text.
argv: (none) = run the backend; 'part' src first last out.json = helper."""
import logging, os, runpy, subprocess, sys, tempfile
from pathlib import Path
sys.path[:] = [p for p in sys.path if os.path.abspath(p or '.') != os.path.dirname(os.path.abspath(__file__))]  # our scripts must not shadow libraries
CHUNK, LIMIT = 25, 1500
log = logging.getLogger('split_converter')
def pages(src):
    try:
        for l in subprocess.run(['pdfinfo', src], capture_output=True, text=True, errors='replace', timeout=60).stdout.splitlines():
            if l.startswith('Pages:'): return int(l.split()[1])
    except (OSError, ValueError, subprocess.TimeoutExpired): pass
    return 0
def helper(src, a, b, out):
    from zocrates.rag.document_converters import DoclingLocalConverter
    c = DoclingLocalConverter()._create_converter_instance()
    kw = {'page_range': (a, b)} if a else {}
    c.convert(src, **kw).document.save_as_json(Path(out))
def plain(src, a, b):
    from docling_core.types.doc import DoclingDocument, DocItemLabel
    d = DoclingDocument(name=Path(src).stem)
    t = subprocess.run(['pdftotext', '-f', str(a), '-l', str(b), src, '-'], capture_output=True, text=True, errors='replace', timeout=120).stdout
    for x in t.replace('\f', '\n\n').split('\n\n'):
        if x.strip(): d.add_text(label=DocItemLabel.TEXT, text=' '.join(x.split()))
    return d
class Result:
    def __init__(self, document): self.document = document
class Split:
    def convert(self, src):
        from docling_core.types.doc import DoclingDocument
        src = str(src); n = pages(src) if src.lower().endswith('.pdf') else 0
        parts = [(a, min(a + CHUNK - 1, n)) for a in range(1, n + 1, CHUNK)] or [(0, 0)]; docs = []; bad = 0
        with tempfile.TemporaryDirectory(prefix='part-') as tmp:
            for i, (a, b) in enumerate(parts):
                out = f'{tmp}/{i}.json'; ok = False
                for attempt in (1, 2):
                    try:
                        r = subprocess.run([sys.executable, __file__, 'part', src, str(a), str(b), out], timeout=LIMIT, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
                        if r.returncode == 0 and os.path.getsize(out) > 2: ok = True; break
                        log.warning('pages %s-%s try %s failed (%s): %s', a, b, attempt, r.returncode, r.stderr.decode(errors='replace')[-300:])
                    except (subprocess.TimeoutExpired, OSError) as e: log.warning('pages %s-%s try %s: %s', a, b, attempt, type(e).__name__)
                if ok: docs.append(DoclingDocument.load_from_json(Path(out))); os.unlink(out)
                elif a: bad += 1; docs.append(plain(src, a, b))
                else: raise RuntimeError('conversion failed')
        if bad == len(parts): raise RuntimeError('every part failed')
        if len(parts) > 1: log.warning('joined %d parts, %d as plain text', len(parts), bad)
        return Result(docs[0] if len(docs) == 1 else DoclingDocument.concatenate(docs))
def ingest(self, item_key, item_id, chunks, extra_metadata=None):
    """VectorStore.ingest_document, but vectors are made before the lock is taken, so searches keep working,
    and unchanged text keeps the vector it already has."""
    if not chunks: return
    texts = [c.text for c in chunks]; have = {}
    try:
        with self._rw_lock: old = self._collection.get(where={'item_key': item_key}, include=['documents', 'embeddings'])
        have = {d: [float(x) for x in e] for d, e in zip(old['documents'], old['embeddings'])}
    except Exception as e: log.warning('no vectors reused for %s: %s', item_key, e)
    todo = list(dict.fromkeys(t for t in texts if t not in have)); reused = len(texts) - len(todo)
    def make(ts):
        for i in range(0, len(ts), 4):
            v = self._embedder(ts[i:i + 4], task='retrieval', prompt_name='document')
            if v is None or len(v) != len(ts[i:i + 4]) or any(x is None or len(x) == 0 for x in v): raise ValueError('embedding failed')
            have.update(zip(ts[i:i + 4], v))
    make(todo)
    if len({len(have[t]) for t in texts}) > 1: make([t for t in dict.fromkeys(texts) if t not in todo])   # the model changed
    vectors = [have[t] for t in texts]
    with self._rw_lock:
        self._ensure_collection_dimension(len(vectors[0])); self._delete_item(item_key)
        self._write_document_chunks(item_key, item_id, chunks, texts, vectors, extra_metadata)
    log.warning('indexed %s: %d parts, %d reused', item_key, len(texts), max(0, reused))
if __name__ == '__main__':
    if sys.argv[1:2] == ['part']: helper(sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5])
    else:
        from zocrates.rag.document_converters import DoclingLocalConverter as D
        D._get_converter = lambda self, force_cpu=False: Split()
        from zocrates.rag.vector_store import VectorStore
        VectorStore.ingest_document = ingest
        sys.argv = ['zocrates.fast_api_app']; runpy.run_module('zocrates.fast_api_app', run_name='__main__', alter_sys=True)
