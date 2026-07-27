# Customer support email agent (LangGraph + Gmail + Ollama)

A LangGraph agent that reads unread Gmail messages, classifies them,
searches a small knowledge base, drafts a reply with a local model, escalates
urgent/complex cases for human approval in the terminal, then sends the
reply through Gmail — following LangChain's own "thinking in LangGraph"
customer-support pattern.

## How it works

```
read_email -> classify_intent -> [search_documentation | bug_tracking | human_review | draft_response]
                                          -> draft_response -> [human_review | send_reply]
                                                                       -> send_reply
```

State (`state.py`) is shared across every node: the raw email, the
classification, search results, and the draft. Routing decisions happen
inside each node via `Command(goto=...)`, not in the graph wiring — see
`nodes.py`.

## 1. Set up Gmail API access

1. Go to the [Google Cloud Console](https://console.cloud.google.com/), create
   a project (or use an existing one).
2. Enable the **Gmail API** for that project.
3. Under "APIs & Services > Credentials", create an **OAuth client ID** of
   type **Desktop app**. Download the JSON and save it as `Credentials.json`
   in this folder.
4. First run will open a browser window asking you to grant access to your
   Gmail account. A `token.json` is cached afterward so you won't be
   prompted again.

Scope used: `gmail.modify` (read unread mail, send replies, mark as read —
no delete permission).

## 2. Set up Ollama

1. Install [Ollama](https://ollama.com).
2. Pull a model that supports tool calling / structured output, e.g.:
   ```
   ollama pull llama3.1
   ```
3. Make sure `ollama serve` is running (it usually starts automatically).

## 3. Install and run

```bash
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env            # edit if you want a different model
python main.py
```

The agent polls your inbox every 30 seconds (`POLL_INTERVAL_SECONDS` in
`main.py`). When a reply needs human sign-off, it prints the original email
and the draft right in the terminal and asks you to approve, edit, or
reject before anything is sent.

## Extending it

- **Real knowledge base**: replace `knowledge_base.search_docs()` with a
  call to a real vector store (Chroma, LanceDB, pgvector) — the node code
  in `nodes.py` doesn't need to change.
- **Real bug tracker**: replace the stub in `bug_tracking()` with a Jira /
  Linear / GitHub Issues API call.
- **Persistence across restarts**: swap `MemorySaver()` in `graph.py` for
  `SqliteSaver` or `PostgresSaver` so in-flight human review interrupts
  survive a process restart.
- **Web UI for approvals**: instead of the terminal prompt in `main.py`,
  serve the `__interrupt__` payload to a small web app or Slack bot and
  resume the graph with `Command(resume=...)` when someone responds there.

## Safety notes

- The Gmail scope (`gmail.modify`) does not include delete permission.
- Nothing is sent without either passing through `draft_response`'s
  auto-approval path (low/medium urgency, non-complex) or explicit human
  approval in `human_review`. Tighten `draft_response`'s `needs_review`
  logic if you want *everything* reviewed before send.
