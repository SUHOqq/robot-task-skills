# PhanthyMotus Robot Task Skills

This repository contains two PhanthyMotus Agent Core task skill projects:

- `navigate_guide/`: navigate to a saved location, verify arrival, then speak an explanation.
- `welcome_guest/`: speak a welcome message, then perform the configured arm motion.

Each directory includes its Markdown source, generated JSON definition, and converter. `welcome_guest/` also contains `arm.py`, a simulator helper described in that file.

These are Agent Core task skill artifacts. The separate Codex helper skills (`pm-deploy` and `ros2-plan`) are maintained in [SUHOqq/skill](https://github.com/SUHOqq/skill).
