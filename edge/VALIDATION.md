# ERPNext edge validation record

Source and image are recorded in `image.json`; `edge/erpnext` is a real pinned
submodule of `edgez-ai/erpnext`. The GitHub Actions run linked there ran on a
native ARM64 runner, tested 20 Sweden cases, built the fork source, checked its
architecture/imports, initialized MariaDB and a Frappe site with ERPNext and the
Sweden app, and verified the HTTP ping endpoint. The expanded integration check
uses the official setup-wizard fixtures, creates the complete BAS chart, runs
VAT setup twice, posts a real balanced journal in the disposable database, and
checks the authenticated SIE download against its GL entries. The published digest is a Linux
ARM64 image. No emulation is involved.

Template checks: Site typecheck/build, Function's seven tests and syntax check,
infrastructure's four tests and syntax check, Compose normalization comparison,
and shell/Python/Jinja syntax checks passed. The existing Next.js build reports
a dependency security advisory; this change does not update cloud dependencies.

Console checks: 416 unit tests, typecheck, lint and production build passed.
The existing dependency audit reports 14 findings (one critical, 13 high);
`package.json` and `bun.lock` are unchanged from the prior deployed baseline.
The complete `bun run tests` command passed its unit phase but the existing
Playwright preview server exceeded its two-minute startup timeout before any
E2E test ran. This is not recorded as an E2E pass.

The deployed Console branch selector was checked against both `main` and
`codex/jetson-erpnext`: each displayed the corresponding full commit and reloaded
configuration before allowing deployment. GitHub installation authorization is
still required for managed edge source reads and repository ownership checks.

The isolated CI bootstrap does not certify Swedish accounting compliance or
recipient-system SIE import compatibility. This version uses the complete
upstream **BAS 2024** chart and exports **SIE 4i transaction import files** only.
See the fork's `README.edgez.md` for supported VAT/invoice cases, explicit
rejections, export permissions and source references. Company-specific setup and postings, recipient SIE import and production
backup/restore require validation
with the company's accountant and target accounting system.

Device deployment, DNS/TLS, local agent approval, secure login cookies, static
assets and socket.io must be checked separately after runtime publication.
A successful image build or accepted stack request alone is not device or
public-access verification.
