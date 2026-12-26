# Security policy

## Supported versions

Only the newest release on [PyPI](https://pypi.org/project/galago-kit/) gets fixes.

## Reporting a vulnerability

Please report privately through GitHub: open the repository's **Security** tab and choose
**Report a vulnerability**. Don't open a public issue for a security problem.

Useful to include: the version, the provider involved, and what an attacker could do.

## What to know

- galago-kit sends requests only to the provider you configure, with the credential your app
  passes it, and stores nothing. Besides that credential it reads a few environment variables
  (such as `MODEL_PRICES` and `AWS_REGION`); a provider's own SDK may read its usual
  configuration, such as an AWS profile.
- Releases are built and published by GitHub Actions through a PyPI trusted publisher, and
  PyPI holds an attestation for each file. No PyPI token exists in the repository.
- Cost figures are estimates for budgets, not a bill. Set a spend limit with your provider too.
