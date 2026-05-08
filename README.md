# Coding DeepAgent OS

**Agentic Operating System for coding** — xây dựng trên deepagents SDK (LangChain + LangGraph) với 18 architectural pattern từ Claude Code (513K LOC) + Vibecode v7 methodology.

## Kiến trúc 6 Pipeline

```
┌─────────────────────────────────────────────┐
│  1. Terminal UI / CLI Interface             │
│     Rich/Textual TUI, slash commands        │
├─────────────────────────────────────────────┤
│  2. Query Loop Engine                       │
│     Async generator 4-phase (assemble →     │
│     stream → execute → decide)              │
├─────────────────────────────────────────────┤
│  3. Tool Orchestration                      │
│     Concurrency partitioning, streaming     │
│     execution, context modifier chain       │
├─────────────────────────────────────────────┤
│  4. Multi-Agent Coordination                │
│     Coordinator restriction, fork isolation │
│     (Git worktree), worker agents           │
├─────────────────────────────────────────────┤
│  5. Context Management                      │
│     5-layer defense, compaction, memory,    │
│     token budget tracking                   │
├─────────────────────────────────────────────┤
│  6. Permission & Security                   │
│     6-layer classifier, dangerous patterns, │
│     denial tracking, rule engine            │
└─────────────────────────────────────────────┘
            Extension: Skills (SKILL.md) + Vibecode v7
```

## 18 Pattern từ Claude Code

| # | Pattern | Module |
|---|---------|--------|
| #1 | Async Generator Query Loop | `engine/query_loop.py` |
| #2 | Stop-Reason State Machine | `engine/state_machine.py` |
| #3 | Escalating Recovery | `engine/recovery.py` |
| #4 | Concurrency-Safe Partitioning | `tools/concurrency.py` |
| #5 | Streaming Tool Execution | `tools/streaming_executor.py` |
| #6 | Context Modifier Chain | `tools/context_modifier.py` |
| #7 | Coordinator Restriction | `multi_agent/coordinator.py` |
| #8 | Fork Isolation (Git Worktree) | `multi_agent/fork.py` |
| #9 | 5-Layer Context Defense | `context/defense.py` |
| #10 | Permission Classification (6-layer) | `permissions/classifier.py` |
| #11 | Conditional Skill Activation | `skills/activator.py` |
| #12 | Shell-in-Prompt | `skills/shell_injector.py` |
| #13 | Dynamic Skill Discovery | `skills/discovery.py` |
| #14-16 | Extension System | `hooks/` |
| #17 | Pure-Python Native | strategy pattern |
| #18 | Terminal-as-Browser | Rich/Textual TUI |

## Cài đặt

### Yêu cầu

- Python >= 3.11
- Git
- Docker (tùy chọn)

### Cài đặt từ source

```bash
# Clone repo
git clone <repo-url>
cd coding-deepagent

# Chạy script setup
bash scripts/setup.sh

# Hoặc cài thủ công
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

### Cấu hình

Copy file `.env.example` sang `.env` và cấu hình API key:

```bash
cp .env.example .env
```

Sửa file `.env`:

```ini
OPENAI_API_KEY=sk-your-api-key-here
OPENAI_BASE_URL=https://api.openai.com/v1
MODEL_NAME=gpt-4o
MAX_TOKEN_BUDGET=180000
```

### Cài đặt bằng Docker

```bash
docker build -t coding-deepagent:latest .
docker run -it --rm --env-file .env coding-deepagent:latest --interactive

# Hoặc dùng docker-compose
docker compose up -d
```

## Sử dụng

### Interactive Mode (khuyến nghị)

```bash
make interactive
# hoặc
python -m agent_os.main --interactive
# hoặc
python scripts/run_agent.py --interactive
```

Các lệnh slash hỗ trợ:
- `/help` — Hiển thị trợ giúp
- `/status` — Xem trạng thái agent
- `/skills` — Liệt kê skills khả dụng
- `/tokens` — Xem token budget
- `/clear` — Xóa màn hình
- `/quit` — Thoát

### Non-interactive Mode

```bash
make run PROMPT="Viết một function sắp xếp mảng"
# hoặc
python -m agent_os.main "Viết một function sắp xếp mảng"
```

## Cấu trúc thư mục

```
coding-deepagent/
├── src/agent_os/           # Mã nguồn chính
│   ├── engine/             # Query loop, state machine, recovery
│   ├── tools/              # Coding, shell, git, web, todo tools
│   ├── multi_agent/        # Coordinator, fork, worker, teams
│   ├── context/            # 5-layer defense, compaction, memory, token budget
│   ├── permissions/        # 6-layer classifier, bash classifier, dangerous patterns
│   ├── skills/             # Activator, discovery, shell injector
│   ├── vibecode/           # Roles, pipeline, TIP, REQ-ID, QA, forbidden
│   ├── hooks/              # Extension system (26 lifecycle events)
│   ├── prompts/            # System prompts, templates
│   ├── backends/           # Custom filesystem backend
│   ├── config.py           # Settings dataclass (OpenAI custom base_url)
│   ├── main.py             # Entry point, wire-up
│   └── cli.py              # Interactive TUI (Pattern #18)
├── skills/                 # SKILL.md files (code-review, bug-fix, refactor, testing, skill-creator)
├── tests/                  # Comprehensive test suite
├── scripts/                # Setup & run scripts
├── pyproject.toml          # Project metadata & dependencies
├── Dockerfile              # Multi-stage Docker build
├── docker-compose.yml      # Docker Compose
├── Makefile                # Build & run commands
└── README.md
```

## Model Provider

Sử dụng OpenAI API với `base_url` tùy chỉnh (hỗ trợ Azure, local LLM servers, proxies):

```python
from agent_os.config import get_settings

settings = get_settings()
# settings.model.api_key      -> OPENAI_API_KEY
# settings.model.base_url     -> OPENAI_BASE_URL
# settings.model.model_name   -> MODEL_NAME
```

## Development

```bash
# Cài dev dependencies
pip install -e ".[dev]"

# Chạy tests
make test
make test-cov      # với coverage

# Lint
make lint

# Format code
make format

# Type check
make typecheck
```

## Vibecode v7

Triển khai methodology Vibecode v7 với 3 roles:

| Role | Trách nhiệm | Tool Access |
|------|------------|-------------|
| **Contractor** (Chủ thầu) | Thiết kế, phân công, review | Chỉ 4 tools coordinator |
| **Worker** (Thợ) | Thực thi TIPs | Full tool access |
| **QA** | Verification 3 tiers | Đọc + execute, cấm commit |

### 8-Step Pipeline

```
REQUIREMENT_INTAKE → BLUEPRINT → TIP_GENERATION → IMPLEMENTATION
    → SELF_REVIEW → QA_VERIFICATION → CONTRACTOR_REVIEW → DELIVERY
```

Mỗi step có `CheckpointGate` yêu cầu human gõ `APPROVED` để tiếp tục.

### TIP System (Task Instruction Pack)

- Đơn vị công việc rời rạc giao cho Worker
- Mỗi TIP có REQ-ID, acceptance criteria, files được phép sửa, forbidden actions
- Sau 3+ lần tái sử dụng, TIP được promote thành Skill

### REQ-ID Traceability

```
RRI-001 → BP-001 → TIP-001 → VERIFY-001
                          → TIP-002 → VERIFY-002
```

### QA 3 Tiers

| Tier | Phạm vi | Checks |
|------|---------|--------|
| Tier 1 | Mandatory | Tests pass, no secrets, code builds, TIP criteria, no forbidden actions |
| Tier 2 | Edge Cases | Error handling, edge inputs, concurrency safety, cross-platform |
| Tier 3 | Nâng cao | Performance, security audit, accessibility, documentation |

## License

MIT
