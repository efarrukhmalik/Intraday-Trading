# GitHub Publishing

Use GitHub Desktop if `git` is not available from PowerShell.

1. Open GitHub Desktop.
2. File > Add local repository.
3. Choose the `IntraDayTrader` folder.
4. If prompted, create a repository there.
5. Review changed files. Do not include `.env`, `appsettings.json`, output runs, cache folders, or model checkpoints.
6. Commit with a clear message such as `Initial public MVP`.
7. Click Publish repository.
8. Keep the repository public only after checking `docs/public_release_checklist.md`.

The `.gitignore` is configured to exclude generated outputs, secrets, caches, and model artifacts.
