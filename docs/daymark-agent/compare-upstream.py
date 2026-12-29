"""Optional parity check against the original Python registry in a pinned checkout.
Set PYTHONPATH to the nanobot checkout. This check never starts a model or reads a workspace.
"""
import asyncio
import json
from pathlib import Path
import subprocess

from nanobot.agent.tools import registry
from nanobot.agent.tools.base import Tool

PIN = "c969fd951e59b6f908322cb77e8bb562cfca8944"
HERE = Path(__file__).resolve().parent


class Echo(Tool):
    """A deterministic read-only tool, identical on both sides of the test."""
    description = "echo"
    parameters = {"type": "object", "properties": {"q": {"type": "string"}}, "required": ["q"]}

    def __init__(self, name):
        self._name = name

    @property
    def name(self):
        return self._name

    def validate_params(self, params):
        if set(params) == {"q"} and isinstance(params["q"], str):
            return []
        return ["expected one string named q"]

    async def execute(self, **kwargs):
        return kwargs["q"]


CASES = [
    ["find_note", {"q": "活动"}],
    ["find_note", '{"q":"hello"}'],
    ["find_note", {"arguments": {"q": "wrapped"}}],
    ["find_note", '{"arguments":"{\\"q\\":\\"twice\\"}"}'],
    ["FIND_NOTE", {"q": "x"}],
    ["find-note", {"q": "x"}],
    ["missing", {}],
    ["find_note", None],
    ["find_note", []],
    ["find_note", {"q": 42}],
    ["mcp_extra", {"q": "disabled"}],
    ["find_note", {"q": "x", "extra": "ignored?"}],
]


async def python_results():
    tools = registry.ToolRegistry()
    for name in ["mcp_extra", "find_note", "calendar"]:
        tools.register(Echo(name))
    names = [d["function"]["name"] for d in tools.get_definitions()]
    view = tools.excluding(frozenset({"mcp_extra"}))
    calls = []
    for name, args in CASES:
        result = await view.execute(name, args)
        calls.append(None if registry.is_tool_error_result(result) else result)
    before = [d["function"]["name"] for d in view.get_definitions()]
    tools.unregister("calendar")
    after = [d["function"]["name"] for d in view.get_definitions()]
    return [names, before, after, *calls]


def browser_results():
    code = """
import {ToolRegistry} from './nanobot.mjs';
import {readFileSync} from 'node:fs';
const tests = JSON.parse(readFileSync(0,'utf8'));
const r = new ToolRegistry();
for(const name of ['mcp_extra','find_note','calendar']) {
  r.register({name,description:'echo',execute:({q})=>q,
    parameters:{type:'object',properties:{q:{type:'string'}},required:['q']}});
}
const names = reg => reg.definitions().map(d=>d.function.name);
const all = names(r), view=r.excluding(['mcp_extra']);
const calls = tests.map(([name,args])=>{try{return view.execute(name,args)}catch{return null}});
const before = names(view);
r.unregister('calendar');
console.log(JSON.stringify([all,before,names(view),...calls]));
"""
    result = subprocess.check_output(
        ["node", "--input-type=module", "-e", code],
        input=json.dumps(CASES), text=True, cwd=HERE,
    )
    return json.loads(result)


if __name__ == "__main__":
    checkout = Path(registry.__file__).resolve().parents[3]
    current = subprocess.check_output(["git", "-C", str(checkout), "rev-parse", "HEAD"], text=True).strip()
    if current != PIN:
        raise SystemExit("Check out the pinned nanobot commit first: " + PIN)
    expected = asyncio.run(python_results())
    actual = browser_results()
    if actual != expected:
        raise SystemExit(f"Disagreement\\nPython: {expected}\\nJavaScript: {actual}")
    print(f"{len(CASES)} calls and 3 schema snapshots agree at {current}.")
