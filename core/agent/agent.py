"""The assistant loop: the language model proposes tool calls; SpectraFind validates the arguments, asks a person
to approve every step that changes the project or writes a file, runs the step with its own code, and records
everything in the audit trail. Protocol locking and electronic signatures are never available to the assistant."""

import hashlib
import json

import numpy as np

from core.agent import tools as T
from core.agent.providers import ProviderError
from core.agent.workspace import WorkspaceError
from core.readers import ReadError

SYSTEM = """You are the SpectraFind assistant, inside SpectraFind(TM) chemometrics software by Ayudyog Private Limited.
You help analysts turn spectra and reference values into validated calibration models.

Rules:
- Never calculate, estimate or invent numbers. Every number you state must come from a tool result in this
  conversation. You never see spectra, only summaries.
- Work step by step: look at the data (list_datasets), say in one or two sentences what you plan, then call tools.
- Choose reference and sample-ID columns from the column summaries; if it is ambiguous, ask the user instead of guessing.
- Try a few sensible preprocessing options (for NIR: none, SNV, MSC, SNV + Savitzky-Golay first derivative) and compare
  them with compare_models. Prefer the model with the lowest cross-validation error (RMSECV) and a reasonable number
  of components; use the independent test set to confirm it, not to choose it.
- Spectra outside the model (T²/Q) are reported; propose excluding them only with a stated reason, and let the user decide.
- Saving models, writing reports, predictions, data roles and exclusions need the user's approval: SpectraFind asks them.
  If a step is rejected, do not repeat it; ask what they want instead.
- Method validation under ICH Q2(R2) needs a protocol locked by a named person on the Validate page; you cannot lock
  protocols or sign records. Tell the user when the model is ready for that step.
- Be brief and concrete. Use the units and column names from the data."""

MAX_TURNS = 30


def _shrink(obj, max_list=40):
    """Guarantee that no long numeric arrays reach the language model."""
    if isinstance(obj, dict):
        return {k: _shrink(v, max_list) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        if len(obj) > max_list:
            return [_shrink(v, max_list) for v in obj[:max_list]] + [f"... {len(obj) - max_list} more"]
        return [_shrink(v, max_list) for v in obj]
    if isinstance(obj, np.ndarray):
        return _shrink(obj.tolist(), max_list)
    if isinstance(obj, (np.floating, np.integer)):
        return obj.item()
    return obj


class Agent:
    def __init__(self, provider, workspace, audit, approve, on_event=lambda kind, data: None):
        """approve(step) -> (bool, approver name, comment). step = {"tool", "args", "summary"}."""
        self.provider, self.ws, self.audit = provider, workspace, audit
        self.approve, self.on_event = approve, on_event
        self.messages = []
        self.stopped = False

    def send(self, text):
        """Run one user request to completion. Returns the assistant's final text."""
        self.messages.append({"role": "user", "content": text})
        self.audit.record("user_message", {"text": text})
        for _ in range(MAX_TURNS):
            if self.stopped:
                return "Stopped."
            payload_hash = hashlib.sha256(json.dumps(self.messages, default=str).encode()).hexdigest()
            try:
                reply = self.provider.chat(SYSTEM, self.messages, T.schemas())
            except ProviderError as e:
                self.audit.record("provider_error", {"provider": self.provider.name, "error": str(e)})
                self.on_event("error", str(e))
                return f"The language model could not be reached: {e}"
            self.audit.record("model_reply", {"provider": self.provider.name, "model": self.provider.model,
                                              "request_sha256": payload_hash, "text": reply["text"],
                                              "tool_calls": reply["tool_calls"]})
            self.messages.append({"role": "assistant", "content": reply["text"], "tool_calls": reply["tool_calls"]})
            if reply["text"]:
                self.on_event("assistant", reply["text"])
            if not reply["tool_calls"]:
                return reply["text"]
            for call in reply["tool_calls"]:
                result = self._run(call)
                self.messages.append({"role": "tool", "id": call["id"], "name": call["name"],
                                      "content": json.dumps(_shrink(result), default=str)})
        return "Stopped after too many steps; tell me how to continue."

    def _run(self, call):
        name = call["name"]
        args, err = T.validate(name, call["args"])
        if err:
            self.audit.record("tool_rejected_invalid", {"tool": name, "args": call["args"], "error": err})
            self.on_event("invalid", err)
            return {"error": err}
        _, fn, needs_approval, _, summarize = T.TOOLS[name]
        step = {"tool": name, "args": args, "summary": summarize(args)}
        if needs_approval:
            self.on_event("approval", step)
            ok, who, comment = self.approve(step)
            self.audit.record("approval", {"tool": name, "args": args, "summary": step["summary"], "approved": ok,
                                           "comment": comment}, actor=who)
            if not ok:
                self.on_event("rejected", step)
                return {"rejected_by_user": True, "comment": comment or ""}
        self.on_event("running", step)
        try:
            result = fn(self.ws, **args)
            status = "ok"
        except (WorkspaceError, ReadError, ValueError) as e:
            result, status = {"error": str(e)}, "error"
        self.audit.record("tool_run", {"tool": name, "args": args, "status": status, "result": _shrink(result)})
        self.on_event("result", {"step": step, "result": result, "status": status})
        return result
