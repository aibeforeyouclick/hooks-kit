# Security policy

Please report vulnerabilities privately: open the **Security** tab of this repository and choose **Report a vulnerability**. Do not open a public issue for a security problem, and do not include real secrets or private data in a report.

In scope: a way to make a hook print or log a secret value, execute something, write outside its single temp flag file, or crash in a way that blocks the session. Out of scope: documented limits (see THREAT-MODEL.md), for example obfuscated shell commands that evade `secret_guard`. It is a speed bump, not a sandbox.

This is a small project maintained in spare time; there is no bug bounty.
