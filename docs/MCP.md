# Driving SpectraFind from Claude Desktop (MCP)

SpectraFind includes an optional [Model Context Protocol](https://modelcontextprotocol.io) server, so Claude
Desktop or any other MCP client can drive it directly: read spectra, set data roles, build and compare PLS models,
save models, write reports and predict new samples. It runs on your own computer; spectra never leave it. Claude
sees only summaries (statistics, model figures, file names).

## Requirements

* SpectraFind installed, with a valid licence (trial or paid) on this computer. Open the app once to register.
* Claude Desktop (or another MCP client that supports local stdio servers).

## Set it up

In Claude Desktop open **Settings > Developer > Edit Config**. That opens `claude_desktop_config.json`. Add:

**macOS** (installed from the dmg):

```json
{
  "mcpServers": {
    "spectrafind": {
      "command": "/Applications/SpectraFind.app/Contents/MacOS/SpectraFind",
      "args": ["--mcp"]
    }
  }
}
```

**Windows** (installed with the setup program):

```json
{
  "mcpServers": {
    "spectrafind": {
      "command": "C:\\Program Files\\SpectraFind\\SpectraFind.exe",
      "args": ["--mcp"]
    }
  }
}
```

**From source**: `"command": "python"`, `"args": ["/path/to/spectrafind/main.py", "--mcp"]`.

Restart Claude Desktop. SpectraFind's tools appear under the tools (hammer) icon.

## Options

| Argument | Meaning | Default |
|---|---|---|
| `--out DIR` | Where models, reports, predictions and the audit trail are written | `~/Documents/SpectraFind/MCP` |
| `--allow DIR` | A folder Claude may read data from. Repeat for several folders. | Documents, Desktop, Downloads |

Example: `"args": ["--mcp", "--allow", "/Users/me/NIR data", "--out", "/Users/me/NIR data/SpectraFind"]`

## Tools

| Tool | What it does | Writes files |
|---|---|---|
| add_data | Read files, folders or ZIPs in any supported format (JCAMP-DX, SPC, OPUS, SPA, ASD, ProcSpec, MATLAB, CSV/TXT/Excel) | no |
| list_datasets | Summaries of the loaded datasets | no |
| set_data_roles | Choose reference columns and the sample-ID column | no |
| exclude_spectra | Exclude named spectra, with a reason | no |
| build_pls_model | Build a PLS model: preprocessing recipe, grouped Kennard-Stone split, grouped CV | no |
| compare_models | Compare the models built so far | no |
| save_model | Save a model as a `.sfmodel` file | yes |
| write_model_report | Write the corporate PDF model report | yes |
| predict | Predict a dataset with a model; flags spectra outside the model (T² / Q) | yes |
| verify_audit_trail | Check that the audit trail is complete and unaltered | no |

## Approvals and audit trail

* Claude Desktop asks you before each tool call. You can allow a tool once or always. Tools that write files are
  marked as not read-only.
* Every call is written to `audit.jsonl` in the output folder. That file is a hash-chained log: who (your user name and
  the MCP client), what, when, with the inputs and a summary of the result. `verify_audit_trail`, or opening the
  folder in the SpectraFind assistant, detects any edit or deletion.
* Method validation (ICH Q2(R2)) is deliberately not available over MCP. A person must lock the protocol and sign
  in the SpectraFind app.
