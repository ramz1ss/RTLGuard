![RTLGuard by RAMZISS](assets/banner.webp)

<p align="center">
  <a href="#using-the-plugin"><img src="assets/badges/plugin.svg" alt="PLUGIN Grok Build" height="28"></a>
  <a href=".cursor-plugin/plugin.json"><img src="assets/badges/version.svg" alt="VERSION 0.1.0" height="28"></a>
  <a href="LICENSE"><img src="assets/badges/license.svg" alt="LICENSE MIT" height="28"></a>
  <a href="tests/test_rtlguard.py"><img src="assets/badges/tests.svg" alt="LINUX TESTS 17 passed" height="28"></a>
  <br>
  <a href="#try-the-included-checkout"><img src="assets/badges/python.svg" alt="PYTHON 3.10+" height="28"></a>
  <a href="commands"><img src="assets/badges/commands.svg" alt="COMMANDS 3" height="28"></a>
  <a href="examples"><img src="assets/badges/language.svg" alt="LANGUAGES EN / AR" height="28"></a>
  <a href="#scope-and-privacy"><img src="assets/badges/mode.svg" alt="CHECKER Offline" height="28"></a>
</p>

# RTLGuard

**Check English and Arabic interfaces before release.** Run the checker locally or use the three commands in a compatible Grok Build client.

[Try the example](#try-the-included-checkout) · [Plugin commands](#using-the-plugin) · [Privacy and limits](#scope-and-privacy)

Your checkout component supplies `{amount}`. The Arabic translation asks for `{price}`. Both JSON files are valid, but the customer could see a placeholder where the price should be. RTLGuard finds the exact key and explains what changed.

<p dir="rtl" lang="ar">يفحص البرنامج ملفات الترجمة العربية والإنجليزية ويكشف المفاتيح الناقصة والمتغيّرات التي تغيّرت، ويراجع اتجاه الصفحة ومحاذاة العناصر.</p>

![English and Arabic checkout layouts with opposite reading directions](assets/checkout.webp)

## Try the included checkout

Run from the folder containing this README with Python 3.10 or newer. No packages, account or API key are required for the checker. Windows users can replace `python3` with `py -3`.

```sh
python3 -I skills/rtlguard/scripts/check.py examples/en.json examples/before/ar.json --html examples/before/cart.html --css examples/before/cart.css --report audit.html
```

Open audit.html locally. Exit 1 is expected. The example contains these findings.

| Location | Result | Action |
|---|---|---|
| /checkout/back | Error | Restore the missing key |
| /checkout/total | Error | Change {price} back to {amount} |
| cart.html | Error | Set dir="rtl" on the Arabic document |
| /checkout/pay | Review | Translate “Pay now” as “ادفع الآن” |
| cart.css | Review | Consider margin-inline-start |
| cart.css | Review | Consider text-align: start |

Compare with the corrected files.

```sh
python3 -I skills/rtlguard/scripts/check.py examples/en.json examples/after/ar.json --html examples/after/cart.html --css examples/after/cart.css --strict --json
```

Expect zero findings and exit 0. Open the saved reports locally from [before](examples/before/report.html) and [after](examples/after/report.html). To rerun the tests use `python3 -B tests/test_rtlguard.py`.

## Using the plugin

This repository is a single plugin. Its manifest is [.cursor-plugin/plugin.json](.cursor-plugin/plugin.json). Install through a client supporting the Grok Build plugin format. Check the client’s command list for the names or namespaced variants below. Client discovery has not yet been tested.

| Command | Purpose |
|---|---|
| /rtl-check | Separate hard errors from items needing human review |
| /rtl-report | Write a private HTML comparison with English and Arabic text |
| /rtl-gate | Fail on any finding, including warnings |

Try this prompt with the repository open.

> Use RTLGuard on examples/en.json and examples/before/ar.json. Include cart.html and cart.css from examples/before. Show the exact keys that broke and create a new report named checkout-review.html. Leave my source files alone.

## Scope and privacy

- Accepts UTF-8 JSON objects with string leaves, including nested keys. Duplicate keys, arrays, empty objects, non-string leaves and invalid files fail validation. Key locations use JSON Pointer. Each input file must be at most 2,000,000 bytes. Supply full Arabic HTML documents and separate CSS files with repeated --html or --css flags.
- Compares simple {name}, {{name}}, ${name} and common %s, %d, %f, %i placeholders, including numbered printf forms. Complex brace messages need human review. Escaping conventions and other format syntaxes are outside this version.
- Text matching, direction controls and physical CSS are review hints. The CSS scan is heuristic and covers selected declarations in standalone stylesheets. It cannot evaluate JS-generated UI, computed styles, runtime direction changes, translation quality or all plural rules. Visually test mobile layouts and mixed numbers in the running application.
- Exit 0 means no blocking findings. Exit 1 means at least one error or any finding with --strict. Exit 2 means an input or execution error. --json outputs structured findings. --report requires a new .html path and never overwrites an existing file.
- The helper reads only requested files and writes only an explicitly requested report. No network calls, hooks, credentials, package installation or remote services. The report includes both catalogs in plain text. Treat it as private. Keys and placeholder names appear in diagnostic output. The host AI service has its own data handling.
- For direction markup see [W3C guidance](https://www.w3.org/International/questions/qa-html-dir.html). For packaging see the [plugin reference](https://docs.grok.com/build/agents-window/reference/plugins).

[MIT license](LICENSE) · RAMZISS
