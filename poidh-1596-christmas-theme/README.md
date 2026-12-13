# poidh Christmas theme (bounty base/1596)

- Bounty: https://poidh.xyz/base/bounty/1596
- Pull request (against `staging`): https://github.com/picsoritdidnthappen/poidh-app/pull/1670
- Live demo: https://qlufiq-collab.github.io/bounty-submissions/poidh-1596-christmas-theme/demo/

![Christmas theme on poidh](claim.png)

Mobile (375 px): [mobile.png](mobile.png)

## About the demo

`demo/` is a static export of the pull request branch, so it can run on GitHub Pages.
The theme code is the code in the PR. `make-demo.py` holds the demo-only changes,
none of which are in the PR:

- recorded public API data instead of a server and database
- wallet connectors removed, so nothing can be signed
- opens in the Christmas theme (the PR keeps the normal default)
- only the home, list and sampled bounty pages exist; other links show a notice

Use the icon button in the header to cycle light, dark, cyber and Christmas.
