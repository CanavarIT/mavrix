import io
import json
import unittest

from mavrix.lsp import Server

URI = "file:///demo.mvx"


def session(*messages):
    """Feed messages to a server, return everything it answered."""
    def frame(m):
        body = json.dumps({"jsonrpc": "2.0", **m}).encode()
        return b"Content-Length: %d\r\n\r\n" % len(body) + body

    out = io.BytesIO()
    server = Server(io.BytesIO(b"".join(frame(m) for m in messages)), out)
    code = server.run()
    raw, replies = out.getvalue(), []
    while raw:
        head, _, rest = raw.partition(b"\r\n\r\n")
        n = int(head.split(b":")[1])
        replies.append(json.loads(rest[:n]))
        raw = rest[n:]
    return code, replies


def open_doc(text):
    return {"method": "textDocument/didOpen", "params": {"textDocument": {"uri": URI, "text": text}}}


def request(i, method, **params):
    params.setdefault("textDocument", {"uri": URI})
    return {"id": i, "method": method, "params": params}


END = [{"id": 99, "method": "shutdown"}, {"method": "exit"}]


class LspTests(unittest.TestCase):
    def diagnostics(self, text):
        _, replies = session(open_doc(text), *END)
        pub = [r for r in replies if r.get("method") == "textDocument/publishDiagnostics"]
        return pub[-1]["params"]["diagnostics"]

    def test_initialize_and_clean_exit(self):
        code, replies = session({"id": 1, "method": "initialize", "params": {}}, *END)
        self.assertEqual(code, 0)
        caps = replies[0]["result"]["capabilities"]
        self.assertTrue(caps["documentFormattingProvider"])

    def test_error_squiggle_has_range_and_hint(self):
        d = self.diagnostics("set a = 1\nif a thn\nend\n")
        self.assertEqual(len(d), 1)
        self.assertEqual(d[0]["severity"], 1)
        self.assertEqual(d[0]["range"]["start"], {"line": 1, "character": 5})
        self.assertEqual(d[0]["range"]["end"], {"line": 1, "character": 8})
        self.assertIn("then", d[0]["message"])

    def test_warning_and_clean_file(self):
        self.assertEqual(self.diagnostics("set list = [1]\n")[0]["severity"], 2)
        self.assertEqual(self.diagnostics('say "ok"\n'), [])

    def test_unknown_name_error(self):
        d = self.diagnostics("set total = 1\nsay totl\n")
        self.assertIn("not defined", d[0]["message"])

    def test_diagnostics_clear_after_fix(self):
        _, replies = session(
            open_doc("say (\n"),
            {"method": "textDocument/didChange", "params": {"textDocument": {"uri": URI},
                                                            "contentChanges": [{"text": 'say "x"\n'}]}},
            *END,
        )
        pubs = [r["params"]["diagnostics"] for r in replies if r.get("method") == "textDocument/publishDiagnostics"]
        self.assertTrue(pubs[0])
        self.assertEqual(pubs[-1], [])

    def test_formatting(self):
        _, replies = session(open_doc("set  x=1\n"), request(1, "textDocument/formatting"), *END)
        edits = [r for r in replies if r.get("id") == 1][0]["result"]
        self.assertEqual(edits[0]["newText"], "set x = 1\n")

    def test_formatting_skips_broken_programs(self):
        _, replies = session(open_doc("if x then\n"), request(1, "textDocument/formatting"), *END)
        self.assertEqual([r for r in replies if r.get("id") == 1][0]["result"], [])

    def test_hover_completion_symbols(self):
        text = "define greet(name)\n    give back name\nend\nset total = 1\n"
        _, replies = session(
            open_doc(text),
            request(1, "textDocument/hover", position={"line": 0, "character": 2}),
            request(2, "textDocument/completion", position={"line": 3, "character": 0}),
            request(3, "textDocument/documentSymbol"),
            *END,
        )
        by_id = {r["id"]: r["result"] for r in replies if "id" in r}
        self.assertIn("define", by_id[1]["contents"]["value"])
        labels = {i["label"] for i in by_id[2]["items"]}
        self.assertTrue({"greet", "total", "if", "repeat times"} <= labels)
        self.assertEqual(by_id[3][0]["name"], "greet")

    def test_utf16_columns(self):
        d = self.diagnostics('say "😀" + oops\n')
        self.assertEqual(d[0]["range"]["start"]["character"], 11)  # emoji counts as 2 units

    def test_unknown_request_gets_error(self):
        _, replies = session({"id": 5, "method": "nope/what", "params": {}}, *END)
        self.assertEqual(replies[0]["error"]["code"], -32601)


if __name__ == "__main__":
    unittest.main()
