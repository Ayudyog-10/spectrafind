# Driving SpectraFind from AI apps (MCP)

SpectraFind includes an optional [Model Context Protocol](https://modelcontextprotocol.io) server, so Claude
Desktop, Cursor, VS Code (Copilot agent mode), Windsurf, LM Studio, Cline or any other MCP app can drive it directly: read spectra, set data roles, build and compare PLS models,
save models, write reports and predict new samples. It runs on your own computer; spectra never leave it. The AI app
sees only summaries (statistics, model figures, file names).

## Requirements

* SpectraFind installed, with a valid paid licence on this computer (the connection is not included in the trial). Open the app once to register.
* An AI app that supports local (stdio) MCP servers. ChatGPT desktop connects only to MCP servers on the internet,
  so it cannot use this one.

## Set it up

The easiest way: in SpectraFind, **Help > Help options > Connect an AI app…**, choose the app, press **Copy setup**
and paste where the message says. By hand:

| App | Where the settings go | Top-level key |
|---|---|---|
| Claude Desktop | Settings > Developer > Edit Config (`claude_desktop_config.json`); restart it | `mcpServers` |
| Cursor | Cursor Settings > MCP > Add new global MCP server (`~/.cursor/mcp.json`) | `mcpServers` |
| VS Code (Copilot agent mode) | Command Palette > *MCP: Open User Configuration* (`mcp.json`) | `servers`, with `"type": "stdio"` |
| Windsurf | Windsurf Settings > Cascade > MCP servers > View raw config (`mcp_config.json`) | `mcpServers` |
| LM Studio | Program tab > Install > Edit `mcp.json` (works with local models) | `mcpServers` |
| Cline | Cline > MCP Servers > Configure (`cline_mcp_settings.json`) | `mcpServers` |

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

**VS Code**: the same entry under `"servers"` with `"type": "stdio"` added.


## Options

| Argument | Meaning | Default |
|---|---|---|
| `--out DIR` | Where models, reports, predictions and the audit trail are written | `~/Documents/SpectraFind/MCP` |
| `--allow DIR` | A folder the AI app may read data from. Repeat for several folders. | Documents, Desktop, Downloads |

Example: `"args": ["--mcp", "--allow", "/Users/me/NIR data", "--out", "/Users/me/NIR data/SpectraFind"]`

## Tools

| Tool | What it does | Writes files |
|---|---|---|
| add_data | Read files, folders or ZIPs in any supported format (JCAMP-DX, SPC, OPUS, SPA, ASD, ProcSpec, MATLAB, CSV/TXT/Excel) | no |
| list_datasets | Summaries of the loaded datasets | no |
| recommend_pipelines | Look up the preprocessing published studies used for a material (literature knowledge base, with citations) | no |
| set_data_roles | Choose reference columns and the sample-ID column | no |
| exclude_spectra | Exclude named spectra, with a reason | no |
| build_pls_model | Build a PLS model: preprocessing recipe, grouped Kennard-Stone split, grouped CV | no |
| compare_models | Compare the models built so far | no |
| save_model | Save a model as a `.sfmodel` file | yes |
| write_model_report | Write the corporate PDF model report | yes |
| predict | Predict a dataset with a model; flags spectra outside the model (T² / Q) | yes |
| verify_audit_trail | Check that the audit trail is complete and unaltered | no |

Research mode (LLM few-shot prediction) is not offered over MCP; it is only on SpectraFind's own Assistant page.

## Approvals and audit trail

* Most AI apps ask you before each tool call (Claude Desktop: once or always).  Tools that write files are
  marked as not read-only.
* Every call is written to `audit.jsonl` in the output folder. That file is a hash-chained log: who (your user name and
  the MCP client), what, when, with the inputs and a summary of the result. `verify_audit_trail`, or opening the
  folder in the SpectraFind assistant, detects any edit or deletion.
* Method validation (ICH Q2(R2)) is deliberately not available over MCP. A person must lock the protocol and sign
  in the SpectraFind app.
