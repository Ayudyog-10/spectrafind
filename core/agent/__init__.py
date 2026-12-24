"""SpectraFind assistant: an LLM plans and explains; every calculation runs in SpectraFind's own validated code.

  providers.py  Anthropic and OpenAI-compatible chat APIs (OpenAI, Gemini, DeepSeek, Groq, OpenRouter, Ollama)
  keys.py       API keys in the operating-system keychain, never in files
  intake.py     files, folders, ZIPs and Google Drive shared links
  workspace.py  deterministic functions the assistant may call (data roles, PLS models, predictions, reports)
  tools.py      typed tool definitions (pydantic) and which steps need a person's approval
  audit.py      hash-chained audit trail of every request, tool call and approval
  agent.py      the plan / approve / execute loop
"""
