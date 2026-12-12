# AMY-website — aamy.online

Static marketing site (plain HTML/CSS/JS, no build step) in the app's
"Pixel Playground" theme. Every **Log in** / **Get started** button links to the
app at `https://app.aamy.online/login` and `/signup`. Sign-in itself happens on
the app, so sessions, cookies and Google sign-in keep working unchanged.

```
AMY-website/
├── index.html          the page
├── 404.html
├── robots.txt
└── assets/
    ├── css/site.css    theme (same tokens as AMY-frontend)
    ├── js/site.js      menu, typing terminal, pixel background, media fallbacks
    ├── images/         your images (see images/README.md for file names)
    └── video/          hero.mp4 / demo.mp4 (see video/README.md)
```

Preview locally: `cd AMY-website && python3 -m http.server 8000` → http://localhost:8000

If the app moves to another address, search-and-replace `https://app.aamy.online`
in `index.html` and `404.html`.

Hosting: see `AMY-Deployment/docs/GPU_SERVER_HOSTING.md` § 5
(Caddy serves `aamy.online` from `/var/www/aamy.online` and proxies
`app.aamy.online` to the app; publish with `AMY-Deployment/scripts/deploy-website.sh`).
