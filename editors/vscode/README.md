# Mavrix for VS Code

Highlighting, **live error squiggles**, **format document**, completion (with snippets), hover help and an outline for `.mvx` files.

## Install from source
```bash
pip install -e ../..            # makes the `mavrix` command available
cd editors/vscode && npm install
```
Then copy this folder to `~/.vscode/extensions/mavrix-language` (or run `npx @vscode/vsce package` and install the `.vsix`) and restart VS Code.

If `mavrix` is not on your PATH, set **Mavrix: Path** in the settings.
