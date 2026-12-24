"""Shared fakes for graders. Graders run in the pristine pinned env, never in the agent's workspace."""
import asyncio, importlib.util, json, sys, traceback
from pathlib import Path
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, AIMessageChunk
from langchain_core.outputs import ChatGeneration, ChatGenerationChunk, ChatResult

class Script(BaseChatModel):
    """Scripted model. Records every prompt it sees; streams text as Anthropic-style block lists."""
    responses: list
    seen: list = []
    blocks: bool = False
    @property
    def _llm_type(self): return "script"
    def bind_tools(self, tools, **kw): return self
    def _next(self, messages):
        i = len(self.seen); self.seen.append(list(messages))
        r = self.responses[min(i, len(self.responses) - 1)]
        r = r(i) if callable(r) else r
        return r.model_copy(deep=True, update={"id": f"ai-{id(self)}-{i}"})
    def _generate(self, messages, stop=None, run_manager=None, **kw):
        return ChatResult(generations=[ChatGeneration(message=self._next(messages))])
    async def _astream(self, messages, stop=None, run_manager=None, **kw):
        m = self._next(messages)
        if m.tool_calls:
            for n, tc in enumerate(m.tool_calls):
                c = ChatGenerationChunk(message=AIMessageChunk(content="", id=m.id, tool_call_chunks=[
                    {"name": tc["name"], "args": json.dumps(tc["args"]), "id": tc["id"], "index": n, "type": "tool_call_chunk"}]))
                if run_manager: await run_manager.on_llm_new_token("", chunk=c)
                yield c
            return
        words = m.content.split(" ")
        for n, w in enumerate(words):
            t = w + (" " if n < len(words) - 1 else "")
            c = ChatGenerationChunk(message=AIMessageChunk(content=[{"type": "text", "text": t, "index": 0}] if self.blocks else t, id=m.id))
            if run_manager: await run_manager.on_llm_new_token(t, chunk=c)
            yield c

def ai(text): return AIMessage(content=text)
def calls(*cs):
    return AIMessage(content="", tool_calls=[{"name": n, "args": a, "id": i} for i, n, a in cs])
def text_of(m): return m.text if isinstance(m.text, str) else m.text()

def load(path, name="solution"):
    path = Path(path); sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec); sys.modules[name] = mod
    spec.loader.exec_module(mod); return mod

class Grader:
    def __init__(self): self.fns, self.expect = [], []
    def check(self, *names):
        """Decorated fn returns {name: bool}. An exception fails every name it declares."""
        def deco(fn): self.fns.append((names, fn)); return fn
        return deco
    def main(self, filename):
        out, notes = {}, {}
        try: sol = load(Path(sys.argv[1]) / filename)
        except BaseException as e:
            for names, _ in self.fns: out.update({n: False for n in names})
            print(json.dumps({"checks": out, "notes": {"import": repr(e)[:400]}})); return
        for names, fn in self.fns:
            try:
                r = fn(sol)
                if asyncio.iscoroutine(r): r = asyncio.run(asyncio.wait_for(r, 20))
                out.update({n: bool(r.get(n)) for n in names})
                if "_note" in r: notes[names[0]] = str(r["_note"])[:400]
            except BaseException as e:
                out.update({n: False for n in names}); notes[names[0]] = repr(e)[:400]
        print("\n" + json.dumps({"checks": out, "notes": notes}))
