# windows-operations-mcp v15.3.1

Security patch release.

### Security

- **Path traversal in tar extraction (CVE-2007-4559 class).** The archive portmanteau extract action (`archive_management._extract_blocking`) and the legacy `_extract_tar` tool unpacked tar members with no filter, so a crafted archive could write anywhere the server user can. Both now pass PEP 706 `filter="data"`. Regression tests in `tests/unit/test_tar_extraction_containment.py`. Zip extraction was not affected.

Upgrade recommended for anyone who unpacks archives from untrusted sources through this server.
