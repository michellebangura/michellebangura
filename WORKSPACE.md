# Website Workspace

This repo (`michellebangura/michellebangura`) is Michelle Bangura's profile site
and also serves as the hub for managing related website projects.

## Sibling repos

The working environment expects the following sibling layout:

```
/home/user/
├── michellebangura/      # this repo (profile / global executive site)
├── michellebglobal/      # Michelle B Global site (not yet on GitHub)
└── kombragroup-site/     # KombraGroup site
```

## Setup

Clone the repos as siblings of this one:

```sh
cd ..
git clone https://github.com/michellebangura/kombragroup-site.git

# michellebglobal does not yet exist on GitHub. Create it, then:
mkdir michellebglobal && cd michellebglobal
git init -b main
# ...add files...
git remote add origin https://github.com/michellebangura/michellebglobal.git
git push -u origin main
```

## Related repos under michellebangura

- [`michellebangura`](https://github.com/michellebangura/michellebangura) — this repo (profile site)
- [`kombragroup-site`](https://github.com/michellebangura/kombragroup-site) — KombraGroup top-level site
- [`kombragroup`](https://github.com/michellebangura/kombragroup) — legacy/alt KombraGroup repo
- [`kombracare-site`](https://github.com/michellebangura/kombracare-site) — KombraCare home
- [`kombravillage-site`](https://github.com/michellebangura/kombravillage-site) — KombraVillage home
- [`assets`](https://github.com/michellebangura/assets) — shared public assets
