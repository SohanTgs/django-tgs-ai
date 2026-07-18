# How TGS Works

This document describes the current TGS implementation honestly: what belongs to
TGS, what comes from third parties, where data goes, and what "training TGS" can
mean at different levels.

## 1. What TGS is today

TGS is a locally hosted AI assistant application. We built its web interface,
conversation database, session isolation, system identity, model orchestration,
streaming protocol, Markdown rendering, and startup tooling.

TGS does **not** currently contain a foundation model trained by us. Its language
capability comes from Meta's Llama 3.2 3B open-weight model, executed locally by
Ollama. This is different from calling GPT, Gemini, or Claude over the internet:
the model weights and inference process are on this computer, but the original
weights are still third-party work.

## 2. Running components

| Component | Address | Purpose | Location |
| --- | --- | --- | --- |
| Browser UI | `http://127.0.0.1:8000/` | Chat, history, Markdown, code and media | Local browser |
| Django | `127.0.0.1:8000` | Sessions, validation, orchestration and streaming | Local Python process |
| MySQL 8.4 | `127.0.0.1:3307` | Conversations, messages, users and sessions | Local database process |
| Ollama | `127.0.0.1:11434` | Loads Llama weights and generates tokens | Local model process |
| Llama 3.2 3B | Ollama model storage | Current language-model weights | Local disk/RAM |

The word **API** only means an interface between programs. TGS uses two internal
APIs: the browser calls Django, and Django calls Ollama. Both are bound to the
local machine. No OpenAI, Gemini, or Claude API is configured.

## 3. Request and response flow

```text
User types a message
        |
        v
Browser sends POST /api/messages/ with Django CSRF protection
        |
        v
Django verifies conversation ownership and saves the user message in MySQL
        |
        v
Django sends the system prompt plus the latest 30 messages to local Ollama
        |
        v
Ollama runs Llama 3.2 3B and emits newline-delimited JSON token chunks
        |
        v
Django relays safe token events to the browser
        |
        v
The browser progressively updates one message with a typing cursor
        |
        v
After completion, Django saves the complete assistant message in MySQL
```

Partial assistant output is not saved as a complete answer. If generation fails,
the user message remains in history and the interface displays the model error.

## 4. TGS identity and memory

The current identity is the `SYSTEM_PROMPT` in `chat/services.py`. It tells the
base model its name, behavioral priorities, and response style. This changes how
the model behaves without changing its weights.

Conversation memory is currently the latest 30 non-system messages from the
selected conversation. It is short-term context, not learned knowledge. TGS does
not automatically train on chats. Messages stay in MySQL until a conversation is
deleted; turning chats into training data must be a separate, consent-based
process.

There is no semantic long-term memory or document retrieval system yet.

## 5. Third-party inventory

### Local runtime dependencies

- Python and Django: application framework.
- MySQL Community Server: relational data storage.
- PyMySQL: Django-to-MySQL driver.
- Ollama: local model server and model packaging.
- Meta Llama 3.2 3B: current language-model weights.

### Browser dependencies

- jQuery: interface events and non-streaming utility requests.
- Marked: Markdown parsing.
- DOMPurify: sanitizes generated HTML before it reaches the page.
- Highlight.js: syntax highlighting.
- Lucide: interface icons.
- Google Fonts: DM Sans and Manrope.

These browser files are currently loaded from public CDNs. The conversation text
is not intentionally sent to those CDNs, but the browser makes asset requests that
expose ordinary connection metadata such as IP address and referrer information.
Remote images in model answers are fetched from their source by the browser.

For a completely offline build, download and serve all JavaScript, CSS, fonts and
icons from Django static files, and restrict images to local uploaded/generated
files.

## 6. What the current system does not do

- It does not call GPT, Gemini, Claude, or another hosted language model.
- It does not train itself from conversations.
- It does not browse the web or execute tools.
- It does not ingest private documents or perform retrieval-augmented generation.
- It does not generate images. It can display safe image URLs returned in Markdown.
- It does not have production deployment hardening, HTTPS, or a public login flow.
- It does not count tokens before sending the 30-message history.

The `.env` configuration is for local development. `DEBUG=True`, the Django
development server, and a passwordless MySQL root account must not be exposed to a
network or used as a production configuration.

## 7. Four different ways to improve TGS

### A. Prompt engineering

Edit the system prompt to change identity, tone, rules, and response priorities.
This is immediate and cheap, but it cannot reliably add large amounts of factual
knowledge or new fundamental capabilities.

### B. Retrieval-augmented generation (RAG)

RAG indexes approved TGS documents and retrieves relevant passages for each
question. The passages are added to the model context. Use RAG for information
that changes, must be cited, or belongs to your organization. Updating a document
is much easier than retraining model weights.

Typical pipeline:

```text
Documents -> parsing -> chunks -> embeddings -> vector index
Question -> embedding -> relevant chunks -> prompt -> local model
```

### C. Fine-tuning with LoRA or QLoRA

Fine-tuning changes model behavior using examples. It is suitable for TGS tone,
answer format, domain vocabulary, and repeated workflows. LoRA freezes the base
weights and trains small adapter matrices; QLoRA also quantizes the base model to
reduce training memory.

Your current 32 GB RAM and integrated Intel GPU are suitable for running a compact
quantized model, but not an efficient general-purpose LLM training workstation.
Practical fine-tuning should use a supported dedicated GPU or a temporary training
machine. The completed adapter/model can then be brought back for local inference.

### D. Pretraining a foundation model from zero

This means designing/selecting an architecture and tokenizer, collecting a very
large corpus, training all weights, evaluating, aligning, and serving the result.
It requires substantially more data, compute, engineering, and safety work than
fine-tuning. A small research model is possible; a frontier general assistant is
not a realistic first milestone for one consumer computer.

## 8. Recommended TGS fine-tuning process

1. Define one measurable objective, such as TGS support-answer style. Do not begin
   with "make it smarter."
2. Build a frozen evaluation set before training.
3. Collect examples that are licensed, accurate, consented, and free of secrets or
   unnecessary personal data.
4. Normalize examples into chat records and remove duplicates and contradictions.
5. Split train, validation, and test data by source to reduce leakage.
6. Select a base model whose license and architecture fit deployment needs.
7. Run supervised fine-tuning with LoRA/QLoRA in a separate GPU environment.
8. Compare the adapter against the unchanged base model on quality, hallucination,
   safety, latency, and regressions.
9. Merge/package the approved result, convert it to an Ollama-compatible format
   when needed, and register it as a versioned model such as `tgs-v1`.
10. Change `TGS_MODEL` in `.env`, rerun evaluations, and keep rollback artifacts.

Example JSONL training record:

```json
{"messages":[{"role":"system","content":"You are TGS."},{"role":"user","content":"Explain SQL injection simply."},{"role":"assistant","content":"SQL injection happens when untrusted input is treated as part of a database command..."}]}
```

A minimal training environment commonly uses Transformers, Datasets, TRL and PEFT:

```python
from datasets import load_dataset
from peft import LoraConfig
from trl import SFTConfig, SFTTrainer

dataset = load_dataset("json", data_files="tgs_train.jsonl", split="train")

trainer = SFTTrainer(
    model="BASE_MODEL_ID",
    train_dataset=dataset,
    args=SFTConfig(
        output_dir="tgs-adapter",
        num_train_epochs=2,
        per_device_train_batch_size=1,
        gradient_accumulation_steps=16,
        learning_rate=2e-4,
    ),
    peft_config=LoraConfig(
        task_type="CAUSAL_LM",
        r=16,
        lora_alpha=32,
        lora_dropout=0.05,
        bias="none",
    ),
)

trainer.train()
trainer.save_model()
```

This is an architectural example, not a command to run in the current TGS virtual
environment. Exact model IDs, chat templates, target modules, quantization, batch
sizes, licenses, and export steps must be selected and tested for the chosen base
model and GPU.

## 9. Training data rules

- Quality matters more than collecting every conversation.
- Never train on passwords, API keys, health records, or private customer data
  without a lawful purpose, explicit authorization, and appropriate controls.
- Preserve source/license metadata and deletion lineage.
- Keep test data out of training.
- Include refusal and uncertainty examples, not only ideal happy paths.
- Human-review a representative sample before and after training.
- Version datasets, prompts, adapters, evaluations, and deployment configuration.

## 10. Sensible development order

1. Finish accounts, permissions, streaming cancellation, and production security.
2. Add local static assets for a genuinely offline UI.
3. Add document RAG with citations and access controls.
4. Add tools behind explicit permissions and audit logs.
5. Collect an evaluation-backed TGS dataset.
6. Fine-tune a small adapter and compare it against prompt/RAG improvements.
7. Add a separate local diffusion service only when image generation is required.

