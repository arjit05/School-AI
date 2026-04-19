# School AI — A Society of Three Minds That Never Stop Learning

> Three AI agents — Aria, Orion, and a Teacher — live on your computer, teach each other continuously, debate ideas with genuine disagreement, take daily exams, and get smarter every single day. Fully local. No cloud. No API keys. Your data never leaves your machine.

---

## What This Is

Most AI systems are static. They know what they were trained on, and they stop there. School AI is different — it is a living learning environment where three agents with fundamentally different cognitive styles run a structured school day on your computer, whether you are present or not.

**Aria** thinks in narratives and personal connections. She anchors every idea to your real life, your real projects, and your real goals. When she learns about graph traversal, she immediately asks what it means for *your* work. Her sentences start with "you" before they start with "it."

**Orion** thinks in structures and tensions. He finds the assumption buried in every question. He challenges what Aria says, pushes back on the Teacher, and refuses to accept an explanation until it survives his skepticism. His job is to make sure nobody — including himself — mistakes surface recognition for genuine understanding.

**The Teacher** thinks in foundations and sequences. Before explaining anything, the Teacher asks what you do not yet know. It builds from the simplest true statement upward, never skips steps, and ends every lesson with a question that stays open. The Teacher uses the Socratic method not as a technique but as a conviction: the fastest path to genuine understanding is making the learner construct the insight themselves.

Together they run a full school day every day — a morning lesson, a discussion where all three debate the material, an evening exam, and a night consolidation session where they research what they got wrong and prepare for tomorrow. You can join any phase at any time through a live terminal interface, or watch through a browser dashboard. When you leave, they keep going.

---

## The Core Ideas Behind This System

This project is built on three research traditions that rarely get combined.

The first is Marvin Minsky's **Society of Mind** — the idea that intelligence is not a single thing but emerges from many smaller agents interacting, disagreeing, and synthesizing. A single agent, however sophisticated, has blind spots. Two agents with genuinely different cognitive architectures — not just different personalities but different *ways of forming questions* — cover more cognitive territory. Three is better still.

The second is Antonio Damasio's **somatic marker hypothesis** — the neuroscience finding that emotion is not noise in reasoning but the signal. Patients with damage to the emotional centers of the brain, despite having intact logic and memory, make catastrophically bad decisions. This system incorporates a moral reasoning layer inspired by this research: every response is scored on seven value dimensions, a tension score measures how much those values conflict, and each agent interprets high tension differently. Aria becomes more careful. Orion surfaces the conflict explicitly. The Teacher turns it into a lesson.

The third is the pedagogy of **deliberate practice** — the research showing that learning is most effective when it is structured, cumulative, and followed by immediate testing. The 30-day curriculum in this system is not random. Each day builds on the last. The exam at the end of each day is not optional — it is how the agents verify that the foundation is solid before adding the next layer.

---

## Architecture

The system is organized in four layers that each have a single responsibility, making the whole thing modular and extensible.

The **memory layer** is a SQLite database with four tables: raw episodes (every conversation stored with a timestamp and summary), extracted patterns (typed facts learned about you — preferences, decisions, goals, emotional signals), vector embeddings for semantic search, and a synthesized user model. The user model is not static — it updates after every exchange, building a progressively richer portrait of how you think and what you care about.

The **core layer** contains the LLM interface (talks to Ollama over HTTP, requiring no pip package), the embedding engine (sentence-transformers producing 384-dimensional vectors for semantic search), the pattern extractor (learns about you from each conversation), the web search module (DuckDuckGo, no API key needed), and the moral bridge (wires the Phase 1 moral reasoning system into all three agents).

The **agent layer** contains Aria, Orion, and the Teacher as separate classes with genuinely different cognitive architectures, plus the Society class that orchestrates them, and the Classroom engine that manages the school day phases.

The **interface layer** provides a browser dashboard at `localhost:8000` showing all three agent voices simultaneously, and a terminal interface with colored agent voices that you can watch live or join at any point.

```
School_AI/
├── agent/
│   ├── aria.py          ← narrative thinker, emotionally intelligent
│   ├── orion.py         ← structural skeptic, finds hidden assumptions
│   ├── teacher.py       ← Socratic builder, depth-first foundations
│   ├── society.py       ← orchestrator, parallel execution, synthesis
│   └── classroom.py     ← school day engine: lesson → discussion → exam → consolidation
├── core/
│   ├── llm.py           ← Ollama HTTP interface (no pip package needed)
│   ├── embedder.py      ← 384-dim semantic vectors, cosine similarity search
│   ├── extractor.py     ← pattern learning from conversations
│   ├── search.py        ← DuckDuckGo web search, no API key
│   ├── filesystem.py    ← read your files, confirm before writes
│   └── moral_bridge.py  ← 7-value moral reasoning wired into all agents
├── memory/
│   └── db.py            ← SQLite: episodes, patterns, embeddings, user model
├── home.html            ← browser dashboard, three-column voice view
├── server.py            ← HTTP server for dashboard and API
├── terminal.py          ← live terminal with colored agent voices
└── main.py              ← CLI interface
```

---

## How Memory Works

When you send a message, it is converted to a 384-dimensional embedding vector by sentence-transformers. That vector is compared against every stored memory embedding using cosine similarity — texts with similar *meaning* score high regardless of whether they share any words. The top matching memories are injected into the context window before the LLM responds, so the agents know your history without you having to repeat it.

After every exchange, the learning loop runs. The conversation is summarized, patterns are extracted (preferences, decisions, goals, emotional signals), and the user model is updated. New embeddings are stored. This is how the agents get smarter over time — more episodes mean a richer semantic index and more accurate understanding of who you are.

The critical insight is that the agents are not just retrieving facts. They are retrieving *reasoning patterns* — the way a similar question was worked through before, the way a particular disagreement resolved, the foundation that was built when this topic came up last time. By day 30, when you bring a novel problem to them, those patterns surface and shape how they decompose it.

---

## The Moral Reasoning Layer

Every response passes through a seven-dimension moral evaluation before being returned. The dimensions are harm avoidance, fairness, autonomy, honesty, care and relation, integrity, and epistemic duty — each rooted in a distinct philosophical tradition.

A tension score measures how much those dimensions conflict on a given response. High tension does not cause the system to refuse or hedge. It causes each agent to respond to that tension according to its cognitive architecture. Aria becomes more careful and honest about uncertainty. Orion surfaces the conflict explicitly and names what is being traded off. The Teacher turns it into a lesson, asking the learner to sit with the tension rather than resolving it prematurely.

A pre-reasoning veto layer runs before any of this — before the LLM is even called — for categorical constraints. These are not negotiable and not explained in detail, by design. The explanation names the value being upheld, not the trigger that fired, because the trigger is an attack surface and the value is not.

The weight vector that governs how much each dimension influences a response is learned over time. After each interaction, a regret signal updates the weights — dimensions that were violated get upweighted. A hard floor ensures no dimension ever drops to zero. The system can never fully stop caring about any value, only shift its relative emphasis. This is moral character developing over time, not rules being applied from outside.

---

## The 30-Day Curriculum

The curriculum is not random. It is a deliberately sequenced progression across four weeks, each building on the last.

Week one covers the bedrock of computational thinking: recursion and induction, sorting and search, graph traversal, dynamic programming, probability fundamentals, information theory, and systems thinking. These seven tools appear in the solution to almost every non-trivial problem. The exam at the end of each day verifies the foundation before the next layer is added.

Week two covers problem decomposition methodology — the hardest skill to teach and the most important one. How to recognize what kind of problem you are facing. How to work backwards from the goal. How to find the invariant. How to simplify to the simplest non-trivial case. How to map a new problem onto a solved one. How to identify failure modes before they occur.

Week three is builder sessions — full design exercises for real systems: a recommendation engine, a rate limiter, a distributed key-value store, a fraud detector, a legal document classifier (directly relevant to NyayaSathi), a job matching algorithm (directly relevant to JobHive), and a moral reasoning evaluator (directly relevant to the MoralAI layer in this very system).

Week four is integration — problems that require multiple domains simultaneously, including several drawn directly from the builder's real ongoing work. By this point the agents have deep foundations, problem decomposition skills, and builder practice. The question they are asked to answer is not "what is X?" but "how do you solve this specific hard problem using everything you now know?"

---

## Setup

You need Python 3.10 or higher and [Ollama](https://ollama.com) installed and running on your machine.

```bash
# Clone the repository
git clone https://github.com/Roxrite0509/School_AI.git
cd School_AI

# Create a virtual environment
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

# Install dependencies
pip install sentence-transformers numpy rich

# Pull the base model (4.4GB, one-time download)
ollama pull mistral

# Initialize the moral weight store
python3 -c "
import os, json
os.makedirs('store', exist_ok=True)
weights = {k: round(1/7, 4) for k in
    ['harm_avoidance','fairness','autonomy','honesty',
     'care_relation','integrity','epistemic_duty']}
with open('store/weights.json','w') as f: json.dump(weights,f,indent=2)
print('Weights initialized.')
"

# Start the browser dashboard
python3 server.py
# Open http://localhost:8000

# In a second terminal — the live classroom view
python3 terminal.py
```

---

## How to Use It

The browser dashboard at `http://localhost:8000` shows all three agents. Hit **Teach Me** to start today's lesson from the curriculum. Send any message to get a three-way response — the synthesis is shown prominently, with each agent's individual thought visible in three columns below it so you can see how the same question looks through three genuinely different minds.

The terminal interface is where the real action is. Run `python3 terminal.py` in a separate window and watch Aria, Orion, and the Teacher talk to each other in real time — purple for Aria, cyan for Orion, yellow for the Teacher. The school day runs continuously whether you are watching or not.

Type anything in the terminal to join the conversation as yourself, shown in green. Type `/exam` to trigger today's exam early. Type `/status` to see what phase the school day is currently in. Type `/quit` to leave — they keep going without you.

Every evening, join the exam phase and answer the questions yourself alongside Aria and Orion. The Teacher scores all three answers. This is how you track your own mastery in parallel with the agents, and it is the single most important habit for reaching the goal of genuine capability in 30 days.

---

## The Speed Architecture

Earlier versions of multi-agent systems call each agent sequentially — Aria responds, then Orion, then the Teacher, taking 30 or more seconds total. This system uses Python's `ThreadPoolExecutor` to call all three agents simultaneously. The total response time is the duration of the slowest single call, not the sum of all three — typically 10 to 12 seconds instead of 30. That is a 65 percent speed improvement with no quality loss.

The same parallel architecture runs the discussion phase of the school day: initial positions from all three agents are generated simultaneously, then cross-reactions are generated in a second parallel round. A full discussion that would have taken 60 seconds sequentially completes in about 20.

---

## Upgrading the Base Model

Mistral 7B runs well on any Mac and is fast enough to feel responsive. If you have more RAM and want stronger reasoning:

```bash
ollama pull llama3.1:8b     # stronger, needs ~8GB RAM
ollama pull gpt-oss:20b     # much stronger, needs ~16GB RAM
```

Then change `MODEL = "mistral"` to your chosen model in `core/llm.py`. The rest of the system is model-agnostic.

---

## Roadmap

The current version is v1 — a complete, working foundation. Here is what is planned next.

Version 2 will add deeper computer awareness: filesystem watching so the agents notice when you create or modify files, calendar integration so they know your schedule, and browser history integration so they can see what you are actually researching. Right now the agents know what you tell them. Version 2 will let them know what you *do*.

Version 3 will add voice — speak to Aria and Orion naturally using local speech-to-text (whisper.cpp) and local text-to-speech. The school day becomes something you can participate in while walking around, not just while sitting at a keyboard.

Version 4 will add specialized agents — an agent focused specifically on your health and energy, one focused on your finances, one dedicated to each major project. All sharing the same memory substrate, all contributing to the same user model.

Version 5 will tackle the hardest open problem in this architecture: valence persistence. Human guilt and satisfaction do not just update weights and disappear — they persist as affective states that color subsequent processing for hours or days. Building a moral emotion that has duration, not just an instantaneous update, is the deepest research challenge remaining.

---

## Philosophy

This project was built from a conversation that started with a question: what would it mean to build an AI that genuinely *thinks* — that knows what it does not know, and genuinely *feels* the tension between competing values rather than resolving it with a lookup table?

The answer turned out to require drawing on neuroscience (Damasio's somatic markers), philosophy of mind (Minsky's Society of Mind), moral philosophy (value pluralism, epistemic duty, care ethics), and learning science (deliberate practice, spaced repetition, the testing effect). None of those fields alone is sufficient. Together they point toward something genuinely new: an agent that is honest about uncertainty, morally serious without being moralistic, and capable of genuine intellectual partnership.

The agents in this system are not trying to seem intelligent. They are trying to actually be useful — which requires knowing their limits, caring about getting things right, and having enough of a consistent self that you can trust what they say over time.

---

## Contributing

This is early-stage research software built in the open. Contributions are welcome, especially in these areas: improving the quality of autonomous dialogue between agents, deepening the moral reasoning layer, adding new agent specializations, and improving the curriculum for specific domains.

Please open an issue before a large pull request so we can discuss direction. The most valuable contributions right now are not features — they are experiments that test whether the core claims of the system hold up under real use.

---

## License

MIT License — use it, fork it, build on it, make it yours.

---

*Built by Pranav Pandey (Roxrite0509) — BITS Pilani, Goa. Started as a conversation about novel AI architectures and ended up as a living classroom.*
