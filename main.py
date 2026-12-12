import gc
import os

gc.disable()

try:
    from _json import make_scanner
except ImportError:  # pragma: no cover - CPython always ships _json
    make_scanner = None


class _ScanCtx:
    """Attribute bundle the C JSON scanner reads its hooks from."""

    object_hook = None
    parse_int = int
    parse_float = float
    parse_constant = float
    strict = True
    object_pairs_hook = None
    memo = {}


_COMMA_TABLE = bytes.maketrans(b" \n", b",,")

# One scanner for the single run; building it at import keeps the parse
# path free of setup work. Its memo only ever holds object keys, and this
# input has none, so sharing it is safe.
_SCAN = make_scanner(_ScanCtx()) if make_scanner is not None else None


def _parse_ints(data):
    # The input is plain decimal integers separated by single spaces and
    # newlines, so turning both separators into commas yields a JSON array
    # body. The stdlib C scanner then converts every integer in one C pass,
    # which beats splitting into token objects and mapping int over them.
    # Small inputs and any scanner surprise fall back to the plain route.
    if _SCAN is not None and len(data) > 8192:
        try:
            text = (b"[" + data.translate(_COMMA_TABLE)[:-1] + b"]").decode()
            return _SCAN(text, 0)[0]
        except Exception:
            pass
    return list(map(int, data.split()))


def main():
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    name = os.listdir(in_dir)[0]
    with open(os.path.join(in_dir, name), "rb") as fh:
        data = fh.read()

    nl = data.find(b"\n")
    head = data[:nl].split()
    n = int(head[0])
    m = int(head[1])

    if n == 1:
        answer = 0
    elif m < n - 1:
        answer = -1
    else:
        flat = _parse_ints(data)
        del data
        us = flat[2::3]
        vs = flat[3::3]
        ws = flat[4::3]
        del flat
        # Sorting edge indices by weight keeps every comparison inside
        # Timsort's C loop; building (weight, u, v) tuples or packed
        # integers first costs more than it saves. A graph with exactly
        # n-1 edges needs no ordering at all: it is either a tree (every
        # edge is taken) or disconnected.
        if m == n - 1:
            order = range(m)
        else:
            order = sorted(range(m), key=ws.__getitem__)
        need = n - 1
        taken = 0
        total = 0
        if m * 4 > n * 7:
            # Dense side: many edges are rejected, so keep each vertex's
            # component label directly readable (comp[u] != comp[v] is the
            # whole test) and relabel the smaller component on a union.
            # Member lists are threaded through nxt/tail so relabelling
            # touches only the smaller side: O(n log n) relabels in all.
            comp = list(range(n))
            size = [1] * n
            nxt = [-1] * n
            tail = list(range(n))
            for i in order:
                ru = comp[us[i]]
                rv = comp[vs[i]]
                if ru != rv:
                    if size[ru] < size[rv]:
                        ru, rv = rv, ru
                    x = rv
                    while x != -1:
                        comp[x] = ru
                        x = nxt[x]
                    nxt[tail[ru]] = rv
                    tail[ru] = tail[rv]
                    size[ru] += size[rv]
                    total += ws[i]
                    taken += 1
                    if taken == need:
                        break
        else:
            # Sparse side: most edges are taken, so union-find with path
            # halving and union by size wins; relabelling would dominate.
            # Equal immediate parents prove same component without a find.
            parent = list(range(n))
            size = [1] * n
            for i in order:
                u = us[i]
                v = vs[i]
                pu = parent[u]
                pv = parent[v]
                if pu == pv:
                    continue
                ru = pu
                while parent[ru] != ru:
                    parent[ru] = parent[parent[ru]]
                    ru = parent[ru]
                rv = pv
                while parent[rv] != rv:
                    parent[rv] = parent[parent[rv]]
                    rv = parent[rv]
                if ru != rv:
                    if size[ru] < size[rv]:
                        ru, rv = rv, ru
                    parent[rv] = ru
                    size[ru] += size[rv]
                    total += ws[i]
                    taken += 1
                    if taken == need:
                        break
        answer = total if taken == need else -1

    out_name = name[:-3] + ".out" if name.endswith(".in") else name + ".out"
    fd = os.open(os.path.join(out_dir, out_name),
                 os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644)
    os.write(fd, (str(answer) + "\n").encode())
    os._exit(0)


main()
