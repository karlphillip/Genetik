# Operational corrections

## Outer timer unavailable

The first scheduled-run launch command referenced `/usr/bin/time`, which is
not installed on this Jetson. The command exited 127 before Python started;
the frozen output directory was not created, `calls.tsv` was not created, and
no dataset or search was invoked. This is retained at
`results/raw/public-120-launch-failure.log` and
`results/raw/public-120-launch-exit.txt`. The continuation
uses Bash's built-in `time -p` to record outer user/system CPU and elapsed time.
Runner settings, schedule, source, and experiment policies are unchanged.
