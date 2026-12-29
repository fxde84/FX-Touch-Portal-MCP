# Simulated background jobs

[Deutsch](auftraege.de.md)

Start the MCP process with `node mcp.cjs --jobs-simulation`. Use the same process for every call involving a job.

| Tool | Example arguments |
|---|---|
| `submit_job` | `{"jobId":"78eadf3d-1277-41e5-b6d6-5781f5629106","testId":"D01"}` |
| `get_job` | `{"jobId":"78eadf3d-1277-41e5-b6d6-5781f5629106"}` |
| `cancel_job` | `{"jobId":"78eadf3d-1277-41e5-b6d6-5781f5629106"}` |

Generate a UUID v4 for each new job. D01 checks simulated Discord data. Use `node cli.cjs --simulation list_profiles` and inspect the `tests` field for available test names.

The first call reports `queued`. Execution reports `running`. The `ahead` field counts earlier jobs. Final states are `completed`, `failed`, `cancelled` and `timeout`. The test report appears under `result.report`.

- One job runs at a time. The 15-second deadline starts at acceptance and includes queue time.
- The queue holds up to 16 entries including completed results. Results remain available for five minutes. Process exit clears all entries.
- Submitting the same ID and test again returns its existing state. A different test with that ID is rejected. This protection ends when the entry expires or the process restarts.
- Only fixed simulation tests are available. Jobs cannot run arbitrary commands, resume after restart or change Touch Portal.
