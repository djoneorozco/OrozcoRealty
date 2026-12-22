# Updating Orozco Realty from Webflow

## Import a fresh export

From a clean checkout of `main`, run these commands. Replace the ZIP path with the file you downloaded. In Terminal, you can drag the ZIP into the window after the final `--` and a space.

```sh
git pull --ff-only
npm run webflow:import -- "$HOME/Downloads/orozcorealty.webflow.zip"
npm run webflow:check
git status --short
git diff --stat
```

The importer uses Python 3.9+ and Git. No npm install is needed. You can also run `python3 scripts/webflow.py import "/path/to/export.zip"`.

The importer validates the site ID and prepares the ZIP in a temporary copy before updating the checkout. It overlays exported assets and pages, leaves files omitted by Webflow in place, and keeps the domain, Netlify code, and repository tools intact. Review any page retirements separately. It does not commit or push.

Check the changed pages and new assets. If the listed changes are all intended, stage those files, review the staged diff, then commit and push.

```sh
git add -- '*.html' css js images videos
git diff --cached --stat
git commit -m "Update Orozco Realty from Webflow"
git push origin main
```

If Webflow supplies new files under `fonts/`, stage those too. Review any unrelated changes separately before staging.

## If you already copied the files manually

Run `npm run webflow:prepare` followed by `npm run webflow:check`. Review the results and stage the repaired files, including any newly restored images. The preparation step can recover the four military PNGs from the last commit. If a different asset is missing, restore it or correct the reference first.

## Safeguards

- Enable the local check once per clone with `git config --local core.hooksPath .githooks` if you have no custom hooks. It checks the staged snapshot before a commit and never stages files. If you already have hooks, call `python3 scripts/webflow.py staged` from your existing pre-commit hook.
- GitHub runs **Webflow checks** for pull requests and pushes to main. This check reports problems independently of GitHub Pages. A direct upload through GitHub bypasses the local hook and can publish before checks finish.
- The script versions local CSS and JavaScript URLs using their file contents. It repairs known obsolete links, contact controls, spelling, font sources and AVIF filenames, and checks local page, image, video, font, script and stylesheet references. The current Privacy and Terms inquiry links lead to Contact Us. Replace those mappings when official documents are ready.
- The bundled Latin WOFF2 fonts come from `@fontsource/cormorant-garamond` and `@fontsource/cinzel` version 5.3.1. Their licenses are in `site-assets/fonts`.
- To run the regression tests, use `python3 -B -m unittest discover -s scripts -p 'test_*.py'`.

After pushing, confirm both **Webflow checks** and **pages build and deployment** have succeeded for your commit. Open [the live site](https://theorozcorealty.com/) in a fresh session on desktop and phone. Test the carousel, both Contact Us links, Buyer’s Brief, the military photo and the footer. Automated checks cannot exercise every dynamic interaction, external service or form delivery.
