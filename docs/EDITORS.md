# Editor support

`mavrix lsp` is a standard [Language Server](https://microsoft.github.io/language-server-protocol/) (stdio, no dependencies).
It provides: live **errors and warnings**, **formatting**, **completion** (keywords, snippets, your own names),
**hover** help and a document **outline**.

Make sure the `mavrix` command works in your terminal first (`pip install -e .`).

## VS Code
See [`editors/vscode`](../editors/vscode/README.md).

## Neovim (0.10+)
```lua
vim.filetype.add({ extension = { mvx = "mavrix" } })
vim.api.nvim_create_autocmd("FileType", {
  pattern = "mavrix",
  callback = function()
    vim.lsp.start({ name = "mavrix", cmd = { "mavrix", "lsp" }, root_dir = vim.fn.getcwd() })
  end,
})
```
Format with `:lua vim.lsp.buf.format()`.

## Helix (`~/.config/helix/languages.toml`)
```toml
[language-server.mavrix]
command = "mavrix"
args = ["lsp"]

[[language]]
name = "mavrix"
scope = "source.mavrix"
file-types = ["mvx"]
comment-token = "#"
indent = { tab-width = 4, unit = "    " }
language-servers = ["mavrix"]
auto-format = true
```

## Emacs (eglot)
```elisp
(add-to-list 'auto-mode-alist '("\\.mvx\\'" . prog-mode))
(with-eval-after-load 'eglot
  (add-to-list 'eglot-server-programs '(prog-mode . ("mavrix" "lsp"))))
```

## Formatter without an editor
```bash
mavrix fmt file.mvx          # rewrite in place (folders work too)
mavrix fmt --check src/      # CI: exit 1 if anything needs formatting
mavrix fmt --diff file.mvx   # show the changes only
```
