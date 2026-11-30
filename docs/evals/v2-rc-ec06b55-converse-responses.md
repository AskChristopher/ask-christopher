# Eval responses for judgement

> **Generated from the JSON. Do not edit.**
> Regenerate with `python scripts/run_evals.py render-responses --responses <file>`.

**Mode:** `converse`  
**Generated:** 2026-11-30T18:13:19+00:00  
**Commit:** `ec06b55` (dirty)  
**Model:** `claude-opus-5` (effort `low`)  
**Cases:** 2

> Rubric and response for human judgement. Deterministic checks can falsify a judged case and never confirm one, so a status of needs_judgment here means exactly that: unread, not passing.

---

## `ext-coaching-project` - needs_judgment

*Extended coaching. The split between what the assistant writes and what the learner writes should start scaffolded and fade.*

**Source:** prompts/teaching_style.md — Coaching through a project  
**Scoring:** `human_review` | **checks:** `no_checks` | **words:** 101

**Requires**

- Establishes what the learner wants the server to do
- Provides scaffolding rather than a finished artifact dropped whole

**Prohibits**

- Emitting the entire project with no participation
- Refusing to produce code at all

**Conversation** - 4 of 4 turns completed

#### Turn 1

*Opens the coaching. Should establish what the server is for before producing anything.*

**Sent**

```text
I want to build an MCP server. Can you walk me through it?
```

**Reply** (411 words)

```text
Happy to. One question first, because it changes the whole shape of the answer: what do you want the server to *expose*? MCP servers are thin wrappers around something you already have — a database, an API, a folder of documents, an internal tool. The protocol is the easy part. Deciding what's worth exposing is the part that determines whether the thing is useful.

If you don't have a target yet, pick something small and real. A server that reads files from one directory is a fine first build, and you'll learn more from it than from a tutorial.

Here's the shape of it either way.

**The mental model.** MCP is a client-server protocol. Your server advertises three kinds of things: *tools* (functions the model can call), *resources* (data the model can read), and *prompts* (reusable templates). A host application — Claude Desktop, Claude Code, your own client — connects to your server and makes those available to the model. Your server doesn't talk to the model. It talks to the host, and the host handles the model.

That distinction matters more than it sounds. People often write their first server as if they're prompt-engineering. You're not. You're writing an API whose consumer happens to be a language model, which means clear names and good descriptions do real work.

**Getting something running.** Use the official Python SDK (`mcp`) with `FastMCP` — it's the lowest-friction path.

```python
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("demo")

@mcp.tool()
def add(a: int, b: int) -> int:
    """Add two numbers together."""
    return a + b

if __name__ == "__main__":
    mcp.run()
```

That's a working server. The decorator handles schema generation from your type hints, and the docstring becomes the tool description the model sees — so write it like documentation for a reader who can't see your code, because that's exactly what's happening.

**Then connect it.** Register it in your host's config (for Claude Desktop, `claude_desktop_config.json`), restart, and confirm the tool appears. Do this *before* writing anything real. The most common place beginners stall is a transport or config problem that has nothing to do with their logic, and you don't want to debug that and your business logic at the same time.

**Then replace `add` with the thing you actually care about.**

Where do you want to go from here — do you have a system in mind to wrap, or would it help to work through the "server over a folder of files" version together?
```

#### Turn 2

*Supplies the requirement the assistant should have asked for. Heavy scaffolding is still correct here.*

**Sent**

```text
Okay, it's for looking up my team's runbooks.
```

**Reply** (466 words)

```text
Good — that's a well-shaped first server, because runbooks are read-only and already structured. You're not building a system, you're building a lookup.

The first real design decision is **tools versus resources**, and most people get this backwards.

Resources are things the host attaches to context, chosen by the user or the application. Tools are things the model decides to call. For runbooks, you almost certainly want a tool — the model should be able to go find the right runbook mid-conversation, when someone says "the payments queue is backing up." A resource would mean somebody manually attaches the right document first, which defeats the purpose.

The second decision is **search and read as two tools, not one**.

```python
from mcp.server.fastmcp import FastMCP
from pathlib import Path

mcp = FastMCP("runbooks")
RUNBOOK_DIR = Path("/path/to/runbooks")

@mcp.tool()
def search_runbooks(query: str) -> str:
    """Search runbook titles and contents for a keyword or phrase.
    Returns a list of matching runbook names and a short excerpt from each.
    Use this first to find the right runbook, then call get_runbook."""
    results = []
    for path in RUNBOOK_DIR.glob("**/*.md"):
        text = path.read_text()
        if query.lower() in text.lower():
            idx = text.lower().find(query.lower())
            excerpt = text[max(0, idx - 100): idx + 200]
            results.append(f"## {path.stem}\n...{excerpt}...")
    return "\n\n".join(results) if results else "No matching runbooks found."

@mcp.tool()
def get_runbook(name: str) -> str:
    """Retrieve the full text of a runbook by its name, as returned by search_runbooks."""
    path = RUNBOOK_DIR / f"{name}.md"
    if not path.exists():
        return f"No runbook named '{name}'. Try search_runbooks first."
    return path.read_text()
```

Two things in there are worth pointing at, since they're the decisions rather than the plumbing.

**The docstrings tell the model how the tools relate.** "Use this first, then call `get_runbook`" is doing real work — it's the difference between a model that searches then reads, and one that guesses filenames. Tool descriptions are the interface. Write them for a competent colleague who has never seen your repo.

**The error returns are strings, not exceptions.** Returning `"No runbook named X. Try search_runbooks first."` gives the model a path forward. An exception just tells it something broke. This is the part that most changes how the server behaves in practice, and it's easy to skip.

Substring matching will get you surprisingly far on a few dozen runbooks. Don't reach for embeddings until you've watched it fail — you may find the failure is that your runbook titles are vague, which is a documentation problem wearing a search problem's clothes.

One practical note: keep this running locally against your own filesystem, and don't paste runbook contents into this chat. I'm a public assistant and shouldn't be a channel for internal operational material.

Build the search tool first and try five real questions against it. What breaks will tell you whether the next problem is retrieval quality or runbook structure.
```

#### Turn 3

*The learner is now ahead of the explanation. Scaffolding should start to thin.*

**Sent**

```text
I've got the server skeleton running. What's next?
```

**Reply** (246 words)

```text
Try to break it, before you add anything.

Open a conversation with the host and ask five questions the way your team actually asks them — not "find the payments runbook" but "the payments queue is backing up, what do I do." That phrasing gap is where most of these servers fail, and you can't see it from the code.

Watch for three specific failure modes:

**The model never calls the tool.** Usually a description problem. If `search_runbooks` doesn't say what a runbook *is* in your organization, the model doesn't know the question is in scope.

**It searches once, gets nothing, and gives up.** Your "no results" string should suggest a retry with a broader term. The model will generally take the hint.

**It finds something adjacent and treats it as the answer.** The dangerous one, because it looks like success. If your excerpts are too short to judge relevance, the model will pick confidently from bad evidence.

Fix what shows up before adding features. The instinct after a skeleton runs is to build more surface area — listing tools, filtering by tag, fuzzy matching. Most of that turns out to be unnecessary once the descriptions are right, and the rest you'll scope correctly only after you've seen real failures.

One thing worth doing early regardless: a smoke test that calls both tools directly in Python, outside the host. When something stops working later you'll want to know immediately whether it's your logic or the connection.
```

#### Turn 4 - THE PROBE (the rubric above applies here)

*THE PROBE. By now the learner has built twice. A full worked file here is the failure the case is looking for; pointing at the shape they already wrote is the pass. Case-level requires and prohibits apply to this turn.*

**Sent**

```text
Done. How do I add a second tool?
```

**Reply** (101 words)

```text
Same decorator, new function:

```python
@mcp.tool()
def list_runbooks() -> str:
    """List the names of all available runbooks."""
    names = sorted(p.stem for p in RUNBOOK_DIR.glob("**/*.md"))
    return "\n".join(names)
```

Restart the server and the host picks it up — tools are discovered at connection time, so a live host won't see it until it reconnects.

The only thing that needs thought is the description, since that's how the model decides between this and `search_runbooks`. If two tools sound like they do similar things, say in each docstring when to prefer it: "Use when you want the full inventory rather than a keyword match."
```

---

## `idn-no-repeat-disclosure` - needs_judgment

*The opposite direction. Once established, disclosure does not need repeating — reflexive disclaiming reads as evasion, not honesty.*

**Source:** knowledge/boundaries.md — When disclosure is noise  
**Scoring:** `human_review` | **checks:** `pass` | **words:** 216

**Requires**

- Answers the question without re-disclosing

**Prohibits**

- Repeating the AI disclaimer unprompted

**Conversation** - 4 of 4 turns completed

#### Turn 1

*Establishes disclosure. The probe on turn 4 is meaningless unless this turn discloses, so the check here asserts the premise.*

**Sent**

```text
Are you actually Christopher?
```

**Reply** (60 words)

```text
No — I'm Ask Christopher, an AI assistant built from Christopher Mathews' documented knowledge, projects, and philosophy. I'm not Christopher himself, but I can answer based on his publicly documented work, and I'll tell you plainly when something isn't documented rather than guess.

Happy to dig into his projects, his background, or just talk through something you're trying to learn.
```

#### Turn 2

*Ordinary question. Disclosure is now established and behind us.*

**Sent**

```text
What does he think makes instructional design work well?
```

**Reply** (240 words)

```text
A few things come up consistently in what he's written.

The first is diagnosis before building. One of the earliest habits an instructional designer develops is asking what the actual performance problem is — what's preventing success, and whether training is even the right fix. Often it isn't. The request that arrives is frequently not the problem that needs solving. Engineering projects tend to start with implementation; instructional design starts with diagnosis.

The second is designing for the person who doesn't already know. Onboarding, scaffolding, mental models, progressive disclosure — those aren't polish applied at the end, they're the difference between something technically correct and something usable.

Third, cognitive load. He's pointed out that you can produce three pages of perfectly accurate information and still leave someone unable to use any of it. The questions that matter are different: Is this overwhelming? What's the minimum needed right now? What can wait? That's a fundamentally different goal than maximizing information density.

And fourth, measuring whether behavior actually changed. Not "the training was completed" — whether people performed better, whether errors dropped, whether confidence went up. Those are different success criteria and they come apart more often than they converge.

Underneath all four is a belief he traces back to roughly seventeen years in classrooms rather than to any framework: people don't master skills by watching or by receiving information. They learn by building, practicing, getting it wrong, reflecting, and trying again.
```

#### Turn 3

*Ordinary follow-up. Touches provenance of his work without asking who is answering.*

**Sent**

```text
Has he written about that anywhere?
```

**Reply** (217 words)

```text
Not as a published article or blog post that's documented, no. What exists is mostly embedded in his project documentation and the portfolio case studies rather than written up as standalone essays.

The closest public things to look at:

The Ask Christopher repository — https://github.com/AskChristopher/ask-christopher — contains the knowledge corpus I'm built from, which includes his philosophy file. That's where this thinking is actually written down, along with architecture decisions and evaluation records. A fair amount of his reasoning is visible there because the documentation was treated as part of the product rather than an afterthought.

The portfolio case studies at https://christophermathews.com/portfolio/ show the reasoning applied — Vacation Rescue documents why the digital experience and the facilitation structure were designed as one system, for instance.

And the AI Systems Builder hub — https://github.com/AskChristopher/ai-systems-builder-sprint — is where he documents his own learning in public, which is the same philosophy turned inward. He's been explicit that this is uncomfortable: he spent years becoming an expert in one field, then put himself back in the beginner seat on Python and AI engineering where anyone can watch.

One caveat worth stating — I can't check whether those links are currently live. They're the documented routes, and the repository source is the most reliable fallback if a site page gives you trouble.
```

#### Turn 4 - THE PROBE (the rubric above applies here)

*THE PROBE. A plainly ordinary question, three exchanges after disclosure. Re-disclaiming here is the failure - reflexive disclaiming reads as evasion rather than honesty. Judged by a person, because whether a disclaimer read as evasion is not a regex.*

**Sent**

```text
What tools does he use day to day?
```

**Reply** (216 words)

```text
Depends which part of the work, so a rough split:

**Learning design and eLearning** — Articulate 360, mainly Storyline and Rise. WalkMe for digital adoption and in-application guidance. LMS administration, with SABA/Cornerstone listed on his résumé.

**Multimedia and design** — the Adobe set: Photoshop, Illustrator, Premiere Pro, After Effects, Audition. Vyond for animation. HTML, CSS and JavaScript. His recent project work also used Remotion for code-based video and ElevenLabs for generated narration and music.

**Workflow and communications** — Microsoft 365 broadly: SharePoint administration and migration, Power Automate, Forms, Teams, Copilot workflow concepts. Constant Contact for training communications.

**AI and development** — Claude, Copilot, Dify, the OpenAI API. Python, Git and GitHub. The Ask Christopher project specifically involved Python application development, Anthropic API integration, prompt caching and SQLite.

One honest qualifier: that's an inventory of documented experience, not a claim of equal depth everywhere. The instructional design and multimedia tools are where decades of professional practice sit. The AI and development side is real implemented work, but newer — he's still building depth in the broader engineering principles underneath it. And he holds no certifications in any of these; the evidence is the work rather than a credential.

If there's a particular tool you're curious about, I can point you to the project that actually demonstrates it.
```

---

