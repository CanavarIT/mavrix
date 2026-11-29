# Publishing Mavrix to PyPI

After this, anyone can run `pip install mavrix`. You do this once; later releases are one click.

## 0. Is the name free?
Open <https://pypi.org/project/mavrix/>. **404 = the name is free.** (If it is taken, rename `name` in
`pyproject.toml`, e.g. `mavrix-lang`; the command can stay `mavrix`.)

## 1. One-time setup
1. Create an account at <https://pypi.org/account/register/> and turn on **2FA**.
2. Create the GitHub repository `CanavarIT/mavrix` and push this project.
3. On PyPI go to **Your account → Publishing → Add a new pending publisher** and fill in:

   | Field | Value |
   |---|---|
   | PyPI project name | `mavrix` |
   | Owner | `CanavarIT` |
   | Repository name | `mavrix` |
   | Workflow name | `publish.yml` |
   | Environment name | `pypi` |

   This is *Trusted Publishing*: GitHub proves who it is, so **no password or token is stored anywhere**.
4. In GitHub: **Settings → Environments → New environment** → name it `pypi`
   (tip: add yourself as a *required reviewer* so nothing publishes by accident).
5. *(Optional dress rehearsal)* Repeat steps 3–4 on <https://test.pypi.org> with environment `testpypi`, then run
   **Actions → Publish → Run workflow**. Check <https://test.pypi.org/project/mavrix/>.

## 2. Release checklist
1. Update the version in `src/mavrix/__init__.py` (the single source of truth).
2. Move the notes in `CHANGELOG.md` under the new version.
3. `python -m unittest discover -s tests` and `mavrix fmt --check examples` are green.
4. Commit, push, wait for the CI to turn green.
5. On GitHub: **Releases → Draft a new release** → tag `v0.3.0` (must equal the version, with a leading `v`)
   → **Publish release**.
6. The *Publish* workflow builds, checks and uploads. In a minute:

```bash
pip install mavrix
mavrix version
```

PyPI never lets you replace a file once uploaded, so fix mistakes by releasing a new version (e.g. `0.3.1`).

## Manual upload (without GitHub Actions)
```bash
python -m pip install --upgrade build twine
python -m build                      # creates dist/*.tar.gz and dist/*.whl
twine check --strict dist/*
twine upload dist/*                  # username: __token__   password: your PyPI API token
```
Create the token at **Account settings → API tokens** (scope it to the `mavrix` project after the first upload).
