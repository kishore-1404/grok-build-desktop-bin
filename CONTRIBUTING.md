# Contributing

Open an issue for Arch installation or packaging problems. Include the package version, architecture, display protocol when relevant, the commands you ran and the relevant logs. Redact account identifiers, access tokens and paths to private projects. Report application issues to [upstream support](https://docs.grok.com/build/agents-window/help/troubleshooting/install-issues).

Send a focused pull request. Regenerate `.SRCINFO` with `makepkg --printsrcinfo > .SRCINFO` after changing recipe metadata. Release updates must include the signed upstream provenance. Use the [maintenance instructions](docs/maintenance.md) to run verification from a committed change. Include the results you observed and any checks that still need a physical system.

For a packaging security issue that needs a private report, use the repository's GitHub **Security → Report a vulnerability** form.
