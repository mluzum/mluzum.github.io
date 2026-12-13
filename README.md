# Matthew Luzum — Personal Website

Jekyll site for Prof. Matthew Luzum (IFUSP, University of São Paulo), designed to match [group.luzum.org](https://group.luzum.org).

## Switching Domain to `matt.luzum.org` & `teaching.luzum.org`

Right now the site previews at `https://mluzum.github.io` and links course pages to `https://matt.luzum.org`. When you are ready to switch domains:

1. **Google Sites & DNS (`teaching.luzum.org`):**
   - Add a `CNAME` record `teaching` → `ghs.googlehosted.com` at your DNS registrar.
   - In Google Sites (**Settings → Custom domains**), add `teaching.luzum.org` and remove `matt.luzum.org`.
2. **GitHub Pages & DNS (`matt.luzum.org`):**
   - Change the `matt` `CNAME` record at your DNS registrar to point to `mluzum.github.io`.
   - In `_config.yml`, set `url: "https://matt.luzum.org"` and `teaching_url: "https://teaching.luzum.org"`.
   - Add a `CNAME` file containing `matt.luzum.org` (or set it in **Settings → Pages → Custom domain**).

All old `/Home/...`, `/hydro`, and `/heavy-ion-journal-club` paths already have redirect stubs ready to forward to `site.teaching_url`.
