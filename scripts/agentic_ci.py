"""The CI file `agentic setup --ci` writes: the project's own commands (install, build, check),
run on every push and merge request by the forge, in an image that has the stack's toolchain.

Stacks (`--ci-stack`, else guessed from domain_skills and the repository):
  python   the python image; a .venv created by install_command comes first on the PATH
  stm32    Ubuntu with the Arm GNU toolchain (gcc-arm-none-eabi), CMake, Ninja, host gcc
  zephyr   Zephyr's CI image (Zephyr SDK, west); a west.yml in the repository is set up
  nrf      Nordic's nRF Connect SDK toolchain image, tagged by the SDK version of west.yml
  generic  Ubuntu; the toolchain install is left to the project (a comment says where)
The file is the project's from then on: setup never rewrites it.
"""
import json
import os
import re

STACKS = ("python", "stm32", "zephyr", "nrf", "generic")
ZEPHYR_IMAGE = "ghcr.io/zephyrproject-rtos/ci:v0.30.0"
NRF_IMAGE = "ghcr.io/nrfconnect/sdk-nrf-toolchain"
PYTHON_IMAGE = "python:3.12"
UBUNTU_IMAGE = "ubuntu:24.04"
WEST = ("if [ -f west.yml ]; then west init -l . && west update --narrow -o=--depth=1 "
        "&& west zephyr-export; fi")
APT_STM32 = ("apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq "
             "gcc-arm-none-eabi cmake ninja-build build-essential python3 python3-venv python3-pip git")


def read(path):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except OSError:
        return ""


def nrf_version(root):
    """The nRF Connect SDK revision west.yml pins (sdk-nrf or nrf project), or ''."""
    text = read(os.path.join(root, "west.yml"))
    m = re.search(r"name:\s*(?:sdk-)?nrf\b.*?revision:\s*([\w.\-]+)", text, re.S)
    return m.group(1) if m else ""


def detect(cfg, root):
    skills = cfg.get("domain_skills") or []
    if "embedded-zephyr" in skills or os.path.exists(os.path.join(root, "west.yml")):
        return "nrf" if "nrf" in read(os.path.join(root, "west.yml")) else "zephyr"
    if "embedded-stm32" in skills:
        return "stm32"
    if any(s in skills for s in ("python-desktop-ui", "django-web")) or any(
            os.path.exists(os.path.join(root, f)) for f in ("pyproject.toml", "requirements.txt", "setup.py")):
        return "python"
    return "generic"


def image(stack, root):
    """(image, warning)."""
    if stack == "python":
        return PYTHON_IMAGE, ""
    if stack == "zephyr":
        return ZEPHYR_IMAGE, ""
    if stack == "nrf":
        version = nrf_version(root)
        if version:
            return f"{NRF_IMAGE}:{version}", ""
        return f"{NRF_IMAGE}:vX.Y.Z", ("the nRF Connect SDK version is not in west.yml: set the image tag "
                                        "of the CI file to the SDK version the project builds with")
    return UBUNTU_IMAGE, ""


def setup_lines(stack):
    if stack == "python":
        return ['export PATH="$PWD/.venv/bin:$PATH"']
    if stack == "stm32":
        return [APT_STM32]
    if stack in ("zephyr", "nrf"):
        return [WEST]
    return []


NOTE = "# the toolchain the check needs is installed here (apt-get install ...)"


def commands(cfg):
    return [c for c in (cfg.get("install_command"), cfg.get("build_command"), cfg.get("check_command")) if c]


def gitlab(cfg, stack, root):
    img, warning = image(stack, root)
    lines = ["# The project's checks on every push and merge request, as on the developer's machine:",
             "# install, build, check. Written once at setup; the project's own file from then on.",
             "workflow:",
             "  rules:  # one pipeline per push: the merge request's when there is one",
             '    - if: $CI_PIPELINE_SOURCE == "merge_request_event"',
             "    - if: $CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS",
             "      when: never",
             "    - if: $CI_COMMIT_BRANCH",
             "",
             "check:",
             "  stage: test",
             f"  image: {img}"]
    if cfg.get("ci_tags"):  # the runners of some instances take only tagged jobs
        lines.append(f"  tags: [{', '.join(cfg['ci_tags'])}]")
    if stack == "nrf":
        lines.append("  # The image sets the toolchain in bash sessions: west not found means wrapping the "
                     "commands in bash -lc '...'.")
    setup = setup_lines(stack)
    lines += (["  before_script:"] + [f"    - {json.dumps(l)}" for l in setup]) if setup else [f"  {NOTE}"]
    lines.append("  script:")
    lines += [f"    - {json.dumps(c)}" for c in commands(cfg)]
    return "\n".join(lines) + "\n", warning


def github(cfg, stack, root):
    img, warning = image(stack, root)
    integration = cfg.get("integration_branch") or "main"
    integration = integration if isinstance(integration, str) else integration[0]
    lines = ["# The project's checks on every push and pull request, as on the developer's machine:",
             "# install, build, check. Written once at setup; the project's own file from then on.",
             "name: check",
             "on:",
             "  push:",
             "  pull_request:",
             f"    branches: [{integration}]",
             "jobs:",
             "  check:",
             "    runs-on: ubuntu-latest"]
    if stack != "python":
        lines.append(f"    container: {img}")
    if stack in ("zephyr", "nrf"):  # the toolchain images set their environment in bash sessions
        lines += ["    defaults:", "      run:", "        shell: bash"]
    lines += ["    steps:", "      - uses: actions/checkout@v7"]
    if stack == "python":
        lines += ["      - uses: actions/setup-python@v7", "        with:", '          python-version: "3.12"']
    if stack == "python":  # each step is its own shell: the venv goes on the PATH for the next ones
        lines.append('      - run: echo "$PWD/.venv/bin" >> "$GITHUB_PATH"')
    else:
        lines += [f"      - run: {json.dumps(l)}" for l in setup_lines(stack)] or [f"      {NOTE}"]
    lines += [f"      - run: {json.dumps(c)}" for c in commands(cfg)]
    return "\n".join(lines) + "\n", warning


FILES = {"github": ".github/workflows/agentic-check.yml", "gitlab": ".gitlab-ci.yml"}


def ci_file(forge, cfg, root, stack=""):
    """(relative path, text, warning) of the CI file for this forge."""
    stack = stack or detect(cfg, root)
    if stack not in STACKS:
        raise SystemExit(f"agentic setup: --ci-stack {stack}: one of {', '.join(STACKS)}")
    text, warning = (github if forge == "github" else gitlab)(cfg, stack, root)
    return FILES[forge], text, warning
