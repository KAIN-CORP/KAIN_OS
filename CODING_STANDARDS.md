# KAIN_OS Coding Standards

Version: 1.0 | Date: 2026-10-28

---

## 1. General Principles

1. **Correctness first** — Never sacrifice correctness for cleverness.
2. **Security by default** — Least privilege, explicit error handling, no silent failures.
3. **Reviewability** — Every function should be understandable in isolation.
4. **Modularity** — One thing per file; public interface via headers/traits only.
5. **Measured performance** — Optimize with evidence (profiler data), never prematurely.

---

## 2. Languages and Usage

| Layer | Language | Why |
|---|---|---|
| Kernel modules | C | Kernel API |
| System daemons | Rust | Memory safety, no GC |
| Compositor | C (wlroots) + Rust (IPC) | wlroots is C; new code is Rust |
| UI / Shell | QML + JavaScript | Declarative, GPU-native |
| Build scripts | Bash | Portable, minimal deps |
| SDK bindings | Rust + C FFI | Safety at the boundary |
| Tests | Bash (shell) + Rust (unit) | Simplicity |

---

## 3. Rust Standards

### Naming
```rust
// Types: PascalCase
struct CompositorSurface { ... }
enum SandboxPolicy { Strict, Permissive }

// Functions/methods: snake_case
fn create_surface(id: SurfaceId) -> Result<CompositorSurface>

// Constants: SCREAMING_SNAKE_CASE
const MAX_SURFACES: usize = 256;

// Modules: snake_case
mod compositor_surface;
```

### Error Handling
```rust
// Always use Result<T, E> — no unwrap() in production code paths
// Use anyhow for application code, thiserror for library code
use anyhow::{Context, Result};

fn load_config(path: &Path) -> Result<Config> {
    let contents = fs::read_to_string(path)
        .with_context(|| format!("Failed to read config: {}", path.display()))?;
    // ...
}
```

### Safety
- `unsafe` blocks must have a `// SAFETY:` comment explaining the invariant
- Never use `std::mem::transmute` without an explicit safety proof
- Prefer `Arc<Mutex<T>>` over raw pointers for shared state

### Documentation
```rust
/// Creates a new Wayland surface with the given dimensions.
///
/// # Arguments
/// * `width` - Surface width in logical pixels
/// * `height` - Surface height in logical pixels
///
/// # Errors
/// Returns `CompositorError::OutOfMemory` if GPU memory is exhausted.
///
/// # Example
/// ```rust
/// let surf = compositor.create_surface(1920, 1080)?;
/// ```
pub fn create_surface(&mut self, width: u32, height: u32) -> Result<SurfaceId>
```

---

## 4. C / C++ Standards

### Style: Linux Kernel coding style for C; Google C++ style for C++
```c
/* Functions: lowercase with underscores */
struct kain_surface *kain_surface_create(uint32_t width, uint32_t height);
void kain_surface_destroy(struct kain_surface *surf);

/* Structs: kain_ prefix */
struct kain_surface {
    uint32_t width;
    uint32_t height;
    /* ... */
};
```

### Comments
```c
/*
 * kain_surface_create - Allocate a new compositor surface
 * @width: logical width in pixels
 * @height: logical height in pixels
 *
 * Returns a pointer to the new surface, or NULL on failure.
 * Caller must call kain_surface_destroy() when done.
 */
```

### Rules
- No global mutable state unless justified and documented
- Every `malloc`/`calloc` result must be checked for NULL
- Use `const` wherever the value does not change
- Include guards: `#pragma once` (preferred) or `#ifndef KAIN_MODULE_H`

---

## 5. QML Standards

```qml
// File names: PascalCase (KainButton.qml)
// Component IDs: camelCase
// Properties: camelCase

KainButton {
    id: primaryButton

    // Group related properties
    width: 200
    height: 48
    text: qsTr("OK")

    // Animations: always use Behavior or NumberAnimation
    Behavior on opacity {
        NumberAnimation { duration: 200; easing.type: Easing.OutCubic }
    }

    // Signal handlers: on<Signal>
    onClicked: {
        // Single line: inline OK
        // Multi-line: extract to function
        root.confirmed()
    }

    // Avoid binding loops — use explicit signal connections
}
```

---

## 6. Shell Script Standards

```bash
#!/usr/bin/env bash
# Script description on line 2
# Usage: ./script.sh [args]

set -euo pipefail  # Always — fail fast, unset vars are errors

# Constants: UPPER_CASE
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"

# Functions: lower_snake_case
check_dependencies() {
    for dep in qemu-system-x86_64 qemu-system-aarch64; do
        command -v "$dep" &>/dev/null || {
            echo "ERROR: $dep not found"
            exit 1
        }
    done
}

# Always quote variables: "$VAR" not $VAR
# Use [[ ]] not [ ] for conditionals
# Log with echo, errors to stderr: echo "ERROR: ..." >&2
```

---

## 7. File Organization

```
module/
├── src/             # Implementation files
│   ├── main.rs      # Entry point (Rust) or main.c (C)
│   └── *.rs / *.c
├── include/         # Public headers (C/C++)
├── tests/           # Module-level tests
├── Makefile         # or Cargo.toml
└── README.md        # Module purpose, usage, API summary
```

---

## 8. Commit Messages

Format: `<type>(<scope>): <short description>`

Types: `feat`, `fix`, `refactor`, `test`, `docs`, `build`, `chore`

Examples:
```
feat(compositor): add vsync callback for 120Hz pacing
fix(sandbox): correct seccomp filter for openat syscall
docs(sdk): add hello-world example to SDK.md
build(kernel): enable PREEMPT_RT in kain-kernel.config
```

Max subject line: 72 characters. Body: explain *why*, not *what*.

---

## 9. Testing Requirements

- Every new module must have ≥ 1 unit test
- Security-critical code requires ≥ 5 tests covering edge cases
- All tests must pass before committing (enforced by CI)
- Benchmark tests must record actual numbers, never estimate

---

## 10. Documentation Requirements

- Every public function/type must have a doc comment
- Every module's README.md must explain: purpose, dependencies, usage
- Architectural decisions go in DECISIONS.md (not inline comments)
- Known limitations go in KNOWN_ISSUES.md
