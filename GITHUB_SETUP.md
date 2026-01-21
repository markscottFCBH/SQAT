# GitHub Setup (SQAT)

This guide walks you through publishing this repo to GitHub as `SQAT`.

## Prerequisites

- Git installed (`git --version`).
- A GitHub account (and org, if applicable).

## 1) Create the GitHub repo

1. Go to https://github.com/new
2. Repository name: `SQAT`
3. Keep it empty (no README, .gitignore, or license).
4. Create repository.

## 2) Initialize and push from this folder

Open PowerShell in the repo root and run:

```powershell
git init
git add .
git commit -m "Initial import"
git branch -M main
git remote add origin https://github.com/<YOUR_ORG_OR_USER>/SQAT.git
git push -u origin main
```

If a git repo already exists here, skip `git init` and use:

```powershell
git remote add origin https://github.com/<YOUR_ORG_OR_USER>/SQAT.git
git push -u origin main
```

If a remote already exists:

```powershell
git remote set-url origin https://github.com/<YOUR_ORG_OR_USER>/SQAT.git
git push -u origin main
```

## Optional: SSH remote

If you use SSH:

```powershell
git remote set-url origin git@github.com:<YOUR_ORG_OR_USER>/SQAT.git
git push -u origin main
```

## Optional: Large audio files

If you plan to version large audio assets, consider Git LFS:

```powershell
git lfs install
git lfs track "*.wav" "*.flac" "*.mp3" "*.ogg" "*.m4a" "*.opus"
```

Then commit the generated `.gitattributes` file.
