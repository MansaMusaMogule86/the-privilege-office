# Editor setup — why VS Code shows errors on the Jinja templates

Every `.html` file in `templates/` holds Jinja template source, not finished HTML. VS Code's built-in
HTML language service parses those files as plain HTML, so anything it cannot read as an HTML attribute
is reported in the Problems panel and counted next to the file in the Explorer:

* `{{ ... }}` inside a start tag — for example
  `<article class="card" style="--delay:{{ loop.index0 * 70 }}ms">`
* `{% if %}` control flow between attributes — for example
  `<button ... {{ 'hidden' if not loop.first }}>`
* Jinja inside `<script>` blocks, which the HTML validator reviews as JavaScript
* Jinja inside `style="..."` attributes, which it reviews as CSS

Measured with `python scripts/template_syntax_report.py`, the repository contains **207 such Jinja
constructs across 19 templates** and **0 templates with genuinely unbalanced tags**. Every rendered page
is additionally checked for unclosed or stray elements by `python scripts/audit_accessibility.py`
(31 routes, 0 findings) and by four unit tests in `tests/test_markup_integrity.py`. In other words: the
badges are an artefact of parsing template source as HTML, not defects in the markup that ships.

## What has been configured

`.vscode/settings.json` and `.vscode/extensions.json` are committed with the project:

| Setting | Reason |
| --- | --- |
| `files.associations: { "*.html": "jinja-html" }` | Opens templates in the Jinja-aware language mode, which understands `{{ }}` and `{% %}` |
| `emmet.includeLanguages: { "jinja-html": "html" }` | Emmet expansions keep working |
| `html.validate.scripts: false`, `html.validate.styles: false` | Stops the HTML validator from reviewing template output as JavaScript or CSS |
| `[jinja-html]` / `[html]` indentation and no default formatter | Templates here are indented with one space and must not be reformatted |
| `python.testing.pytestEnabled` | The test suite is the repository's own, not discovered ad hoc |

`.vscode/extensions.json` recommends **samuelcolvin.jinjahtml** (which registers the `jinja-html`
language mode) together with **charliermarsh.ruff** and **ms-python.python**. VS Code offers to install
recommended extensions when the folder is opened; if the Jinja extension is not installed, the
`html.validate.*` settings still silence the script and style checks.

## Verifying it yourself

After installing the recommended extension and reloading the window:

1. Open `templates/base.html`. The counters beside the template files in the Explorer clear.
2. Run `python scripts/template_syntax_report.py` — it lists the Jinja constructs per template and fails
   if any template has unbalanced tags, so a genuine markup error cannot hide in the noise.
3. Run `python scripts/audit_accessibility.py` — it validates the **rendered** markup of every route,
   which is what visitors and search engines actually receive.

If your editor still shows a warning on a specific line and the two scripts above are clean, it is the
language service guessing at template syntax; adjust that file's association rather than the template.
