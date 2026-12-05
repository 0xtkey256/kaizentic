# SemVer 2.0.0 — testable rules (paraphrase)

This is our own paraphrase of the testable rules in Semantic Versioning 2.0.0
(https://semver.org/spec/v2.0.0.html, CC BY 3.0), kept to the original item
numbers. For the real demo, run the splitter on the official text instead.

2. A normal version number MUST have the form X.Y.Z, where X, Y and Z are non-negative integers. X, Y and Z MUST NOT have leading zeroes.

6. When the patch version is incremented, the major and minor versions MUST stay the same.

7. When the minor version is incremented, the patch version MUST be reset to 0.

8. When the major version is incremented, the minor and patch versions MUST be reset to 0.

9. A pre-release version MAY be written by appending a hyphen and dot-separated identifiers right after the patch version. Pre-release identifiers MUST contain only ASCII alphanumerics and hyphens. Pre-release identifiers MUST NOT be empty. Numeric pre-release identifiers MUST NOT have leading zeroes. A pre-release version MUST have lower precedence than the associated normal version.

10. Build metadata MAY be written by appending a plus sign and dot-separated identifiers right after the patch or pre-release version. Build identifiers MUST contain only ASCII alphanumerics and hyphens. Build identifiers MUST NOT be empty. Build metadata MUST be ignored when determining version precedence.

11. Major, minor and patch MUST be compared numerically. When major, minor and patch are equal, a pre-release version MUST have lower precedence than a normal version. Pre-release identifiers made only of digits MUST be compared numerically. Pre-release identifiers with letters or hyphens MUST be compared lexically in ASCII sort order. Numeric identifiers MUST have lower precedence than non-numeric identifiers. A longer set of pre-release fields MUST have higher precedence than a shorter set when all preceding identifiers are equal.
